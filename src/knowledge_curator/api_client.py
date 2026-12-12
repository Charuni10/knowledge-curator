"""Thin HTTP client for the backend/ FastAPI app.

The CLI (and the MCP server) no longer touch sqlite3 directly -- the backend is the
single source of truth now, with per-user data. This client handles login, caches
tokens to a local file, and transparently refreshes an expired access token once
before giving up and telling the caller to log in again.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
CREDENTIALS_PATH = Path.home() / ".knowledge_curator" / "credentials.json"


class NotLoggedInError(RuntimeError):
    pass


class ApiError(RuntimeError):
    def __init__(self, status_code: int, message: str):
        super().__init__(f"[{status_code}] {message}")
        self.status_code = status_code


def _load_credentials() -> dict[str, str] | None:
    if not CREDENTIALS_PATH.exists():
        return None
    return json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))


def _save_credentials(access_token: str, refresh_token: str) -> None:
    CREDENTIALS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS_PATH.write_text(
        json.dumps({"access_token": access_token, "refresh_token": refresh_token}),
        encoding="utf-8",
    )
    try:
        os.chmod(CREDENTIALS_PATH, 0o600)
    except OSError:
        pass  # best-effort on platforms (e.g. Windows) where this is a no-op


class ApiClient:
    def __init__(self, base_url: str | None = None, session: requests.Session | None = None):
        self.base_url = (base_url or os.environ.get("KC_API_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.session = session or requests.Session()

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def login(self, email: str, password: str) -> None:
        try:
            resp = self.session.post(
                self._url("/api/v1/auth/login"), json={"email": email, "password": password}
            )
        except requests.exceptions.ConnectionError as exc:
            raise ApiError(0, f"could not reach backend at {self.base_url} ({exc})") from exc

        if resp.status_code != 200:
            raise ApiError(resp.status_code, resp.json().get("message", resp.text))

        tokens = resp.json()["data"]["tokens"]
        _save_credentials(tokens["access_token"], tokens["refresh_token"])

    def _refresh(self, refresh_token: str) -> str:
        resp = self.session.post(
            self._url("/api/v1/auth/refresh"), json={"refresh_token": refresh_token}
        )
        if resp.status_code != 200:
            raise NotLoggedInError("session expired -- run `knowledge_curator login` again")

        new_access_token = resp.json()["data"]["access_token"]
        _save_credentials(new_access_token, refresh_token)
        return new_access_token

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        creds = _load_credentials()
        if creds is None:
            raise NotLoggedInError("not logged in -- run `knowledge_curator login` first")

        try:
            resp = self.session.request(
                method,
                self._url(path),
                headers={"Authorization": f"Bearer {creds['access_token']}"},
                **kwargs,
            )
        except requests.exceptions.ConnectionError as exc:
            raise ApiError(0, f"could not reach backend at {self.base_url} ({exc})") from exc

        if resp.status_code == 401:
            new_access_token = self._refresh(creds["refresh_token"])
            resp = self.session.request(
                method,
                self._url(path),
                headers={"Authorization": f"Bearer {new_access_token}"},
                **kwargs,
            )

        body = resp.json()
        if resp.status_code >= 400:
            raise ApiError(resp.status_code, body.get("message", resp.text))

        return body["data"]

    def add_resource(
        self, url: str | None = None, text: str | None = None, title: str | None = None
    ) -> dict:
        payload: dict[str, Any] = {}
        if url:
            payload["url"] = url
        if text:
            payload["text"] = text
        if title:
            payload["title"] = title
        return self._request("POST", "/api/v1/resources", json=payload)

    def list_resources(self) -> list[dict]:
        return self._request("GET", "/api/v1/resources")

    def update_category(self, resource_id: str, category: str) -> dict:
        return self._request(
            "PATCH", f"/api/v1/resources/{resource_id}", json={"category": category}
        )

    def get_study_path(self) -> list[dict]:
        return self._request("GET", "/api/v1/resources/study-path")

    def ask(self, question: str, resource_id: str | None = None, top_k: int = 5) -> dict:
        payload: dict[str, Any] = {"question": question, "top_k": top_k}
        if resource_id:
            payload["resource_id"] = resource_id
        return self._request("POST", "/api/v1/resources/ask", json=payload)
