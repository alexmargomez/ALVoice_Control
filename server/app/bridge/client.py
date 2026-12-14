import json
import urllib.parse
from typing import Any
import httpx
from app.config import get_settings
from app.database import SessionLocal
from app.security.crypto import sign_bridge_request
from app.security.ssh_keys import get_or_create_bridge_secret


class BridgeUnavailableError(RuntimeError):
    pass


class WorkstationBridgeClient:
    def __init__(self, base_url: str | None = None, shared_secret: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.bridge_upstream_url).rstrip("/")
        self._explicit_secret = shared_secret
        self.timeout = timeout or settings.bridge_timeout_seconds

    def _resolve_secret(self) -> str:
        if self._explicit_secret:
            return self._explicit_secret
        with SessionLocal() as db:
            return get_or_create_bridge_secret(db)

    async def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8") if payload is not None else b""
        secret = self._resolve_secret()
        ts, sig = sign_bridge_request(method, path, body_bytes, secret)
        headers = {
            "X-Bridge-Timestamp": ts,
            "X-Bridge-Signature": sig,
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.request(method, f"{self.base_url}{path}", content=body_bytes, headers=headers)
        except httpx.HTTPError as exc:
            raise BridgeUnavailableError(f"Workstation tunnel unreachable: {exc}") from exc

        if resp.status_code >= 400:
            detail = resp.text[:300]
            try:
                detail = resp.json().get("detail", detail)
            except Exception:
                pass
            raise BridgeUnavailableError(f"Workstation error ({resp.status_code}): {detail}")
        return resp.json() if resp.content else {}

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/v1/health")

    async def list_projects(self) -> list[dict[str, Any]]:
        data = await self._request("GET", "/v1/projects")
        return data.get("projects", [])

    async def list_conversations(self, limit: int = 40) -> list[dict[str, Any]]:
        data = await self._request("GET", f"/v1/conversations?limit={int(limit)}")
        return data.get("conversations", [])

    async def get_conversation(self, conversation_id: str) -> dict[str, Any]:
        safe_id = urllib.parse.quote(conversation_id, safe="")
        return await self._request("GET", f"/v1/conversations/{safe_id}")

    async def create_conversation(
        self,
        prompt: str,
        title: str = "",
        project_folder: str = "",
        project_id: str = "",
        model: str = "inherit",
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/v1/conversations",
            {
                "prompt": prompt,
                "title": title,
                "project_folder": project_folder,
                "project_id": project_id,
                "model": model or "inherit",
            },
        )

    async def send_message(self, conversation_id: str, prompt: str) -> dict[str, Any]:
        safe_id = urllib.parse.quote(conversation_id, safe="")
        return await self._request("POST", f"/v1/conversations/{safe_id}/messages", {"prompt": prompt})

    async def cancel_conversation(self, conversation_id: str) -> dict[str, Any]:
        safe_id = urllib.parse.quote(conversation_id, safe="")
        return await self._request("POST", f"/v1/conversations/{safe_id}/cancel", {})

    async def update_conversation_annotations(
        self,
        conversation_id: str,
        starred: bool | None = None,
        pinned: bool | None = None,
    ) -> dict[str, Any]:
        safe_id = urllib.parse.quote(conversation_id, safe="")
        body: dict[str, Any] = {}
        if starred is not None:
            body["starred"] = starred
        if pinned is not None:
            body["pinned"] = pinned
        return await self._request("POST", f"/v1/conversations/{safe_id}/annotations", body)

    async def inspect_file(self, path: str, start_line: int = 0, end_line: int = 0) -> dict[str, Any]:
        qs = urllib.parse.urlencode(
            {
                "path": path,
                "start_line": max(0, int(start_line or 0)),
                "end_line": max(0, int(end_line or 0)),
            }
        )
        return await self._request("GET", f"/v1/files/inspect?{qs}")


bridge_client = WorkstationBridgeClient()
