import json
import urllib.parse
from typing import Any
import httpx
from app.config import get_settings
from app.security.crypto import sign_bridge_request


class BridgeUnavailableError(RuntimeError):
    pass


class WorkstationBridgeClient:
    def __init__(self, base_url: str | None = None, shared_secret: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.bridge_upstream_url).rstrip("/")
        self.shared_secret = shared_secret or settings.bridge_shared_secret
        self.timeout = timeout or settings.bridge_timeout_seconds

    async def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8") if payload is not None else b""
        ts, sig = sign_bridge_request(method, path, body_bytes, self.shared_secret)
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
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/v1/conversations",
            {"prompt": prompt, "title": title, "project_folder": project_folder, "project_id": project_id},
        )

    async def send_message(self, conversation_id: str, prompt: str) -> dict[str, Any]:
        safe_id = urllib.parse.quote(conversation_id, safe="")
        return await self._request("POST", f"/v1/conversations/{safe_id}/messages", {"prompt": prompt})

    async def cancel_conversation(self, conversation_id: str) -> dict[str, Any]:
        safe_id = urllib.parse.quote(conversation_id, safe="")
        return await self._request("POST", f"/v1/conversations/{safe_id}/cancel", {})


bridge_client = WorkstationBridgeClient()
