"""Wispr Flow's server-authenticated Voice Interface REST API."""
import base64
import json
import os
import re
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ENDPOINT = "https://platform-api.wisprflow.ai/api/v1/dash/api"


class WisprError(RuntimeError):
    pass


def configured_key():
    if os.getenv("SPEECH_PROVIDER", "").strip().lower() == "wispr":
        return os.getenv("WISPR_API_KEY", "").strip()
    return ""


def transcribe(audio, language, languages, key):
    payload = {
        "audio": base64.b64encode(audio).decode("ascii"),
        "language": sorted(languages) if language == "auto" else [language],
        "context": {"app": {"name": "Kisan Mitra", "type": "ai"}},
    }
    request = Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"), method="POST",
                      headers={"Content-Type": "application/json"})
    request.add_unredirected_header("Authorization", f"Bearer {key}")
    try:
        with urlopen(request, timeout=12) as response:
            result = json.loads(response.read(65_536))
    except HTTPError as error:
        error.close()
        raise WisprError from None
    except (OSError, HTTPException, ValueError):
        raise WisprError from None

    if not isinstance(result, dict) or not isinstance(result.get("text"), str):
        raise WisprError
    reported = result.get("detected_language")
    code = re.split(r"[-_]", reported.strip().lower(), maxsplit=1)[0] if isinstance(reported, str) else ""
    if not re.fullmatch(r"[a-z]{2,3}", code):
        code = None if language == "auto" else language
    return {"text": result["text"].strip()[:1600], "language": code, "provider": "wispr"}
