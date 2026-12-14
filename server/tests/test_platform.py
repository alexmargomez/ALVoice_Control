import os
import sys
import tempfile
import time
from pathlib import Path

TEST_DB_FD, TEST_DB_PATH = tempfile.mkstemp(suffix=".sqlite3")
os.close(TEST_DB_FD)

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["APP_SECRET_KEY"] = "a" * 64
os.environ["BRIDGE_SHARED_SECRET"] = "b" * 64
os.environ["COOKIE_SECURE"] = "false"
os.environ["MAX_LOGIN_ATTEMPTS"] = "4"

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "server"))
sys.path.insert(0, str(ROOT_DIR / "workstation"))

import pytest
from fastapi.testclient import TestClient
from app.cli import create_or_update_admin
from app.config import get_settings
from app.main import app
from app.security.crypto import sign_bridge_request
from app.security.rate_limit import login_rate_limiter
from app.security.totp import generate_current_totp
from app.voice.orchestrator import VoiceExecutionOrchestrator
import app.api.ws_routes as ws_routes
import local_bridge_agent


class FakeBridgeClient:
    def __init__(self) -> None:
        self.polls = 0

    async def health(self):
        return {"status": "online", "daemon_pid": 1234, "daemon_version": "2.40.0", "repositories_count": 3}

    async def list_projects(self):
        return [{"folder": "billing_core", "path": "/srv/projects/billing_core", "vcs": "git", "branch": "develop", "project_id": "p-1"}]

    async def list_conversations(self, limit: int = 40):
        return [{"id": "conv-101", "title": "Fix tax rounding", "summary": "Tax fix", "run_state": "RUN_STATE_IDLE", "project_name": "billing_core"}]

    async def create_conversation(self, prompt: str, title: str = "", project_folder: str = "", project_id: str = ""):
        self.polls = 0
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


@pytest.fixture(scope="module", autouse=True)
def setup_admin_and_cleanup():
    get_settings.cache_clear()
    create_or_update_admin("ops_admin", "StrongPass#2026!Secure", reset_mfa=True)
    create_or_update_admin("lock_target", "StrongPass#2026!Secure", reset_mfa=True)
    yield
    try:
        os.unlink(TEST_DB_PATH)
    except OSError:
        pass


def test_security_headers_and_unauthenticated_redirect():
    with TestClient(app) as client:
        resp = client.get("/", follow_redirects=False)
        assert resp.status_code == 302
        assert resp.headers["location"] == "/login"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert "default-src 'self'" in resp.headers["content-security-policy"]


def test_full_mfa_enrollment_csrf_websocket_and_audit_logging(monkeypatch):
    fake_bridge = FakeBridgeClient()
    fast_orchestrator = VoiceExecutionOrchestrator(client=fake_bridge, poll_interval=0.05)
    monkeypatch.setattr(ws_routes, "voice_orchestrator", fast_orchestrator)

    with TestClient(app) as client:
        # Step 1: Password login -> triggers initial MFA QR enrollment
        r1 = client.post("/api/auth/login", json={"username": "ops_admin", "password": "StrongPass#2026!Secure"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["step"] == "enroll_mfa"
        assert d1["qr_data_url"].startswith("data:image/png;base64,")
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

        # Authenticated console loads
        home = client.get("/")
        assert home.status_code == 200
        assert "Consola de Voz Continua" in home.text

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
