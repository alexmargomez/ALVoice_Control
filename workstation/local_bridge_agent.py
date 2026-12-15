#!/usr/bin/env python3
import glob
import hashlib
import hmac
import json
import os
import subprocess
import time
import urllib.parse
from pathlib import Path
from typing import Any
import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

BIND_HOST = os.getenv("WORKSTATION_BIND_HOST", "127.0.0.1")
BIND_PORT = int(os.getenv("WORKSTATION_BIND_PORT", "19443"))
SHARED_SECRET = os.getenv("BRIDGE_SHARED_SECRET", "")
DAEMON_DIR = os.path.expanduser(os.getenv("WORKSTATION_DAEMON_DIR", "~/.gemini/antigravity/daemon"))
PROJECTS_META_DIR = os.path.expanduser(os.getenv("WORKSTATION_PROJECTS_META_DIR", "~/.gemini/config/projects"))
REPOS_ROOT = os.path.expanduser(os.getenv("WORKSTATION_REPOSITORIES_ROOT", "/srv/projects"))

app = FastAPI(title="ALVoice Workstation Connector", docs_url=None, redoc_url=None, openapi_url=None)


def _verify_hmac(method: str, path: str, body: bytes, timestamp: str, signature: str) -> bool:
    if not SHARED_SECRET or len(SHARED_SECRET) < 16:
        return False
    try:
        ts_val = int(timestamp)
    except (TypeError, ValueError):
        return False
    if abs(int(time.time()) - ts_val) > 60:
        return False
    digest = hashlib.sha256(body).hexdigest()
    canonical = f"{timestamp}\n{method.upper()}\n{path}\n{digest}".encode("utf-8")
    expected = hmac.new(SHARED_SECRET.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


@app.middleware("http")
async def enforce_hmac_signature(request: Request, call_next):
    body = await request.body()
    ts = request.headers.get("x-bridge-timestamp", "")
    sig = request.headers.get("x-bridge-signature", "")
    full_path = request.url.path
    if request.url.query:
        full_path = f"{full_path}?{request.url.query}"
    if not _verify_hmac(request.method, full_path, body, ts, sig):
        return JSONResponse({"detail": "Invalid bridge signature"}, status_code=status.HTTP_401_UNAUTHORIZED)
    return await call_next(request)


def discover_active_daemon() -> dict[str, Any]:
    pattern = os.path.join(DAEMON_DIR, "hub_*.json")
    candidates = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    for filepath in candidates:
        try:
            with open(filepath, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            pid = int(data["pid"])
            os.kill(pid, 0)
            return data
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            continue
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Workstation engine daemon is not running")


async def call_daemon_rpc(rpc_path: str, payload: dict[str, Any], timeout: float = 25.0) -> dict[str, Any]:
    daemon = discover_active_daemon()
    url = f"http://127.0.0.1:{daemon['httpPort']}{rpc_path}"
    headers = {
        "Content-Type": "application/json",
        "Connect-Protocol-Version": "1",
        "x-antigravity-csrf-token": daemon["csrfToken"],
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
    if resp.status_code >= 400:
        raise HTTPException(status_code=resp.status_code, detail=f"Daemon RPC error: {resp.text[:300]}")
    return resp.json() if resp.content else {}


def load_registered_projects_index() -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    by_id: dict[str, dict[str, str]] = {}
    id_by_path: dict[str, str] = {}
    if not os.path.isdir(PROJECTS_META_DIR):
        return by_id, id_by_path
    for entry in os.scandir(PROJECTS_META_DIR):
        if not entry.is_file() or not entry.name.endswith(".json"):
            continue
        try:
            with open(entry.path, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            pid = meta.get("id", "")
            name = meta.get("name", "")
            resources = meta.get("projectResources", {}).get("resources", [])
            folder_uri = resources[0].get("folderUri", "") if resources else ""
            folder_path = urllib.parse.unquote(folder_uri.removeprefix("file://")) if folder_uri.startswith("file://") else ""
            if pid:
                by_id[pid] = {"id": pid, "name": name or os.path.basename(folder_path), "path": folder_path}
                if folder_path:
                    id_by_path[os.path.realpath(folder_path)] = pid
        except Exception:
            continue
    return by_id, id_by_path


def _read_git_branch(repo_dir: Path) -> str:
    head_file = repo_dir / ".git" / "HEAD"
    try:
        raw = head_file.read_text(encoding="utf-8").strip()
        if raw.startswith("ref: refs/heads/"):
            return raw.removeprefix("ref: refs/heads/")
        return raw[:8]
    except OSError:
        return ""


def scan_local_repositories() -> list[dict[str, Any]]:
    _, id_by_path = load_registered_projects_index()
    root = Path(REPOS_ROOT)
    if not root.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        vcs = "none"
        branch = ""
        if (child / ".git").exists():
            vcs = "git"
            branch = _read_git_branch(child)
        elif (child / ".svn").exists():
            vcs = "svn"
        real = os.path.realpath(child)
        items.append(
            {
                "folder": child.name,
                "path": str(child),
                "vcs": vcs,
                "branch": branch,
                "project_id": id_by_path.get(real, ""),
            }
        )
    return items


def _resolve_safe_project_path(folder_name: str) -> Path:
    clean = os.path.basename(folder_name.strip())
    if not clean or clean in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid project folder name")
    root = Path(REPOS_ROOT).resolve()
    candidate = (root / clean).resolve()
    if root not in candidate.parents or not candidate.is_dir():
        raise HTTPException(status_code=404, detail=f"Project folder '{clean}' not found")
    return candidate


async def ensure_project_id_for_folder(folder_name: str) -> tuple[str, str]:
    target_dir = _resolve_safe_project_path(folder_name)
    _, id_by_path = load_registered_projects_index()
    real_target = os.path.realpath(target_dir)
    if real_target in id_by_path:
        return id_by_path[real_target], target_dir.name
    folder_uri = target_dir.as_uri()
    created = await call_daemon_rpc(
        "/exa.language_server_pb.LanguageServerService/CreateProject",
        {
            "project": {
                "name": target_dir.name,
                "projectResources": {"resources": [{"folderUri": folder_uri}]},
            }
        },
    )
    proj = created.get("project", created)
    project_id = proj.get("id") or created.get("projectId") or ""
    return project_id, target_dir.name


def _clean_user_text(raw_text: str) -> str:
    text = (raw_text or "").strip()
    if not text or text.startswith("<SYSTEM_MESSAGE>"):
        return ""
    return text


def extract_trajectory_summary(traj_payload: dict[str, Any]) -> dict[str, Any]:
    steps = traj_payload.get("trajectory", {}).get("steps", [])
    final_response = ""
    active_step = ""
    files_touched: set[str] = set()
    messages: list[dict[str, str]] = []
    pending_assistant = ""

    for step in steps:
        stype = step.get("type", "")
        if stype == "CORTEX_STEP_TYPE_USER_INPUT":
            ui = step.get("userInput", {}) or {}
            raw_user = ui.get("userResponse") or ""
            if not raw_user:
                items = ui.get("items") or []
                if items and isinstance(items[0], dict):
                    raw_user = items[0].get("text") or ""
            clean_user = _clean_user_text(raw_user)
            if clean_user:
                if pending_assistant:
                    messages.append({"role": "assistant", "text": pending_assistant})
                    pending_assistant = ""
                messages.append({"role": "user", "text": clean_user})
        elif stype == "CORTEX_STEP_TYPE_PLANNER_RESPONSE":
            pr = step.get("plannerResponse", {})
            text = (pr.get("modifiedResponse") or pr.get("response") or "").strip()
            if text:
                final_response = text
                pending_assistant = text
            for tc in pr.get("toolCalls", []) or []:
                tname = tc.get("name") or tc.get("toolName") or ""
                if tname:
                    active_step = tname
                args_raw = tc.get("argumentsJson") or tc.get("arguments") or {}
                if isinstance(args_raw, str):
                    try:
                        args_raw = json.loads(args_raw)
                    except Exception:
                        args_raw = {}
                if isinstance(args_raw, dict):
                    for key in ("Path", "TargetFile", "AbsolutePath"):
                        val = args_raw.get(key)
                        if isinstance(val, str) and val.strip():
                            files_touched.add(val.strip())

    if pending_assistant:
        messages.append({"role": "assistant", "text": pending_assistant})

    return {
        "step_count": len(steps),
        "last_tool": active_step,
        "final_result": final_response,
        "files_affected": sorted(files_touched),
        "messages": messages[-30:],
    }


class CreateConversationPayload(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)
    title: str = ""
    project_folder: str = ""
    project_id: str = ""
    model: str = "inherit"


class SendMessagePayload(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)


class UpdateConversationAnnotationsPayload(BaseModel):
    starred: bool | None = None
    pinned: bool | None = None


_BLOCKED_DIR_NAMES = {".ssh", ".gnupg", ".aws", ".kube", ".docker", "alvoice"}
_BLOCKED_FILE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "workstation.env",
    "authorized_keys",
    "id_rsa",
    "id_ed25519",
}


def _find_enclosing_vcs_root(file_path: Path) -> tuple[Path | None, str]:
    for parent in (file_path.parent, *file_path.parents):
        if (parent / ".git").exists():
            return parent, "git"
        if (parent / ".svn").exists():
            return parent, "svn"
    return None, "none"


def _resolve_inspectable_file(raw_path: str) -> tuple[Path, Path | None, str]:
    cleaned = urllib.parse.unquote((raw_path or "").strip())
    if cleaned.startswith("file://"):
        cleaned = cleaned.removeprefix("file://")
    cleaned = cleaned.split("#", 1)[0].strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Missing file path")

    try:
        target = Path(cleaned).expanduser().resolve()
    except OSError as exc:
        raise HTTPException(status_code=400, detail="Invalid file path") from exc

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"File '{os.path.basename(cleaned)}' not found")

    lower_name = target.name.lower()
    if lower_name in _BLOCKED_FILE_NAMES or lower_name.endswith((".pem", ".key")):
        raise HTTPException(status_code=403, detail="Access to sensitive credential files is restricted")

    if any(part in _BLOCKED_DIR_NAMES for part in target.parts):
        raise HTTPException(status_code=403, detail="Access to protected directory is restricted")

    target_str = str(target)
    if target_str.startswith(("/etc/", "/proc/", "/sys/", "/root/")):
        raise HTTPException(status_code=403, detail="System files cannot be inspected")

    repo_root, vcs = _find_enclosing_vcs_root(target)
    allowed = False

    repos_base = Path(REPOS_ROOT).expanduser().resolve()
    if repos_base.is_dir() and (target == repos_base or repos_base in target.parents):
        allowed = True

    if not allowed:
        _, id_by_path = load_registered_projects_index()
        for reg_path in id_by_path:
            reg_resolved = Path(reg_path).resolve()
            if reg_resolved in target.parents:
                allowed = True
                break

    if not allowed and repo_root is not None:
        try:
            if os.stat(repo_root).st_uid == os.getuid():
                allowed = True
        except OSError:
            pass

    if not allowed:
        raise HTTPException(status_code=403, detail="File is outside authorized workspace repositories")

    return target, repo_root, vcs


def _run_vcs_cmd(args: list[str], cwd: Path | None = None) -> tuple[int, str]:
    try:
        res = subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=4.0,
            check=False,
        )
        return res.returncode, res.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def inspect_repository_file(raw_path: str, start_line: int = 0, end_line: int = 0) -> dict[str, Any]:
    target, repo_root, vcs = _resolve_inspectable_file(raw_path)
    try:
        file_size = target.stat().st_size
    except OSError as exc:
        raise HTTPException(status_code=404, detail="Unable to stat file") from exc

    if file_size > 1_500_000:
        raise HTTPException(status_code=413, detail="File too large for inline inspection")

    raw_bytes = target.read_bytes()
    if b"\x00" in raw_bytes[:4096]:
        raise HTTPException(status_code=415, detail="Binary files cannot be displayed as text")

    text_content = raw_bytes.decode("utf-8", errors="replace")
    all_lines = text_content.splitlines()
    total_lines = len(all_lines)

    rel_path = str(target.relative_to(repo_root)) if repo_root and repo_root in target.parents else target.name
    repo_name = repo_root.name if repo_root else ""

    diff_text = ""
    diff_source = ""
    if vcs == "git" and repo_root:
        code, out = _run_vcs_cmd(["git", "diff", "--no-color", "-U4", "HEAD", "--", rel_path], cwd=repo_root)
        if code != 0 or not out.strip():
            _, out = _run_vcs_cmd(["git", "diff", "--no-color", "-U4", "--", rel_path], cwd=repo_root)
        if out.strip():
            diff_text = out
            diff_source = "Cambios locales sin confirmar"
        else:
            tracked_code, _ = _run_vcs_cmd(["git", "ls-files", "--error-unmatch", "--", rel_path], cwd=repo_root)
            if tracked_code != 0:
                preview_lines = all_lines[:220]
                body = "\n".join(f"+{ln}" for ln in preview_lines)
                diff_text = f"--- /dev/null\n+++ b/{rel_path}\n@@ -0,0 +1,{len(preview_lines)} @@\n{body}"
                diff_source = "Archivo nuevo sin confirmar"
            else:
                _, head_out = _run_vcs_cmd(
                    ["git", "show", "--no-color", "--format=", "-U4", "HEAD", "--", rel_path],
                    cwd=repo_root,
                )
                if head_out.strip():
                    diff_text = head_out
                    diff_source = "Último commit (HEAD)"
    elif vcs == "svn" and repo_root:
        _, out = _run_vcs_cmd(["svn", "diff", rel_path], cwd=repo_root)
        if out.strip():
            diff_text = out
            diff_source = "Cambios SVN locales"

    additions = 0
    deletions = 0
    for dline in diff_text.splitlines():
        if dline.startswith("+") and not dline.startswith("+++"):
            additions += 1
        elif dline.startswith("-") and not dline.startswith("---"):
            deletions += 1

    if len(diff_text) > 48000:
        diff_text = diff_text[:48000] + "\n... (diff truncado para vista móvil)"

    s_line = max(0, int(start_line or 0))
    e_line = max(s_line, int(end_line or 0)) if s_line > 0 else 0
    if s_line > 0 and total_lines > 0:
        s_clamped = min(s_line, total_lines)
        e_clamped = min(max(s_clamped, e_line or s_clamped), total_lines)
        win_start = max(1, s_clamped - 18)
        win_end = min(total_lines, max(e_clamped + 24, win_start + 90))
    else:
        s_clamped, e_clamped = 0, 0
        win_start = 1
        win_end = min(total_lines, 240)

    excerpt = [
        {
            "num": idx,
            "text": all_lines[idx - 1][:500],
            "highlight": bool(s_clamped and s_clamped <= idx <= e_clamped),
        }
        for idx in range(win_start, win_end + 1)
    ]

    return {
        "filename": target.name,
        "path": str(target),
        "rel_path": rel_path,
        "repo_name": repo_name,
        "vcs": vcs,
        "total_lines": total_lines,
        "diff_source": diff_source,
        "diff": diff_text,
        "additions": additions,
        "deletions": deletions,
        "start_line": s_clamped,
        "end_line": e_clamped,
        "lines": excerpt,
    }


@app.get("/v1/files/inspect")
async def inspect_file_endpoint(path: str, start_line: int = 0, end_line: int = 0):
    return inspect_repository_file(path, start_line=start_line, end_line=end_line)


@app.get("/v1/health")
async def health():
    daemon = discover_active_daemon()
    repos = scan_local_repositories()
    return {
        "status": "online",
        "daemon_pid": daemon.get("pid"),
        "daemon_version": daemon.get("lsVersion", ""),
        "repositories_count": len(repos),
    }


@app.get("/v1/projects")
async def list_projects():
    return {"projects": scan_local_repositories()}


@app.get("/v1/conversations")
async def list_conversations(limit: int = 40):
    by_id, _ = load_registered_projects_index()
    raw = await call_daemon_rpc(
        "/product.v1.ConversationService/ListConversations",
        {"pageSize": max(1, min(limit, 100)), "includeArchived": False},
    )
    items = []
    for conv in raw.get("conversations", []):
        meta = conv.get("metadata", {})
        ann = conv.get("annotations", {})
        st = conv.get("state", {})
        pid = meta.get("projectId", "")
        pinfo = by_id.get(pid, {})
        title = ann.get("title") or st.get("summary") or "Untitled Conversation"
        items.append(
            {
                "id": conv.get("id", ""),
                "title": title,
                "summary": st.get("summary", ""),
                "run_state": st.get("runState", "RUN_STATE_IDLE"),
                "updated_at": st.get("updateTime") or meta.get("createTime", ""),
                "project_id": pid,
                "project_name": pinfo.get("name", ""),
                "project_path": pinfo.get("path", ""),
                "pinned": bool(ann.get("pinned", False)),
                "starred": bool(ann.get("starred", False)),
            }
        )
    items.sort(
        key=lambda item: (
            0 if item["run_state"] == "RUN_STATE_RUNNING" else 1 if (item["starred"] or item["pinned"]) else 2
        )
    )
    return {"conversations": items}


@app.get("/v1/conversations/{conversation_id}")
async def get_conversation_detail(conversation_id: str):
    by_id, _ = load_registered_projects_index()
    conv = await call_daemon_rpc(
        "/product.v1.ConversationService/GetConversation",
        {"conversationId": conversation_id},
    )
    traj = await call_daemon_rpc(
        "/exa.language_server_pb.LanguageServerService/GetCascadeTrajectory",
        {"cascadeId": conversation_id},
    )
    meta = conv.get("metadata", {})
    ann = conv.get("annotations", {})
    st = conv.get("state", {})
    pid = meta.get("projectId", "")
    pinfo = by_id.get(pid, {})
    summary_data = extract_trajectory_summary(traj)
    return {
        "id": conv.get("id", conversation_id),
        "title": ann.get("title") or st.get("summary") or "Conversation",
        "run_state": st.get("runState", "RUN_STATE_IDLE"),
        "updated_at": st.get("updateTime", ""),
        "project_id": pid,
        "project_name": pinfo.get("name", ""),
        "project_path": pinfo.get("path", ""),
        "pinned": bool(ann.get("pinned", False)),
        "starred": bool(ann.get("starred", False)),
        **summary_data,
    }


@app.post("/v1/conversations/{conversation_id}/annotations")
async def update_conversation_annotations(conversation_id: str, payload: UpdateConversationAnnotationsPayload):
    annotations_body: dict[str, Any] = {}
    if payload.starred is not None:
        annotations_body["starred"] = bool(payload.starred)
    if payload.pinned is not None:
        annotations_body["pinned"] = bool(payload.pinned)
    if not annotations_body:
        raise HTTPException(status_code=400, detail="No annotations provided")

    updated = await call_daemon_rpc(
        "/product.v1.ConversationService/UpdateConversation",
        {"conversationId": conversation_id, "annotations": annotations_body},
    )
    conv = updated.get("conversation", updated)
    ann = conv.get("annotations", {})
    return {
        "conversation_id": conv.get("id", conversation_id),
        "starred": bool(ann.get("starred", payload.starred or False)),
        "pinned": bool(ann.get("pinned", payload.pinned or False)),
    }


@app.post("/v1/conversations")
async def create_conversation(payload: CreateConversationPayload):
    project_id = payload.project_id.strip()
    project_name = ""
    if payload.project_folder.strip() and not project_id:
        project_id, project_name = await ensure_project_id_for_folder(payload.project_folder)

    rpc_body: dict[str, Any] = {"prompt": [{"text": payload.prompt}]}
    if payload.title.strip():
        rpc_body["title"] = payload.title.strip()
    if project_id:
        rpc_body["projectId"] = project_id
    if payload.model and payload.model != "inherit":
        rpc_body["model"] = payload.model

    res = await call_daemon_rpc("/product.v1.ConversationService/CreateConversation", rpc_body)
    conv = res.get("conversation", res)
    return {
        "conversation_id": conv.get("id", ""),
        "project_id": project_id,
        "project_folder": project_name or payload.project_folder,
        "run_state": conv.get("state", {}).get("runState", "RUN_STATE_RUNNING"),
    }


@app.post("/v1/conversations/{conversation_id}/messages")
async def send_message(conversation_id: str, payload: SendMessagePayload):
    await call_daemon_rpc(
        "/exa.language_server_pb.LanguageServerService/SendUserCascadeMessage",
        {"cascadeId": conversation_id, "items": [{"text": payload.prompt}]},
    )
    return {"conversation_id": conversation_id, "accepted": True}


@app.post("/v1/conversations/{conversation_id}/cancel")
async def cancel_conversation(conversation_id: str):
    await call_daemon_rpc(
        "/exa.language_server_pb.LanguageServerService/CancelCascadeInvocation",
        {"cascadeId": conversation_id},
    )
    return {"conversation_id": conversation_id, "cancelled": True}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=BIND_HOST, port=BIND_PORT, log_level="info")
