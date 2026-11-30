import base64
import io
import json
import math
import struct
import wave
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from app import media, wispr
from app.server import create_app
from app.store import Store


def recording(amplitude=2_000):
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setparams((1, 2, 8_000, 0, "NONE", "not compressed"))
        samples = (int(amplitude * math.sin(2 * math.pi * 440 * i / 8_000)) for i in range(8_000))
        audio.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))
    return output.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_MODE", "demo")
    monkeypatch.setenv("SPEECH_PROVIDER", "wispr")
    monkeypatch.setenv("WISPR_API_KEY", "integration-test-key")
    monkeypatch.delenv("FARM_LANGUAGE_DATA", raising=False)
    monkeypatch.setattr(media, "WHISPER", None)
    with TestClient(create_app(Store(tmp_path))) as session:
        yield session


def test_wispr_requires_backend_opt_in_and_key(client, monkeypatch):
    monkeypatch.setattr(media, "FFMPEG", "ffmpeg")
    upstream = Mock()
    monkeypatch.setattr(wispr, "urlopen", upstream)
    transcribe = "/api/speech/transcribe"
    configured = client.get("/api/config")
    assert configured.json()["speech"]["wispr"] is True
    assert configured.json()["speech_preference"] == "wispr"
    assert "integration-test-key" not in configured.text
    assert client.post(transcribe, content=b"legacy recording").json() == {"error": "unavailable"}

    for preference, key in (("wispr", ""), ("", "integration-test-key")):
        monkeypatch.setenv("SPEECH_PROVIDER", preference)
        monkeypatch.setenv("WISPR_API_KEY", key)
        config = client.get("/api/config").json()
        assert config["speech"]["wispr"] is False
        assert config["speech_preference"] is None
        result = client.post(transcribe, params={"provider": "wispr"}, content=b"recording")
        assert result.status_code == 503
        assert result.json() == {"error": "wisprUnavailable"}
    upstream.assert_not_called()


@pytest.mark.skipif(not media.FFMPEG, reason="This test exercises real FFmpeg conversion")
@pytest.mark.parametrize(("mode", "reported", "question", "reply", "code"), (
    ("auto", "en", "My rice leaves have brown spots", "Three days", "en"),
    ("auto", "hi-IN", "dhan spots", "तीन दिन", "hi"),
    ("te", None, "వరి ఆకులపై గోధుమ రంగు మచ్చలు ఉన్నాయి", "మూడు రోజులు", "te"),
))
def test_wispr_wav_upload_and_same_language_followup(client, monkeypatch, mode, reported, question, reply, code):
    def upstream(request, *, timeout):
        assert request.full_url == "https://platform-api.wisprflow.ai/api/v1/dash/api"
        assert request.get_method() == "POST"
        assert request.get_header("Authorization") == "Bearer integration-test-key"
        assert request.get_header("Content-type") == "application/json"
        assert timeout == 12
        payload = json.loads(request.data)
        assert payload["language"] == (["en", "hi", "te"] if mode == "auto" else [mode])
        assert payload["context"] == {"app": {"name": "Kisan Mitra", "type": "ai"}}
        with wave.open(io.BytesIO(base64.b64decode(payload["audio"], validate=True))) as audio:
            assert (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) == (16_000, 1, 2)
            assert audio.getnframes() == 16_000
        return io.BytesIO(json.dumps({"text": question, "detected_language": reported}).encode())

    monkeypatch.setattr(wispr, "urlopen", upstream)
    response = client.post("/api/speech/transcribe", params={"provider": "wispr", "language": mode},
                           content=recording())
    assert response.status_code == 200
    transcript = response.json()
    assert transcript == {"text": question, "language": code, "provider": "wispr"}
    first = client.post("/api/chat", json={"language": "en", "speechLanguage": transcript["language"],
                                         "text": transcript["text"]}).json()
    followup = first["messages"][-1]
    assert (followup["kind"], followup["language"]) == ("followup", code)
    second = client.post(f"/api/conversations/{first['id']}/turns", json={"language": code, "text": reply}).json()
    assert second["messages"][-1]["kind"] == "guidance"
    assert second["context"]["crop"] == "rice"


@pytest.mark.skipif(not media.FFMPEG, reason="This test exercises real FFmpeg conversion")
def test_wispr_upstream_errors_and_same_recording_whisper_fallback(client, monkeypatch, tmp_path):
    def upstream(request, **options):
        raise HTTPError(request.full_url, 401, "unauthorized", {}, io.BytesIO(b"private upstream response"))

    vendor = Mock(side_effect=upstream)
    monkeypatch.setattr(wispr, "urlopen", vendor)
    path = "/api/speech/transcribe?provider=wispr&language=auto&fallback=te"
    silence = client.post(path, content=recording(amplitude=0))
    assert silence.json() == {"text": "", "language": None, "provider": "wispr"}
    vendor.assert_not_called()
    result = client.post(path, content=recording())
    assert result.status_code == 503
    assert result.json() == {"error": "wisprUnavailable"}

    model = tmp_path / "whisper-model.bin"
    model.touch()
    monkeypatch.setattr(media, "MODEL", model)
    monkeypatch.setattr(media, "WHISPER", "whisper-cli")

    def local(self, normalized, samples, language, fallback):
        audio = base64.b64decode(json.loads(vendor.call_args.args[0].data)["audio"])
        assert normalized.read_bytes() == audio
        assert len(samples) == 16_000 and (language, fallback) == ("auto", "te")
        return {"text": "వరి ఆకులపై మచ్చలు", "language": "te", "provider": "local"}

    monkeypatch.setattr(media.ServerSpeech, "transcribe_local", local)
    result = client.post(path, content=recording())
    assert result.status_code == 200
    assert result.json() == {"text": "వరి ఆకులపై మచ్చలు", "language": "te", "provider": "local"}
    assert vendor.call_count == 2
