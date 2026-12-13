"""Sarvam Bulbul speech synthesis with server-side authentication."""
import base64
import json
import os
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ENDPOINT = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v4-flash"
SPEAKERS = {
    "te-IN": "pooja_te_conversation",
    "hi-IN": "simran_hi_conversation",
    "en-IN": "simran_en_conversation",
}
MAX_RESPONSE_BYTES = 4_000_000


class SarvamError(RuntimeError):
    pass


def configured_key():
    if os.getenv("TTS_PROVIDER", "").strip().lower() == "sarvam":
        return os.getenv("SARVAM_API_KEY", "").strip()
    return ""


def synthesize(text, locale):
    key, speaker = configured_key(), SPEAKERS.get(locale)
    if not key or not speaker:
        raise SarvamError

    payload = {
        "text": text,
        "language_code": locale,
        "model": MODEL,
        "speaker": speaker,
        "output_audio_codec": "mp3",
        "speech_sample_rate": 24000,
        "pace": 0.95,
        "enable_preprocessing": True,
    }
    request = Request(ENDPOINT, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      method="POST", headers={"Content-Type": "application/json"})
    request.add_unredirected_header("api-subscription-key", key)
    try:
        with urlopen(request, timeout=15) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SarvamError
        result = json.loads(raw)
        tracks = result.get("audios") if isinstance(result, dict) else None
        if not isinstance(tracks, list) or len(tracks) != 1 or not isinstance(tracks[0], str):
            raise SarvamError
        audio = base64.b64decode(tracks[0], validate=True)
    except HTTPError as error:
        error.close()
        raise SarvamError from None
    except (OSError, HTTPException, ValueError):
        raise SarvamError from None

    has_frame = len(audio) >= 4 and audio[0] == 0xff and audio[1] & 0xe0 == 0xe0
    if not (has_frame or audio.startswith(b"ID3")):
        raise SarvamError
    return audio
