import base64
import os
import stat
import struct
import sys
import tempfile
import time
from pathlib import Path

TEST_DB_FD, TEST_DB_PATH = tempfile.mkstemp(suffix=".sqlite3")
os.close(TEST_DB_FD)
TEST_SSH_DIR = tempfile.mkdtemp(prefix="alvoice_ssh_test_")
TEST_AUTH_KEYS_PATH = os.path.join(TEST_SSH_DIR, "authorized_keys")

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["APP_SECRET_KEY"] = "a" * 64
os.environ["BRIDGE_SHARED_SECRET"] = ""
os.environ["AUTHORIZED_KEYS_PATH"] = TEST_AUTH_KEYS_PATH
os.environ["COOKIE_SECURE"] = "false"
os.environ["MAX_LOGIN_ATTEMPTS"] = "4"

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "server"))
sys.path.insert(0, str(ROOT_DIR / "workstation"))

import pytest
from fastapi.testclient import TestClient
from app.cli import create_or_update_admin
from app.config import Settings, get_settings
from app.main import app
from app.security.crypto import sign_bridge_request
from app.security.rate_limit import login_rate_limiter
from app.security.totp import generate_current_totp
from app.voice.orchestrator import VoiceExecutionOrchestrator
import app.api.ws_routes as ws_routes
import local_bridge_agent


def _build_valid_ed25519_pubkey(comment: str = "workstation-linux") -> str:
    key_type = b"ssh-ed25519"
    raw_pub = b"\x11" * 32
    blob = struct.pack(">I", len(key_type)) + key_type + struct.pack(">I", len(raw_pub)) + raw_pub
    b64 = base64.b64encode(blob).decode("ascii")
    return f"ssh-ed25519 {b64} {comment}"


class FakeBridgeClient:
    def __init__(self) -> None:
        self.polls = 0
        self.last_created_model = ""

    async def health(self):
        return {"status": "online", "daemon_pid": 1234, "daemon_version": "2.40.0", "repositories_count": 3}

    async def list_projects(self):
        return [{"folder": "billing_core", "path": "/srv/projects/billing_core", "vcs": "git", "branch": "develop", "project_id": "p-1"}]

    async def list_conversations(self, limit: int = 40):
        return [
            {
                "id": "conv-101",
                "title": "Fix tax rounding",
                "summary": "Tax fix",
                "run_state": "RUN_STATE_IDLE",
                "project_name": "billing_core",
                "starred": True,
                "pinned": True,
            }
        ]

    async def create_conversation(
        self,
        prompt: str,
        title: str = "",
        project_folder: str = "",
        project_id: str = "",
        model: str = "inherit",
    ):
        self.polls = 0
        self.last_created_model = model
        return {"conversation_id": "conv-202", "project_folder": project_folder or "billing_core", "run_state": "RUN_STATE_RUNNING"}

    async def send_message(self, conversation_id: str, prompt: str):
        self.polls = 0
        return {"conversation_id": conversation_id, "accepted": True}

    async def get_conversation(self, conversation_id: str):
        self.polls += 1
        if self.polls == 1:
            return {
                "id": conversation_id,
                "title": "Fix tax rounding",
                "run_state": "RUN_STATE_RUNNING",
                "project_name": "billing_core",
                "step_count": 2,
                "last_tool": "edit_file",
                "final_result": "",
                "files_affected": [],
            }
        return {
            "id": conversation_id,
            "title": "Fix tax rounding",
            "run_state": "RUN_STATE_IDLE",
            "project_name": "billing_core",
            "step_count": 4,
            "last_tool": "run_command",
            "final_result": "Se corrigió el redondeo de impuestos y todas las pruebas pasaron sin errores.",
            "files_affected": ["src/tax/calculator.py", "tests/test_calculator.py"],
        }

    async def cancel_conversation(self, conversation_id: str):
        return {"conversation_id": conversation_id, "cancelled": True}

    async def update_conversation_annotations(
        self,
        conversation_id: str,
        starred: bool | None = None,
        pinned: bool | None = None,
    ):
        return {
            "conversation_id": conversation_id,
            "starred": bool(starred) if starred is not None else False,
            "pinned": bool(pinned) if pinned is not None else False,
        }

    async def inspect_file(self, path: str, start_line: int = 0, end_line: int = 0):
        return {
            "filename": os.path.basename(path),
            "path": path,
            "rel_path": path.lstrip("/"),
            "repo_name": "billing_core",
            "vcs": "git",
            "diff_source": "Cambios locales sin confirmar",
            "diff": "@@ -1,2 +1,2 @@\n-old = 1\n+new = 2",
            "additions": 1,
            "deletions": 1,
            "start_line": start_line,
            "end_line": end_line,
            "lines": [{"num": 1, "text": "new = 2", "highlight": True}],
        }


@pytest.fixture(scope="module", autouse=True)
def setup_env_and_cleanup():
    get_settings.cache_clear()
    yield
    for path in (TEST_DB_PATH, TEST_AUTH_KEYS_PATH):
        try:
            os.unlink(path)
        except OSError:
            pass
    try:
        os.rmdir(TEST_SSH_DIR)
    except OSError:
        pass


def test_security_headers_and_first_run_visual_bootstrap():
    with TestClient(app) as client:
        resp = client.get("/", follow_redirects=False)
        assert resp.status_code == 302
        assert resp.headers["location"] == "/login"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert "default-src 'self'" in resp.headers["content-security-policy"]

        # When zero users exist, /login renders the visual initial administrator bootstrap form
        login_html = client.get("/login")
        assert login_html.status_code == 200
        assert 'id="bootstrap-form"' in login_html.text

        # Bootstrap creates the initial admin and returns immediate TOTP QR challenge
        boot = client.post(
            "/api/auth/bootstrap",
            json={"username": "ops_admin", "password": "StrongPass#2026!Secure"},
        )
        assert boot.status_code == 200
        boot_data = boot.json()
        assert boot_data["step"] == "enroll_mfa"
        assert boot_data["qr_data_url"].startswith("data:image/png;base64,")

        # Subsequent bootstrap attempts are permanently locked out with 403
        boot_again = client.post(
            "/api/auth/bootstrap",
            json={"username": "intruder", "password": "StrongPass#2026!Secure"},
        )
        assert boot_again.status_code == 403

        # /login no longer shows bootstrap-form once an admin exists
        login_after = client.get("/login")
        assert 'id="bootstrap-form"' not in login_after.text

    create_or_update_admin("lock_target", "StrongPass#2026!Secure", reset_mfa=True)


def test_visual_ssh_key_tab_file_sync_mfa_websocket_and_audit_logging(monkeypatch):
    fake_bridge = FakeBridgeClient()
    fast_orchestrator = VoiceExecutionOrchestrator(client=fake_bridge, poll_interval=0.05)
    monkeypatch.setattr(ws_routes, "voice_orchestrator", fast_orchestrator)

    with TestClient(app) as client:
        # Step 1: Password login -> triggers initial MFA QR enrollment
        r1 = client.post("/api/auth/login", json={"username": "ops_admin", "password": "StrongPass#2026!Secure"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["step"] == "enroll_mfa"
        secret = d1["manual_secret"]

        # Reject invalid 6-digit TOTP
        bad_mfa = client.post(
            "/api/auth/verify-mfa",
            json={"challenge_token": d1["challenge_token"], "totp_code": "000000"},
        )
        if generate_current_totp(secret) != "000000":
            assert bad_mfa.status_code == 401

        # Complete MFA enrollment with valid TOTP
        valid_code = generate_current_totp(secret)
        r2 = client.post(
            "/api/auth/verify-mfa",
            json={"challenge_token": d1["challenge_token"], "totp_code": valid_code},
        )
        assert r2.status_code == 200
        csrf_token = r2.json()["csrf_token"]
        assert csrf_token

        # Console loads with has-ssh-key="false" so the large SSH tab opens first
        home_initial = client.get("/")
        assert home_initial.status_code == 200
        assert 'name="has-ssh-key" content="false"' in home_initial.text
        assert 'id="ssh-pubkey-input"' in home_initial.text
        assert 'id="nav-install-app"' in home_initial.text

        # PWA Service Worker, Manifest, and App Icons are served properly for native 1-tap install
        sw_resp = client.get("/sw.js")
        assert sw_resp.status_code == 200
        assert sw_resp.headers["service-worker-allowed"] == "/"
        manifest_resp = client.get("/static/manifest.json")
        assert manifest_resp.status_code == 200
        assert len(manifest_resp.json()["icons"]) >= 2
        icon_resp = client.get("/static/icons/icon-192.png")
        assert icon_resp.status_code == 200

        # Inspect visual SSH configuration & auto-generated HMAC bridge secret
        cfg_resp = client.get("/api/workspace/ssh-config")
        assert cfg_resp.status_code == 200
        cfg_data = cfg_resp.json()
        assert cfg_data["has_authorized_keys"] is False
        assert cfg_data["ssh_port"] == 2224
        assert cfg_data["ssh_user"] == "alvoice_tunnel"
        assert len(cfg_data["bridge_shared_secret"]) >= 64

        # Malformed SSH key is rejected cleanly
        bad_key = client.post(
            "/api/workspace/ssh-keys",
            headers={"X-CSRF-Token": csrf_token},
            json={"public_key": "ssh-ed25519 invalid_base64_payload", "label": "Bad"},
        )
        assert bad_key.status_code == 400

        # Valid OpenSSH public key is validated, stored, and written to authorized_keys with 0600 permissions
        pubkey = _build_valid_ed25519_pubkey("estacion-principal")
        add_key = client.post(
            "/api/workspace/ssh-keys",
            headers={"X-CSRF-Token": csrf_token},
            json={"public_key": pubkey, "label": "Estación Principal"},
        )
        assert add_key.status_code == 200
        key_info = add_key.json()["key"]
        assert key_info["fingerprint"].startswith("SHA256:")
        assert key_info["label"] == "Estación Principal"

        assert os.path.exists(TEST_AUTH_KEYS_PATH)
        file_mode = stat.S_IMODE(os.stat(TEST_AUTH_KEYS_PATH).st_mode)
        assert file_mode == 0o600
        disk_contents = Path(TEST_AUTH_KEYS_PATH).read_text(encoding="utf-8")
        assert 'command="/bin/false",no-pty,no-agent-forwarding,no-X11-forwarding,no-user-rc ssh-ed25519 ' in disk_contents

        # Console now marks has-ssh-key="true"
        home_after_key = client.get("/")
        assert 'name="has-ssh-key" content="true"' in home_after_key.text

        # Rotate HMAC bridge secret visually
        rot = client.post("/api/workspace/rotate-bridge-secret", headers={"X-CSRF-Token": csrf_token})
        assert rot.status_code == 200
        assert rot.json()["bridge_shared_secret"] != cfg_data["bridge_shared_secret"]

        # Revoke SSH key and verify removal from authorized_keys file
        rev = client.delete(f"/api/workspace/ssh-keys/{key_info['id']}", headers={"X-CSRF-Token": csrf_token})
        assert rev.status_code == 200
        assert Path(TEST_AUTH_KEYS_PATH).read_text(encoding="utf-8") == ""

        # State-changing POST without CSRF header is blocked
        no_csrf = client.post("/api/auth/logout")
        assert no_csrf.status_code == 403

        # WebSocket continuous voice turn executes and automatically persists final_result to audit DB
        with client.websocket_connect("/ws/voice") as ws:
            ready = ws.receive_json()
            assert ready["type"] == "session_ready"

            ws.send_json(
                {
                    "action": "utterance",
                    "prompt": "Corrige el redondeo en el módulo de impuestos y corre los tests",
                    "project_folder": "billing_core",
                    "model": "gemini-4-carbon-medium",
                }
            )

            events = []
            for _ in range(5):
                ev = ws.receive_json()
                events.append(ev)
                if ev["type"] == "execution_completed":
                    break

            types = [e["type"] for e in events]
            assert "execution_started" in types
            assert "execution_progress" in types
            assert "execution_completed" in types
            completed = events[-1]
            assert "redondeo de impuestos" in completed["final_result"]
            assert completed["files_affected"] == ["src/tax/calculator.py", "tests/test_calculator.py"]
            assert fake_bridge.last_created_model == "gemini-4-carbon-medium"

        # Verify persisted execution log via Audit API
        logs_resp = client.get("/api/audit/logs?project_folder=billing_core&status=COMPLETED")
        assert logs_resp.status_code == 200
        logs_data = logs_resp.json()
        assert logs_data["total"] == 1
        entry = logs_data["items"][0]
        assert entry["conversation_id"] == "conv-202"
        assert entry["project_folder"] == "billing_core"
        assert "redondeo de impuestos" in entry["final_result"]
        assert entry["files_affected"] == ["src/tax/calculator.py", "tests/test_calculator.py"]

        # Valid logout with CSRF succeeds
        out = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_token})
        assert out.status_code == 200


def test_account_lockout_on_repeated_failed_logins():
    login_rate_limiter.reset("ip:testclient")
    login_rate_limiter.reset("user:lock_target")
    with TestClient(app) as client:
        statuses = []
        for _ in range(5):
            r = client.post("/api/auth/login", json={"username": "lock_target", "password": "WrongPassword!"})
            statuses.append(r.status_code)
        assert any(code in (423, 429) for code in statuses)


def test_workstation_bridge_hmac_authentication_and_replay_protection(monkeypatch):
    monkeypatch.setattr(local_bridge_agent, "SHARED_SECRET", "b" * 64)
    monkeypatch.setattr(local_bridge_agent, "discover_active_daemon", lambda: {"pid": 999, "lsVersion": "2.40.0"})
    monkeypatch.setattr(local_bridge_agent, "scan_local_repositories", lambda: [{"folder": "repo_a"}])

    with TestClient(local_bridge_agent.app) as ws_client:
        # Unsigned request rejected
        r_unsigned = ws_client.get("/v1/health")
        assert r_unsigned.status_code == 401

        # Replay timestamp (>60s old) rejected
        old_ts = str(int(time.time()) - 120)
        _, old_sig = sign_bridge_request("GET", "/v1/health", b"", "b" * 64, timestamp=old_ts)
        r_replay = ws_client.get("/v1/health", headers={"X-Bridge-Timestamp": old_ts, "X-Bridge-Signature": old_sig})
        assert r_replay.status_code == 401

        # Properly signed request succeeds
        ts, sig = sign_bridge_request("GET", "/v1/health", b"", "b" * 64)
        r_ok = ws_client.get("/v1/health", headers={"X-Bridge-Timestamp": ts, "X-Bridge-Signature": sig})
        assert r_ok.status_code == 200
        assert r_ok.json()["repositories_count"] == 1


def test_standard_db_password_and_jwt_secret_auto_resolution():
    panel_jwt = "f" * 64
    cfg = Settings(
        database_url="",
        app_secret_key="replace-with-64-byte-hex-secret",
        jwt_secret=panel_jwt,
        db_host="postgres",
        db_port=5432,
        db_name="alvoice_control",
        db_user="alvoice",
        db_password="db_1f5dedadf3214c9853c6ac1f",
        allowed_origins="https://voice.example.com",
    )
    assert cfg.database_url == "postgresql+psycopg://alvoice:db_1f5dedadf3214c9853c6ac1f@postgres:5432/alvoice_control"
    assert cfg.app_secret_key == panel_jwt
    assert cfg.parsed_allowed_origins == []


def test_concise_spoken_summary_tag_separation_and_neural_tts_endpoint(monkeypatch):
    import app.api.voice_routes as voice_routes
    from app.voice.orchestrator import (
        VOICE_HINT_SUFFIX,
        build_spoken_summary,
        sanitize_conversation_payload,
        split_written_and_spoken_response,
    )

    raw_response = (
        "### Cambios aplicados\n"
        "Se modificó [voice_console.js](file:///srv/app/static/js/voice_console.js#L501-L606) y `/srv/app/main.py`.\n"
        "```python\nprint('ok')\n```\n"
        "- `.venv/bin/pytest -v server/tests/test_platform.py`: 5 passed\n\n"
        "<resumen_voz>Listo, ya separé los botones de audio y dejé la voz natural configurada.</resumen_voz>"
    )
    written, spoken = split_written_and_spoken_response(raw_response)
    assert "<resumen_voz>" not in written
    assert "### Cambios aplicados" in written
    assert spoken == "Listo, ya separé los botones de audio y dejé la voz natural configurada."

    # Fallback without <resumen_voz> stays concise, strips paths/headings/code, and avoids 460-char monologues
    fallback_spoken = build_spoken_summary(
        "### Verificación\nSe actualizó `/srv/projects/api/routes.py` (#L10-L24) con la validación de sesión. "
        "También se añadieron detalles extensos de arquitectura interna que no hace falta recitar completos en voz alta."
    )
    assert "/srv/projects" not in fallback_spoken
    assert "#L10" not in fallback_spoken
    assert len(fallback_spoken) <= 185

    sanitized = sanitize_conversation_payload(
        {
            "final_result": raw_response,
            "messages": [
                {"role": "user", "text": f"Revisa los logs{VOICE_HINT_SUFFIX}"},
                {"role": "assistant", "text": raw_response},
            ],
        }
    )
    assert sanitized["messages"][0]["text"] == "Revisa los logs"
    assert "<resumen_voz>" not in sanitized["messages"][1]["text"]
    assert sanitized["spoken_summary"] == "Listo, ya separé los botones de audio y dejé la voz natural configurada."

    async def fake_synth(text: str, voice: str, rate: str) -> bytes:
        assert voice == "es-CO-SalomeNeural"
        assert rate == "+12%"
        return b"ID3-FAKE-NEURAL-MP3"

    async def fake_open_stream(text: str, voice: str, rate: str):
        assert voice == "es-CO-SalomeNeural"
        assert rate == "+12%"

        async def _iter():
            yield b"ID3-STREAM-CHUNK-1"
            yield b"-CHUNK-2"

        return _iter()

    monkeypatch.setattr(voice_routes, "synthesize_neural_mp3", fake_synth)
    monkeypatch.setattr(voice_routes, "open_neural_mp3_stream", fake_open_stream)

    create_or_update_admin("voice_tester", "StrongPass#2026!Secure", reset_mfa=True)
    with TestClient(app) as client:
        unauth_tts = client.post("/api/voice/tts", json={"text": "Hola"})
        assert unauth_tts.status_code == 401
        unauth_stream = client.get("/api/voice/tts?text=Hola")
        assert unauth_stream.status_code == 401

        r1 = client.post("/api/auth/login", json={"username": "voice_tester", "password": "StrongPass#2026!Secure"})
        d1 = r1.json()
        code = generate_current_totp(d1["manual_secret"])
        r2 = client.post("/api/auth/verify-mfa", json={"challenge_token": d1["challenge_token"], "totp_code": code})
        csrf = r2.json()["csrf_token"]

        home = client.get("/")
        assert 'id="btn-dictate-audio"' in home.text
        assert 'id="btn-voice-toggle"' in home.text
        assert 'id="btn-mute-mic"' in home.text
        assert 'id="btn-discard-audio"' in home.text
        assert 'data-model="gemini-4-neon-medium"' in home.text
        assert 'data-model="gemini-4-carbon-medium"' in home.text
        assert 'id="btn-clear-project"' in home.text
        assert "media-src 'self' blob: data:" in home.headers["content-security-policy"]

        from app.voice.orchestrator import resolve_new_conversation_model

        assert resolve_new_conversation_model("gemini-4-neon-medium") == "gemini-4-neon-medium"
        assert resolve_new_conversation_model("gemini-4-carbon-medium") == "gemini-4-carbon-medium"
        assert resolve_new_conversation_model("unsupported-model") == "gemini-4-neon-medium"

        no_csrf_tts = client.post("/api/voice/tts", json={"text": "Listo."})
        assert no_csrf_tts.status_code == 403

        ok_tts = client.post(
            "/api/voice/tts",
            headers={"X-CSRF-Token": csrf},
            json={"text": "Listo, cambios aplicados."},
        )
        assert ok_tts.status_code == 200
        assert ok_tts.headers["content-type"].startswith("audio/mpeg")
        assert ok_tts.content == b"ID3-FAKE-NEURAL-MP3"

        ok_stream = client.get("/api/voice/tts?text=Listo+en+streaming")
        assert ok_stream.status_code == 200
        assert ok_stream.headers["content-type"].startswith("audio/mpeg")
        assert ok_stream.content == b"ID3-STREAM-CHUNK-1-CHUNK-2"

        assert 'id="file-inspector-modal"' in home.text
        import app.api.workspace_routes as workspace_routes

        monkeypatch.setattr(workspace_routes, "bridge_client", FakeBridgeClient())
        insp = client.get("/api/workspace/file-inspect?path=/srv/projects/billing_core/tax.py&start_line=1&end_line=1")
        assert insp.status_code == 200
        assert insp.json()["additions"] == 1
        assert "+new = 2" in insp.json()["diff"]

        assert 'id="empty-favorites"' in home.text
        no_csrf_fav = client.post("/api/workspace/conversations/conv-101/annotations", json={"starred": True})
        assert no_csrf_fav.status_code == 403
        fav_resp = client.post(
            "/api/workspace/conversations/conv-101/annotations",
            headers={"X-CSRF-Token": csrf},
            json={"starred": True, "pinned": True},
        )
        assert fav_resp.status_code == 200
        assert fav_resp.json()["starred"] is True
        assert fav_resp.json()["pinned"] is True

        assert 'id="toast-banner"' in home.text
        assert 'id="nav-notifications"' in home.text
        assert 'id="context-running-badge"' in home.text
        assert 'id="btn-refresh-chat"' in home.text
        assert 'id="pull-refresh-indicator"' in home.text
        sw_text = client.get("/sw.js").text
        assert "notificationclick" in sw_text


def test_parallel_conversations_do_not_cancel_each_other_and_running_sorted_first(monkeypatch):
    import asyncio

    class ConcurrentFakeBridge(FakeBridgeClient):
        def __init__(self) -> None:
            super().__init__()
            self.cancelled_ids: list[str] = []
            self.polls_by_conv: dict[str, int] = {}

        async def create_conversation(self, prompt: str, title: str = "", project_folder: str = "", project_id: str = "", model: str = "inherit"):
            cid = f"conv-{len(self.polls_by_conv) + 1}"
            self.polls_by_conv[cid] = 0
            return {"conversation_id": cid, "project_folder": project_folder, "run_state": "RUN_STATE_RUNNING"}

        async def get_conversation(self, conversation_id: str):
            cnt = self.polls_by_conv.get(conversation_id, 0) + 1
            self.polls_by_conv[conversation_id] = cnt
            if cnt < 3:
                return {
                    "id": conversation_id,
                    "title": f"Task {conversation_id}",
                    "run_state": "RUN_STATE_RUNNING",
                    "project_name": "",
                    "step_count": cnt,
                    "last_tool": "run_command",
                    "final_result": "",
                    "files_affected": [],
                }
            return {
                "id": conversation_id,
                "title": f"Task {conversation_id}",
                "run_state": "RUN_STATE_IDLE",
                "project_name": "",
                "step_count": 3,
                "last_tool": "run_command",
                "final_result": f"Done {conversation_id}",
                "files_affected": [],
            }

        async def cancel_conversation(self, conversation_id: str):
            self.cancelled_ids.append(conversation_id)
            return {"conversation_id": conversation_id, "cancelled": True}

    concurrent_bridge = ConcurrentFakeBridge()
    monkeypatch.setattr(ws_routes, "voice_orchestrator", VoiceExecutionOrchestrator(client=concurrent_bridge, poll_interval=0.05))

    create_or_update_admin("parallel_user", "StrongPass#2026!Secure", reset_mfa=True)
    with TestClient(app) as client:
        r1 = client.post("/api/auth/login", json={"username": "parallel_user", "password": "StrongPass#2026!Secure"}).json()
        code = generate_current_totp(r1["manual_secret"])
        client.post("/api/auth/verify-mfa", json={"challenge_token": r1["challenge_token"], "totp_code": code})

        with client.websocket_connect("/ws/voice") as ws:
            assert ws.receive_json()["type"] == "session_ready"
            ws.send_json({"action": "utterance", "prompt": "First parallel task"})
            ws.send_json({"action": "utterance", "prompt": "Second parallel task"})

            completed_ids = set()
            for _ in range(16):
                ev = ws.receive_json()
                if ev["type"] == "execution_completed":
                    completed_ids.add(ev["conversation_id"])
                    if len(completed_ids) == 2:
                        break
            assert completed_ids == {"conv-1", "conv-2"}
            assert concurrent_bridge.cancelled_ids == []

    # Verify workstation list_conversations sorts running first, then favorites, then recent
    async def fake_rpc(path: str, payload: dict):
        return {
            "conversations": [
                {"id": "recent-1", "annotations": {"title": "Recent"}, "state": {"runState": "RUN_STATE_IDLE"}, "metadata": {}},
                {"id": "fav-1", "annotations": {"title": "Fav", "starred": True}, "state": {"runState": "RUN_STATE_IDLE"}, "metadata": {}},
                {"id": "run-1", "annotations": {"title": "Running"}, "state": {"runState": "RUN_STATE_RUNNING"}, "metadata": {}},
            ]
        }

    monkeypatch.setattr(local_bridge_agent, "call_daemon_rpc", fake_rpc)
    sorted_res = asyncio.run(local_bridge_agent.list_conversations(limit=10))
    assert [c["id"] for c in sorted_res["conversations"]] == ["run-1", "fav-1", "recent-1"]


def test_workstation_file_inspector_security_and_git_diff():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_etc:
        local_bridge_agent.inspect_repository_file("/etc/passwd")
    assert exc_etc.value.status_code in (403, 404)

    target_file = str(ROOT_DIR / "server" / "app" / "templates" / "console.html")
    result = local_bridge_agent.inspect_repository_file(f"file://{target_file}#L1-L5", start_line=1, end_line=5)
    assert result["filename"] == "console.html"
    assert result["repo_name"] == "ALVoice_Control"
    assert result["vcs"] == "git"
    assert any(ln["highlight"] for ln in result["lines"])


def test_persistent_pwa_session_cookie_samesite_lax_and_remember_device():
    create_or_update_admin("pwa_user", "StrongPass#2026!Secure", reset_mfa=True)
    with TestClient(app) as client:
        login_page = client.get("/login")
        assert login_page.status_code == 200
        assert 'id="remember-device"' in login_page.text

        # Remember device = True (default 30 days)
        r1 = client.post("/api/auth/login", json={"username": "pwa_user", "password": "StrongPass#2026!Secure"})
        d1 = r1.json()
        code = generate_current_totp(d1["manual_secret"])
        r2 = client.post(
            "/api/auth/verify-mfa",
            json={"challenge_token": d1["challenge_token"], "totp_code": code, "remember_device": True},
        )
        assert r2.status_code == 200
        set_cookies = r2.headers.get_list("set-cookie")
        sid_cookie = next(c for c in set_cookies if c.startswith("alvoice_sid="))
        assert "samesite=lax" in sid_cookie.lower()
        assert "max-age=2592000" in sid_cookie.lower()
        assert "expires=" in sid_cookie.lower()

        pwa_launch = client.get("/?source=pwa", follow_redirects=False)
        assert pwa_launch.status_code == 200

        # Remember device = False (short 12h session)
        with TestClient(app) as short_client:
            s1 = short_client.post("/api/auth/login", json={"username": "pwa_user", "password": "StrongPass#2026!Secure"}).json()
            s2 = short_client.post(
                "/api/auth/verify-mfa",
                json={
                    "challenge_token": s1["challenge_token"],
                    "totp_code": generate_current_totp(d1["manual_secret"]),
                    "remember_device": False,
                },
            )
            assert s2.status_code == 200
            short_sid = next(c for c in s2.headers.get_list("set-cookie") if c.startswith("alvoice_sid="))
            assert "max-age=43200" in short_sid.lower()
