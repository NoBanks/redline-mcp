"""REDLINE API client wrapper."""

import os
from typing import Any

import httpx
from pydantic import BaseModel


class REDLINEAPIError(Exception):
    """Custom exception for REDLINE API errors."""

    def __init__(self, status_code: int, message: str, details: dict[str, Any] | None = None):
        self.status_code = status_code
        self.message = message
        self.details = details or {}
        super().__init__(f"REDLINE API error ({status_code}): {message}")


class REDLINEClient:
    """Async client for the REDLINE backend API."""

    def __init__(self):
        self.api_base = os.environ.get("REDLINE_API_BASE")
        self.api_key = os.environ.get("REDLINE_API_KEY")
        self.firm_id = os.environ.get("REDLINE_FIRM_ID")

        if not self.api_base:
            raise ValueError("REDLINE_API_BASE environment variable is required")
        if not self.api_key:
            raise ValueError("REDLINE_API_KEY environment variable is required")

        self.base_url = self.api_base.rstrip("/")
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the async HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=60.0,
            )
        return self._client

    async def post(self, path: str, json: dict[str, Any]) -> dict[str, Any]:
        """Make a POST request to the REDLINE API.

        Args:
            path: API endpoint path (e.g., "/v1/redline")
            json: Request body as dictionary

        Returns:
            Response JSON as dictionary

        Raises:
            REDLINEAPIError: If the API returns an error status code
        """
        client = await self._get_client()

        headers: dict[str, str] = {}
        if self.firm_id:
            headers["X-Firm-ID"] = self.firm_id

        try:
            response = await client.post(path, json=json, headers=headers)
        except httpx.TimeoutException as e:
            raise REDLINEAPIError(
                status_code=408,
                message="Request timed out",
                details={"original_error": str(e)},
            )
        except httpx.RequestError as e:
            raise REDLINEAPIError(
                status_code=0,
                message=f"Request failed: {e}",
                details={"original_error": str(e)},
            )

        if not response.is_success:
            try:
                error_body = response.json()
                error_message = error_body.get("error", response.text)
                error_details = error_body.get("details", {})
            except Exception:
                error_message = response.text or "Unknown error"
                error_details = {}

            raise REDLINEAPIError(
                status_code=response.status_code,
                message=error_message,
                details=error_details,
            )

        return response.json()

    async def close(self) -> None:
        """Close the HTTP client connection."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "REDLINEClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()
