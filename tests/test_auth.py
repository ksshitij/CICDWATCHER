"""End-to-end tests for the auth API (signup → login → refresh → logout → me)."""
import uuid
from contextlib import contextmanager

from fastapi.testclient import TestClient

from app.main import app

_SUFFIX = uuid.uuid4().hex[:6]
_EMAIL = f"user-{_SUFFIX}@example.com"
_USERNAME = f"user_{_SUFFIX}"
_PASSWORD = "SuperSecret123!"


@contextmanager
def _client():
    with TestClient(app) as client:
        yield client


def test_signup_returns_tokens():
    with _client() as client:
        res = client.post(
            "/api/v1/auth/signup",
            json={"email": _EMAIL, "username": _USERNAME, "password": _PASSWORD},
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["access_token"]
        assert body["refresh_token"]
        assert body["user"]["email"] == _EMAIL
        assert body["user"]["role"] in {"admin", "developer"}


def test_duplicate_email_rejected():
    with _client() as client:
        res = client.post(
            "/api/v1/auth/signup",
            json={"email": _EMAIL, "username": f"other_{_SUFFIX}", "password": _PASSWORD},
        )
        assert res.status_code == 409


def test_login_with_email_and_username():
    with _client() as client:
        for identity in (_EMAIL, _USERNAME):
            res = client.post(
                "/api/v1/auth/login",
                json={"identity": identity, "password": _PASSWORD},
            )
            assert res.status_code == 200, res.text
            assert res.json()["access_token"]


def test_login_bad_password_rejected():
    with _client() as client:
        res = client.post(
            "/api/v1/auth/login",
            json={"identity": _EMAIL, "password": "wrong-password"},
        )
        assert res.status_code == 401


def test_me_requires_auth():
    with _client() as client:
        assert client.get("/api/v1/auth/me").status_code == 401


def test_refresh_rotation_and_logout():
    with _client() as client:
        login = client.post(
            "/api/v1/auth/login", json={"identity": _EMAIL, "password": _PASSWORD}
        ).json()
        old_refresh = login["refresh_token"]

        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {login['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["email"] == _EMAIL

        refreshed = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
        )
        assert refreshed.status_code == 200, refreshed.text

        # The old refresh token must be revoked after rotation.
        again = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
        assert again.status_code == 401

        # Logout revokes the newest refresh token.
        new_refresh = refreshed.json()["refresh_token"]
        assert client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh}).status_code == 204
        post_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
        assert post_logout.status_code == 401


def test_change_password():
    with _client() as client:
        pw_user = f"pw-{_SUFFIX}@example.com"
        client.post(
            "/api/v1/auth/signup",
            json={"email": pw_user, "username": f"pw_user_{_SUFFIX}", "password": _PASSWORD},
        )
        token = client.post(
            "/api/v1/auth/login", json={"identity": pw_user, "password": _PASSWORD}
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        res = client.post(
            "/api/v1/auth/change-password",
            headers=headers,
            json={"current_password": _PASSWORD, "new_password": "NewSecret456!"},
        )
        assert res.status_code == 204

        old_login = client.post(
            "/api/v1/auth/login", json={"identity": pw_user, "password": _PASSWORD}
        )
        assert old_login.status_code == 401
        new_login = client.post(
            "/api/v1/auth/login", json={"identity": pw_user, "password": "NewSecret456!"}
        )
        assert new_login.status_code == 200
