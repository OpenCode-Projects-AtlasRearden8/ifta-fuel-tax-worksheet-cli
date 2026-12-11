from __future__ import annotations

import json
import urllib.error

import pytest

from ifta_worksheet.calc import build_result
from ifta_worksheet.llm import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    LLMError,
    build_prompt,
    chat,
    local_explanation,
)
from ifta_worksheet.models import WorksheetRow


def _result():
    return build_result(
        [
            WorksheetRow("IN", 100.0, 5.0),
            WorksheetRow("IL", 200.0, 25.0),
        ],
        {"IN": 0.30, "IL": 0.40},
        {"IN": 4.0, "IL": 25.0},
        quarter="2026-Q4",
    )


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        return False

    def read(self) -> bytes:
        return self._body


def _chat_body(content: str) -> bytes:
    return json.dumps(
        {"choices": [{"message": {"content": content}}]}
    ).encode("utf-8")


def test_local_explanation_is_plain_english_and_offline() -> None:
    text = local_explanation(_result())

    assert "Plain-English summary for 2026-Q4" in text
    assert "10.000 miles per gallon" in text
    assert "credit of $0.50" in text
    assert "largest positive amount is IN at $1.50" in text
    assert "largest credit is IL at $2.00" in text
    assert "IN: receipt gap +1.000 gal" in text
    assert "Not tax advice" in text


def test_local_explanation_handles_errors() -> None:
    result = build_result([WorksheetRow("IN", 100.0, 10.0)], {})

    text = local_explanation(result)

    assert "The worksheet has errors" in text
    assert "missing rate for IN" in text


def test_build_prompt_contains_figures_warnings_and_disclaimer() -> None:
    prompt = build_prompt(_result())

    assert "Quarter: 2026-Q4" in prompt
    assert "Total miles: 300.000" in prompt
    assert "IN: 100.000 miles" in prompt
    assert "Warnings:" in prompt
    assert "Not tax advice" in prompt


def test_chat_posts_openai_compatible_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse(_chat_body("  Plain answer.  "))

    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    answer = chat("hello", base_url="http://localhost:11434/v1", model="test-model", timeout=5)

    assert answer == "Plain answer."
    request = captured["request"]
    assert request.full_url == "http://localhost:11434/v1/chat/completions"
    assert captured["timeout"] == 5
    payload = json.loads(request.data.decode("utf-8"))
    assert payload["model"] == "test-model"
    assert payload["stream"] is False
    assert payload["messages"][1]["content"] == "hello"
    assert request.get_header("Authorization") is None
    assert request.headers["Content-type"] == "application/json"


def test_chat_accepts_full_endpoint_url_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        return FakeResponse(_chat_body("ok"))

    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    chat(
        "hello",
        base_url="http://example.test/v1/chat/completions",
        model="remote-model",
        api_key="secret-key",
    )

    request = captured["request"]
    assert request.full_url == "http://example.test/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer secret-key"


def test_chat_uses_environment_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        return FakeResponse(_chat_body("ok"))

    monkeypatch.setenv("IFTA_LLM_BASE_URL", "http://ollama.test/v1")
    monkeypatch.setenv("IFTA_LLM_MODEL", "env-model")
    monkeypatch.setenv("IFTA_LLM_API_KEY", "env-key")
    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    chat("hello")

    request = captured["request"]
    assert request.full_url == "http://ollama.test/v1/chat/completions"
    payload = json.loads(request.data.decode("utf-8"))
    assert payload["model"] == "env-model"
    assert request.get_header("Authorization") == "Bearer env-key"


def test_defaults_are_local_ollama() -> None:
    assert DEFAULT_BASE_URL == "http://localhost:11434/v1"
    assert DEFAULT_MODEL == "llama3.2"


def test_chat_reports_http_error_without_leaking_key(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):
        raise urllib.error.HTTPError(
            request.full_url, 503, "unavailable", hdrs=None, fp=None
        )

    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    with pytest.raises(LLMError, match="HTTP 503") as excinfo:
        chat("hello", api_key="top-secret")

    assert "top-secret" not in str(excinfo.value)


def test_chat_reports_connection_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    with pytest.raises(LLMError, match="could not reach"):
        chat("hello", base_url="http://localhost:11434/v1")


def test_chat_rejects_bad_json(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):
        return FakeResponse(b"not json")

    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    with pytest.raises(LLMError, match="unexpected response"):
        chat("hello")


def test_chat_rejects_empty_explanation(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout):
        return FakeResponse(_chat_body("   "))

    monkeypatch.setattr("ifta_worksheet.llm.urllib.request.urlopen", fake_urlopen)

    with pytest.raises(LLMError, match="empty explanation"):
        chat("hello")
