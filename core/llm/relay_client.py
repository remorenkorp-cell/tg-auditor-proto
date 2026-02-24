from __future__ import annotations

from typing import Any, Dict

import httpx
from fastapi import HTTPException, status


class RelayClient:
    def __init__(self, base_url: str, auth_token: str, timeout: int = 60) -> None:
        if not base_url:
            raise ValueError("RELAY_BASE_URL is not configured")
        if not auth_token:
            raise ValueError("RELAY_AUTH_TOKEN is not configured")
        self.base_url = base_url.rstrip("/")
        self.auth_token = auth_token
        self.timeout = timeout

    async def analyze(self, request_id: str, schema_version: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.auth_token}"}
        body = {
            "request_id": request_id,
            "schema_version": schema_version,
            "payload": payload,
        }

        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout) as client:
                response = await client.post("/v1/analyze", json=body, headers=headers)
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="Relay timeout") from exc
        except httpx.RequestError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Relay request failed") from exc

        if response.status_code in (401, 403):
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Relay unauthorized")
        if response.status_code >= 400:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Relay error")

        try:
            data = response.json()
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Relay returned invalid JSON") from exc

        return data
