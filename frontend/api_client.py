"""Thin HTTP client for the chatbot REST API (no Streamlit imports)."""

import json
import os
from collections.abc import Iterator
from typing import Any

import httpx

DEFAULT_API_URL = "http://localhost:8000/api/v1"


def api_url() -> str:
    return os.environ.get("CHATBOT_API_URL", DEFAULT_API_URL).rstrip("/")


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _raise_for_error(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        body = response.json()
        detail = body.get("detail", response.text)
    except ValueError:
        detail = response.text or response.reason_phrase
    if isinstance(detail, list):  # FastAPI validation errors
        detail = "; ".join(
            f"{'.'.join(str(p) for p in item.get('loc', [])[1:])}: {item.get('msg', '')}"
            for item in detail
        )
    raise ApiError(response.status_code, str(detail))


class ApiClient:
    def __init__(self, http: httpx.Client, token: str | None = None) -> None:
        self._http = http
        self._token = token

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"} if self._token else {}

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._http.request(method, path, headers=self._headers, **kwargs)
        except httpx.HTTPError as exc:
            raise ApiError(0, f"Cannot reach the API at {self._http.base_url}: {exc}") from exc
        _raise_for_error(response)
        return response.json() if response.content else None

    # ------------------------------------------------------------------- auth
    def register(self, username: str, email: str, password: str, full_name: str) -> dict:
        return self._request(
            "POST",
            "/auth/register",
            json={
                "username": username,
                "email": email,
                "password": password,
                "full_name": full_name,
            },
        )

    def login(self, username: str, password: str) -> dict:
        return self._request(
            "POST", "/auth/login", json={"username": username, "password": password}
        )

    def me(self) -> dict:
        return self._request("GET", "/auth/me")

    def update_profile(self, full_name: str, email: str) -> dict:
        return self._request("PATCH", "/auth/me", json={"full_name": full_name, "email": email})

    def change_password(self, current_password: str, new_password: str) -> None:
        self._request(
            "POST",
            "/auth/change-password",
            json={"current_password": current_password, "new_password": new_password},
        )

    # --------------------------------------------------------------- sessions
    def list_sessions(self, limit: int = 100) -> list[dict]:
        return self._request("GET", "/sessions", params={"limit": limit})

    def list_messages(self, session_id: str) -> list[dict]:
        return self._request("GET", f"/sessions/{session_id}/messages")

    def rename_session(self, session_id: str, title: str) -> dict:
        return self._request("PATCH", f"/sessions/{session_id}", json={"title": title})

    def delete_session(self, session_id: str) -> None:
        self._request("DELETE", f"/sessions/{session_id}")

    # ------------------------------------------------------------------- chat
    def stream_chat(self, question: str, session_id: str | None, mode: str) -> Iterator[dict]:
        """Yield server-sent events (dicts) until the stream ends."""
        payload = {"question": question, "session_id": session_id, "mode": mode}
        timeout = httpx.Timeout(600.0, connect=10.0)
        try:
            with self._http.stream(
                "POST", "/chat/stream", json=payload, headers=self._headers, timeout=timeout
            ) as response:
                if not response.is_success:
                    response.read()
                    _raise_for_error(response)
                for line in response.iter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line.removeprefix("data: ")
                    if data == "[DONE]":
                        return
                    yield json.loads(data)
        except httpx.HTTPError as exc:
            raise ApiError(0, f"Connection to the API was lost: {exc}") from exc

    # ------------------------------------------------------------------ usage
    def usage_summary(self) -> dict:
        return self._request("GET", "/usage/summary")

    def usage_daily(self, days: int) -> list[dict]:
        return self._request("GET", "/usage/daily", params={"days": days})

    def usage_monthly(self, months: int) -> list[dict]:
        return self._request("GET", "/usage/monthly", params={"months": months})

    def usage_by_session(self, limit: int = 100) -> list[dict]:
        return self._request("GET", "/usage/sessions", params={"limit": limit})

    # -------------------------------------------------------------- knowledge
    def sync_folder(self, folder: str) -> dict:
        return self._request("POST", "/knowledge/sync-folder", json={"folder": folder})

    def ingest_folder(self, folder: str) -> dict:
        return self._request("POST", "/knowledge/ingest-folder", json={"folder": folder})
