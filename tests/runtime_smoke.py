"""Exercise the built app with real media processing and generated audio fixtures."""
import json
import os
import re
import subprocess
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = os.environ.get("KISAN_URL", "http://localhost:3000")
FIXTURES = os.environ.get("KISAN_TEST_WAV_DIR")
CLIENT = build_opener(HTTPCookieProcessor(CookieJar()))
CASES = {
    "en": ("My rice leaves have brown spots.", "It started three days ago.", "blast"),
    "te": ("నా పొలంలో వరి పంట ఉంది. ఆకుల మీద నల్ల మచ్చలు కనిపిస్తున్నాయి.", "మూడు రోజులుగా ఈ సమస్య ఉంది.", "అగ్గి తెగులు"),
    "hi": ("मेरे खेत में धान की फसल है। पत्तियों पर काले धब्बे हैं।", "यह समस्या तीन दिन पहले शुरू हुई।", "ब्लास्ट"),
}


def request(path, payload=None):
    headers = {}
    if isinstance(payload, dict):
        payload = json.dumps(payload, ensure_ascii=False).encode()
        headers["Content-Type"] = "application/json"
    with CLIENT.open(Request(BASE + path, data=payload, headers=headers), timeout=95) as response:
        result = response.read()
        return json.loads(result) if response.headers.get_content_type() == "application/json" else result


def audio(text, language):
    data = request("/api/speech", {"language": language, "text": text})
    assert len(data) > 1000, "Missing MP3 audio"
    return data


def run():
    speech = request("/api/config")["speech"]
    assert all(speech[feature] for feature in ("transcribe", "synthesize", "video"))
    for language, (question, response, expected) in CASES.items():
        chat = request("/api/conversations", {"language": language})
        path = "/api/conversations/" + chat["id"]
        for n, phrase in enumerate((question, response)):
            sample = audio(phrase, language)
            if FIXTURES:
                sample = (Path(FIXTURES) / f"{language}-{n}.wav").read_bytes()
            transcript = request(f"/api/speech/transcribe?language={language}", sample)
            assert transcript["text"], (language, phrase, transcript)
            chat = request(path + "/turns", {
                "text": transcript["text"], "language": language, "turn": str(n),
            })
            answer = chat["messages"][-1]
            audio(answer["text"], language)
            if n == 0:
                assert chat["context"].get("pending") == "duration", (language, transcript, answer)
            else:
                assert expected in answer["text"], (language, transcript, answer)
        assert request(path)["context"]["crop"] == "rice"
        print(f"{language}: real audio transcription, follow-up, answer audio and memory passed", flush=True)

    clip = subprocess.check_output([
        "docker", "compose", "exec", "-T", "backend", "ffmpeg", "-v", "error",
        "-f", "lavfi", "-i", "color=c=yellow:s=320x240:r=10:d=3",
        "-c:v", "mpeg4", "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "pipe:1",
    ])
    chat = request("/api/conversations", {"language": "en"})
    path = "/api/conversations/" + chat["id"]
    result = request(path + "/media?language=en&kind=video", clip)
    assert result["context"]["visual"] == {"count": 3, "pct": 100, "unclear": False}
    assert re.search("inspected 3", result["messages"][-1]["text"])
    assert request("/api/media/" + result["messages"][-2]["media"]["id"]).startswith(b"\xff\xd8")
    assert len(request("/api/conversations")) == 4
    print("Video: three decoded frames, measured colour, stored preview and history passed", flush=True)


if __name__ == "__main__":
    run()
