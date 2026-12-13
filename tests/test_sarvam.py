"""Exercise the TTS provider contract without a live key."""
import base64
import io
import json
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from app import media, sarvam
from app.server import create_app
from app.store import Store

SPEECH = "/api/speech"
SARVAM = f"{SPEECH}?provider=sarvam"
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_MODE", "demo")
    monkeypatch.setenv("TTS_PROVIDER", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "tts-contract-test-key")
    monkeypatch.delenv("FARM_LANGUAGE_DATA", raising=False)
    with TestClient(create_app(Store(tmp_path))) as session:
        yield session


@pytest.mark.parametrize(("code", "locale", "voice", "text"), (
    ("te", "te-IN", "pooja_te_conversation", "ఈ మచ్చలు ఎన్ని రోజుల నుంచి ఉన్నాయి?"),
    ("hi", "hi-IN", "simran_hi_conversation", "ये धब्बे कब से हैं?"),
    ("en", "en-IN", "simran_en_conversation", "How long have you seen these spots?"),
))
def test_sarvam_synthesizes_a_localized_reply(client, monkeypatch, code, locale, voice, text):
    def upstream(request, *, timeout):
        assert request.full_url == "https://api.sarvam.ai/text-to-speech"
        assert request.get_method() == "POST" and timeout == 15
        assert request.get_header("Api-subscription-key") == "tts-contract-test-key"
        assert json.loads(request.data) == {
            "text": text, "language_code": locale, "model": "bulbul:v4-flash", "speaker": voice,
            "output_audio_codec": "mp3", "speech_sample_rate": 24000, "pace": 0.95,
            "enable_preprocessing": True,
        }
        return io.BytesIO(json.dumps({"audios": [base64.b64encode(MP3).decode("ascii")]}).encode())

    monkeypatch.setattr(sarvam, "urlopen", upstream)
    config = client.get("/api/config")
    assert config.json()["speech"]["sarvam"] is True
    assert "tts-contract-test-key" not in config.text
    response = client.post(SARVAM, json={"language": code, "text": text})
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["x-speech-provider"] == "sarvam"
    assert response.content == MP3


def test_sarvam_requires_enablement_and_key(client, monkeypatch):
    upstream = Mock()
    monkeypatch.setattr(sarvam, "urlopen", upstream)
    monkeypatch.setattr(media.ServerSpeech, "synthesize", lambda self, text, voice: MP3)
    payload = {"language": "te", "text": "నమస్కారం"}
    for provider, key in (("sarvam", ""), ("", "tts-contract-test-key")):
        monkeypatch.setenv("TTS_PROVIDER", provider)
        monkeypatch.setenv("SARVAM_API_KEY", key)
        assert client.get("/api/config").json()["speech"]["sarvam"] is False
        unavailable = client.post(SARVAM, json=payload)
        assert unavailable.status_code == 503
        assert unavailable.json() == {"error": "unavailable"}
        assert client.post(SPEECH, json=payload).headers["x-speech-provider"] == "local"
    upstream.assert_not_called()


@pytest.mark.parametrize("reply", (
    b'{"audios": ["%%%"]}',
    b'{"audios": ["bm90IGF1ZGlv"]}',
    b'{"audios": []}',
    TimeoutError(),
    HTTPError(sarvam.ENDPOINT, 401, "unauthorized", {}, io.BytesIO(b"upstream error")),
))
def test_failed_sarvam_request_leaves_local_synthesis_available(client, monkeypatch, reply):
    def upstream(*args, **kwargs):
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(reply)

    monkeypatch.setattr(sarvam, "urlopen", upstream)
    monkeypatch.setattr(media.ServerSpeech, "synthesize", lambda self, text, voice: MP3)
    payload = {"language": "en", "text": "Please show me the affected leaves."}
    failed = client.post(SARVAM, json=payload)
    assert failed.status_code == 503
    assert failed.json() == {"error": "unavailable"}
    assert client.post(SPEECH, json=payload).content == MP3
