"""Async HTTP client for the real REDLINE API."""

from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_BASE_URL = "https://redline.nohumannearby.com"
DEFAULT_TIMEOUT = 60.0
ANALYZE_TIMEOUT = 900.0


class RedlineAPIError(Exception):
    """Raised on any non-2xx response from the REDLINE API."""

    def __init__(self, status: int, error: str, message: str | None = None) -> None:
        self.status = status
        self.error = error
        self.message = message
        detail = f"HTTP {status}: {error}"
        if message:
            detail = f"{detail} - {message}"
        super().__init__(detail)


class RedlineClient:
    """Client for the four real REDLINE API routes.

    Environment is read at call time so a missing key never crashes at import.
    """

    def __init__(self) -> None:
        self._api_key = os.environ.get("REDLINE_API_KEY")
        base = os.environ.get("REDLINE_API_BASE", DEFAULT_BASE_URL)
        self._base_url = base.rstrip("/")

    @property
    def api_key(self) -> str | None:
        return self._api_key

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise RedlineAPIError(
                status=0,
                error="config",
                message="REDLINE_API_KEY is not set.",
            )
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
        }

    async def _request(
        self,
        method: str,
        path: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(
                method,
                url,
                headers=self._headers(),
                json=json_body,
                params=params,
            )
        if response.status_code < 200 or response.status_code >= 300:
            error = f"HTTP {response.status_code}"
            message: str | None = None
            try:
                body = response.json()
                if isinstance(body, dict):
                    raw_error = body.get("error")
                    if isinstance(raw_error, str) and raw_error:
                        error = raw_error
                    raw_message = body.get("message")
                    if isinstance(raw_message, str) and raw_message:
                        message = raw_message
            except ValueError:
                text = response.text.strip()
                if text:
                    message = text[:500]
            raise RedlineAPIError(status=response.status_code, error=error, message=message)
        try:
            data = response.json()
        except ValueError as exc:
            raise RedlineAPIError(
                status=response.status_code,
                error="Invalid JSON response",
                message=str(exc),
            ) from exc
        if not isinstance(data, dict):
            raise RedlineAPIError(
                status=response.status_code,
                error="Unexpected response shape",
                message="Expected a JSON object.",
            )
        return data

    async def analyze(self, filename: str, content_b64: str, content_type: str) -> dict[str, Any]:
        """POST /api/v1/analyze. Long documents can take minutes: 900 s timeout."""
        return await self._request(
            "POST",
            "/api/v1/analyze",
            timeout=ANALYZE_TIMEOUT,
            json_body={
                "filename": filename,
                "content": content_b64,
                "contentType": content_type,
            },
        )

    async def history(self, limit: int, offset: int) -> dict[str, Any]:
        """GET /api/v1/history."""
        return await self._request(
            "GET",
            "/api/v1/history",
            params={"limit": limit, "offset": offset},
        )

    async def analysis(self, analysis_id: str) -> dict[str, Any]:
        """GET /api/v1/analysis/{id}."""
        from urllib.parse import quote

        encoded = quote(analysis_id, safe="")
        return await self._request("GET", f"/api/v1/analysis/{encoded}")

    async def usage(self) -> dict[str, Any]:
        """GET /api/v1/usage."""
        return await self._request("GET", "/api/v1/usage")
