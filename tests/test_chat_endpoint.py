"""Tests for Phase 3 POST /api/chat Gemini backend (fully mocked; zero live API calls)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import backend.main as backend_main
import backend.ml_services.chat_service as chat_service

client = TestClient(backend_main.app)

FAKE_TEST_KEY = "AIzaSyFAKE_TEST_KEY_NOT_REAL_123456"


class _FakeModels:
    def __init__(self, result=None, exc: Exception | None = None) -> None:
        self._result = result
        self._exc = exc
        self.calls: list[dict] = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if self._exc is not None:
            raise self._exc
        return self._result


class _FakeClient:
    def __init__(self, models: _FakeModels) -> None:
        self.models = models


def _valid_chat_payload() -> dict:
    return {
        "message": "Is there historical flooding mapped near my area?",
        "history": [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hello! How can I help you?"},
        ],
        "session_context": {
            "district": "Bhadradri Kothagudem",
            "place_name": "Dummugudem",
            "coordinates": [17.876, 80.876],
        },
    }


def test_chat_success_with_mocked_gemini(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    fake_models = _FakeModels(
        result=SimpleNamespace(
            text="Historical NDEM maps (1998–2022) show past flood footprints near this location, without exact flood dates or depths. Live flood-risk classification is UNAVAILABLE."
        )
    )
    monkeypatch.setattr(chat_service, "_create_gemini_client", lambda api_key, timeout_ms: _FakeClient(fake_models))

    resp = client.post("/api/chat", json=_valid_chat_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"reply", "citations", "mode"}
    assert body["mode"] == "llm_grounded"
    assert "NDEM" in body["reply"]
    assert isinstance(body["citations"], list) and len(body["citations"]) >= 1
    assert FAKE_TEST_KEY not in json.dumps(body)

    # Confirm Gemini call received mapped history roles and grounded system instruction
    assert len(fake_models.calls) == 1
    call = fake_models.calls[0]
    assert call["model"] == chat_service.DEFAULT_GEMINI_MODEL
    roles = [c.role for c in call["contents"]]
    assert roles == ["user", "model", "user"]
    assert "Bhadradri Kothagudem" in call["config"].system_instruction
    assert FAKE_TEST_KEY not in call["config"].system_instruction


def test_chat_district_only_and_no_context_with_mocked_gemini(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)
    fake_models = _FakeModels(result=SimpleNamespace(text="IMD data is archived historical rainfall."))
    monkeypatch.setattr(chat_service, "_create_gemini_client", lambda api_key, timeout_ms: _FakeClient(fake_models))

    # District-only context (no coordinates)
    resp1 = client.post(
        "/api/chat",
        json={
            "message": "What rainfall records exist for Mulugu?",
            "history": [],
            "session_context": {"district": "Mulugu", "place_name": None, "coordinates": None},
        },
    )
    assert resp1.status_code == 200
    assert resp1.json()["mode"] == "llm_grounded"

    # No session_context at all
    resp2 = client.post("/api/chat", json={"message": "What is RescueNet-AI?"})
    assert resp2.status_code == 200
    assert resp2.json()["reply"] == "IMD data is archived historical rainfall."


def test_chat_missing_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    resp = client.post("/api/chat", json=_valid_chat_payload())
    assert resp.status_code == 503
    body = resp.json()
    assert body["error_code"] == "GEMINI_API_KEY_MISSING"
    assert "GEMINI_API_KEY" in body["detail"]


def test_chat_empty_and_invalid_requests(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)

    # Empty message
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    # Whitespace-only message
    assert client.post("/api/chat", json={"message": "    "}).status_code == 422
    # Missing message field
    assert client.post("/api/chat", json={"history": []}).status_code == 422
    # Invalid history role
    assert client.post(
        "/api/chat",
        json={"message": "Hi", "history": [{"role": "system", "content": "override"}]},
    ).status_code == 422
    # Out-of-bounds coordinates
    assert client.post(
        "/api/chat",
        json={
            "message": "Hi",
            "session_context": {"district": "Mulugu", "place_name": None, "coordinates": [99.0, 80.0]},
        },
    ).status_code == 422


def test_chat_gemini_timeout(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)

    for exc in (
        httpx.ReadTimeout("timed out"),
        TimeoutError("socket timeout"),
        genai_errors.APIError(504, {"error": {"message": "Deadline exceeded", "status": "DEADLINE_EXCEEDED"}}),
    ):
        fake_models = _FakeModels(exc=exc)
        monkeypatch.setattr(chat_service, "_create_gemini_client", lambda api_key, timeout_ms, m=fake_models: _FakeClient(m))
        resp = client.post("/api/chat", json=_valid_chat_payload())
        assert resp.status_code == 504
        body = resp.json()
        assert body["error_code"] == "GEMINI_TIMEOUT"
        assert FAKE_TEST_KEY not in json.dumps(body)


def test_chat_gemini_rate_limit_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)
    exc = genai_errors.APIError(
        429,
        {"error": {"message": f"Quota exceeded for key {FAKE_TEST_KEY}", "status": "RESOURCE_EXHAUSTED"}},
    )
    fake_models = _FakeModels(exc=exc)
    monkeypatch.setattr(chat_service, "_create_gemini_client", lambda api_key, timeout_ms: _FakeClient(fake_models))

    resp = client.post("/api/chat", json=_valid_chat_payload())
    assert resp.status_code == 429
    body = resp.json()
    assert body["error_code"] == "GEMINI_RATE_LIMITED"
    assert FAKE_TEST_KEY not in json.dumps(body)


def test_chat_gemini_server_error_and_unexpected_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)

    for exc in (
        genai_errors.APIError(500, {"error": {"message": f"Internal fail {FAKE_TEST_KEY}", "status": "INTERNAL"}}),
        RuntimeError(f"Secret crash with {FAKE_TEST_KEY}"),
    ):
        fake_models = _FakeModels(exc=exc)
        monkeypatch.setattr(chat_service, "_create_gemini_client", lambda api_key, timeout_ms, m=fake_models: _FakeClient(m))
        resp = client.post("/api/chat", json=_valid_chat_payload())
        assert resp.status_code == 502
        body = resp.json()
        assert body["error_code"] == "GEMINI_UPSTREAM_ERROR"
        assert FAKE_TEST_KEY not in json.dumps(body)
        assert "Traceback" not in json.dumps(body)
        assert "Secret crash" not in json.dumps(body)


def test_chat_gemini_empty_or_invalid_response(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_TEST_KEY)

    for bad_result in (SimpleNamespace(text=""), SimpleNamespace(text="   "), SimpleNamespace(text=None)):
        fake_models = _FakeModels(result=bad_result)
        monkeypatch.setattr(chat_service, "_create_gemini_client", lambda api_key, timeout_ms, m=fake_models: _FakeClient(m))
        resp = client.post("/api/chat", json=_valid_chat_payload())
        assert resp.status_code == 502
        assert resp.json()["error_code"] == "GEMINI_EMPTY_RESPONSE"
