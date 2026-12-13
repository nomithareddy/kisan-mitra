"""Verify the crop model fallback with the same API routes used by the app."""
import base64
import io
import json
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import intelligence
from app.server import create_app
from app.store import Store

OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
OLLAMA = "http://ollama:11434/api/chat"
QUESTION = {"text": "My rice leaves have spots for three days."}
GUIDANCE = {"observations": "The farmer reports spots on several rice leaves.",
            "possibilities": ["Possibly rice blast"], "action_ids": ["compare_plants"]}


def response(payload):
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_MODE", "auto")
    for name in ("AI_PROVIDER", "FARM_AI_PROVIDER", "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "GEMINI_API_KEY",
                 "OPENAI_API_KEY", "OLLAMA_BASE_URL", "OLLAMA_URL", "OLLAMA_MODEL"):
        monkeypatch.delenv(name, raising=False)
    with TestClient(create_app(Store(tmp_path))) as session:
        yield session


@pytest.mark.parametrize("image_fallback", (False, True))
def test_openrouter_is_preferred_and_preserves_image_evidence(client, monkeypatch, image_fallback):
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-contract-test-key")
    monkeypatch.setenv("GEMINI_API_KEY", "unused-contract-test-key")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")
    config = client.get("/api/config")
    assert config.json()["provider"] == "openrouter"
    assert "openrouter-contract-test-key" not in config.text

    encoded_photo = []

    def upstream(request, *, timeout):
        assert request.get_method() == "POST" and timeout == 12
        payload = json.loads(request.data)
        if request.full_url == OLLAMA:
            assert image_fallback and request.get_header("Authorization") is None
            assert payload["messages"][1]["images"] == encoded_photo
            return response({"message": {"content": json.dumps(GUIDANCE)}})
        assert request.full_url == OPENROUTER
        assert request.unredirected_hdrs["Authorization"] == "Bearer openrouter-contract-test-key"
        assert payload["model"] == "openai/gpt-4.1-mini"
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["provider"] == {"require_parameters": True}
        prompt, photo = payload["messages"][1]["content"]
        details = json.loads(prompt["text"])
        assert details["field_observations"]["crop"] == "rice" and details["reference"]["source"]
        assert details["language"] == "English"
        uri = photo["image_url"]["url"]
        assert uri.startswith("data:image/jpeg;base64,")
        encoded_photo.append(uri.split(",", 1)[1])
        with Image.open(io.BytesIO(base64.b64decode(encoded_photo[0]))) as image:
            assert image.format == "JPEG"
        if image_fallback:
            raise TimeoutError
        return response({"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(GUIDANCE)}}]})

    transport = Mock(side_effect=upstream)
    monkeypatch.setattr(intelligence, "urlopen", transport)
    photo = io.BytesIO()
    Image.new("RGB", (120, 80), "#d5b329").save(photo, "PNG")
    analyzed = client.post("/api/analyze/image", params=QUESTION, content=photo.getvalue())
    assert analyzed.status_code == 200
    assert analyzed.json()["answer"]["assessment"]["provider"] == ("ollama" if image_fallback else "openrouter")
    assert transport.call_count == (2 if image_fallback else 1)


@pytest.mark.parametrize("primary_failure", (
    TimeoutError(),
    HTTPError(OPENROUTER, 429, "rate limit", {}, io.BytesIO(b"upstream error")),
    {"choices": [{"finish_reason": "error", "message": {"content": json.dumps(GUIDANCE)}}]},
    {"choices": [{"message": {"content": json.dumps({**GUIDANCE, "observations": "Use 20 ml per litre."})}}]},
))
def test_ollama_answers_and_preserves_context_on_openrouter_failure(client, monkeypatch, primary_failure):
    monkeypatch.setenv("AI_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-contract-test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "custom/vision-model")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434/")
    monkeypatch.setenv("OLLAMA_MODEL", "gemma3:12b")
    calls = []

    def upstream(request, **options):
        calls.append(request.full_url)
        payload = json.loads(request.data)
        if request.full_url == OPENROUTER:
            assert payload["model"] == "custom/vision-model"
            if isinstance(primary_failure, Exception):
                raise primary_failure
            return response(primary_failure)
        assert request.full_url == OLLAMA
        assert request.get_header("Authorization") is None
        assert payload["model"] == "gemma3:12b" and payload["format"] == "json" and not payload["stream"]
        field = json.loads(payload["messages"][1]["content"])["field_observations"]
        assert field["crop"] == "rice" and field["duration"]
        return response({"message": {"content": json.dumps(GUIDANCE)}})

    monkeypatch.setattr(intelligence, "urlopen", upstream)
    first = client.post("/api/chat", json={"text": "My rice leaves have spots."}).json()
    assert first["messages"][-1]["kind"] == "followup" and not calls
    path = f"/api/conversations/{first['id']}"
    turn = client.post(path + "/turns", json={"text": "Three days"}).json()
    answer = turn["messages"][-1]
    assert calls == [OPENROUTER, OLLAMA]
    assert answer["mode"] == "ai" and answer["assessment"]["provider"] == "ollama"
    assert GUIDANCE["observations"] in answer["text"] and "20 ml" not in answer["text"]
    assert client.get(path).json()["messages"][-1] == answer


def test_ollama_works_before_adding_key_and_failure_uses_existing_guidance(client, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openrouter")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")
    assert client.get("/api/config").json()["provider"] == "ollama"
    seen = []

    def upstream(request, **options):
        seen.append(request.full_url)
        if request.full_url == OPENROUTER:
            raise TimeoutError
        assert request.full_url == OLLAMA and request.get_header("Authorization") is None
        if len(seen) == 1:
            return response({"message": {"content": json.dumps(GUIDANCE)}})
        raise ConnectionRefusedError

    monkeypatch.setattr(intelligence, "urlopen", upstream)
    answer = client.post("/api/chat", json=QUESTION).json()["messages"][-1]
    assert seen == [OLLAMA] and answer["assessment"]["provider"] == "ollama"

    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-contract-test-key")
    answer = client.post("/api/chat", json=QUESTION).json()["messages"][-1]
    assert seen == [OLLAMA, OPENROUTER, OLLAMA]
    assert answer["mode"] == "fallback" and "blast" in answer["text"]

    monkeypatch.setenv("APP_MODE", "demo")
    config = client.get("/api/config").json()
    assert config["mode"] == "demo" and config["provider"] is None
    answer = client.post("/api/chat", json=QUESTION).json()["messages"][-1]
    assert answer["mode"] == "demo" and seen == [OLLAMA, OPENROUTER, OLLAMA]
