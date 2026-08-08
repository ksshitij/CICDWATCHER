"""Tests for HMAC webhook verification."""
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core.config import settings
from app.core.security import compute_github_signature, verify_github_signature

SECRET = "test-secret"


def _make_request(body: bytes, headers: dict[str, str]) -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
    }

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(scope, receive)


@pytest.fixture(autouse=True)
def _set_secret(monkeypatch):
    monkeypatch.setattr(settings, "github_webhook_secret", SECRET)


def test_compute_signature_deterministic():
    body = b'{"a":1}'
    assert compute_github_signature(body, SECRET) == compute_github_signature(body, SECRET)
    assert compute_github_signature(body, SECRET).startswith("sha256=")


def test_tampered_body_changes_signature():
    assert compute_github_signature(b"a", SECRET) != compute_github_signature(b"b", SECRET)


async def test_valid_signature_accepted():
    body = b'{"event":"ok"}'
    sig = compute_github_signature(body, SECRET)
    req = _make_request(body, {"X-Hub-Signature-256": sig})
    returned = await verify_github_signature(req, sig)
    assert returned == body


async def test_invalid_signature_rejected():
    body = b'{"event":"ok"}'
    req = _make_request(body, {"X-Hub-Signature-256": "sha256=deadbeef"})
    with pytest.raises(HTTPException) as exc:
        await verify_github_signature(req, "sha256=deadbeef")
    assert exc.value.status_code == 401


async def test_missing_signature_rejected():
    body = b"{}"
    req = _make_request(body, {})
    with pytest.raises(HTTPException) as exc:
        await verify_github_signature(req, None)
    assert exc.value.status_code == 401


async def test_missing_secret_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "github_webhook_secret", "")
    body = b"{}"
    req = _make_request(body, {"X-Hub-Signature-256": "sha256=x"})
    with pytest.raises(HTTPException) as exc:
        await verify_github_signature(req, "sha256=x")
    assert exc.value.status_code == 500
