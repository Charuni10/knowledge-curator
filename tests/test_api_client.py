import json

import pytest
import requests

from knowledge_curator.api_client import ApiClient, ApiError, NotLoggedInError


class FakeResponse:
    def __init__(self, status_code: int, data: dict):
        self.status_code = status_code
        self._data = data
        self.text = json.dumps(data)

    def json(self):
        return self._data


class FakeSession:
    def __init__(self, responses: dict):
        """responses: {(method, path): FakeResponse or list of FakeResponse (consumed in order)}"""
        self.responses = responses
        self.calls = []

    def _response_for(self, method, url):
        key = (method, url)
        value = self.responses[key]
        if isinstance(value, list):
            return value.pop(0)
        return value

    def post(self, url, json=None, **kwargs):
        self.calls.append(("POST", url, json))
        return self._response_for("POST", url)

    def request(self, method, url, headers=None, json=None, **kwargs):
        self.calls.append((method, url, json, headers))
        return self._response_for(method, url)


@pytest.fixture
def isolated_credentials(tmp_path, monkeypatch):
    creds_path = tmp_path / "credentials.json"
    monkeypatch.setattr("knowledge_curator.api_client.CREDENTIALS_PATH", creds_path)
    return creds_path


def test_login_saves_credentials(isolated_credentials):
    session = FakeSession(
        {
            ("POST", "http://api.test/api/v1/auth/login"): FakeResponse(
                200,
                {
                    "data": {
                        "tokens": {"access_token": "access-1", "refresh_token": "refresh-1"}
                    }
                },
            )
        }
    )
    client = ApiClient(base_url="http://api.test", session=session)

    client.login("a@example.com", "password123")

    saved = json.loads(isolated_credentials.read_text())
    assert saved == {"access_token": "access-1", "refresh_token": "refresh-1"}


def test_login_raises_on_bad_credentials(isolated_credentials):
    session = FakeSession(
        {
            ("POST", "http://api.test/api/v1/auth/login"): FakeResponse(
                400, {"message": "Invalid email or password"}
            )
        }
    )
    client = ApiClient(base_url="http://api.test", session=session)

    with pytest.raises(ApiError):
        client.login("a@example.com", "wrong")


def test_request_without_login_raises(isolated_credentials):
    client = ApiClient(base_url="http://api.test", session=FakeSession({}))

    with pytest.raises(NotLoggedInError):
        client.list_resources()


def test_request_refreshes_expired_access_token(isolated_credentials):
    isolated_credentials.write_text(
        json.dumps({"access_token": "expired", "refresh_token": "refresh-1"})
    )

    session = FakeSession(
        {
            ("GET", "http://api.test/api/v1/resources"): [
                FakeResponse(401, {"detail": "AUTH_006"}),
                FakeResponse(200, {"data": [{"title": "ok"}]}),
            ],
            ("POST", "http://api.test/api/v1/auth/refresh"): FakeResponse(
                200, {"data": {"access_token": "new-access"}}
            ),
        }
    )
    client = ApiClient(base_url="http://api.test", session=session)

    result = client.list_resources()

    assert result == [{"title": "ok"}]
    saved = json.loads(isolated_credentials.read_text())
    assert saved["access_token"] == "new-access"
    assert saved["refresh_token"] == "refresh-1"


def test_request_raises_not_logged_in_when_refresh_fails(isolated_credentials):
    isolated_credentials.write_text(
        json.dumps({"access_token": "expired", "refresh_token": "also-expired"})
    )

    session = FakeSession(
        {
            ("GET", "http://api.test/api/v1/resources"): FakeResponse(
                401, {"detail": "AUTH_006"}
            ),
            ("POST", "http://api.test/api/v1/auth/refresh"): FakeResponse(
                401, {"message": "invalid refresh token"}
            ),
        }
    )
    client = ApiClient(base_url="http://api.test", session=session)

    with pytest.raises(NotLoggedInError):
        client.list_resources()


def test_connection_error_raises_api_error(isolated_credentials):
    class BrokenSession:
        def post(self, *args, **kwargs):
            raise requests.exceptions.ConnectionError("refused")

    client = ApiClient(base_url="http://api.test", session=BrokenSession())

    with pytest.raises(ApiError):
        client.login("a@example.com", "password123")
