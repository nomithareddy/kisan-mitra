"""Keyless HTTP entry point. Static UI and JSON API share one origin."""
import json
import mimetypes
import os
import re
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4
from urllib.parse import parse_qs, urlsplit

from .advisor import advise
from .media import LocalSpeech, MediaError, capabilities, inspect
from .store import Store

WEB_ROOT = Path(__file__).resolve().parents[1] / "web"
LANGUAGE_CONFIG = json.loads((WEB_ROOT / "languages.json").read_text())
LANGUAGES = {entry[0]: entry for entry in LANGUAGE_CONFIG if len(entry) > 4 and entry[4]}
ID = r"[0-9a-f]{32}"
COOKIE = "kisan_browser"
TOPICS = {"crop", "weather", "market", "scheme", "water", "soil", "seed"}
REPLY_SCRIPTS = {"te": re.compile(r"[\u0c00-\u0c7f]"), "hi": re.compile(r"[\u0900-\u097f]")}
ACKNOWLEDGEMENT = re.compile(r"(?:ok(?:ay)?|yes|no|hmm+|thanks|thank you)[.!?\s]*", re.I)


def reply_language(text, fallback, speech_language=None):
    # The transcript can be clearer than the recognizer's label on a mixed-language turn.
    counts = {lang: sum(char.isalpha() for char in script.findall(text))
              for lang, script in REPLY_SCRIPTS.items()}
    strongest = max(counts.values())
    if strongest:
        candidates = [lang for lang, count in counts.items() if count == strongest]
        return next((lang for lang in (speech_language, fallback) if lang in candidates), candidates[0])
    if not re.search(r"\b[a-z]{2,}\b", text, re.I) or ACKNOWLEDGEMENT.fullmatch(text.strip()):
        return fallback
    return speech_language or "en"


class RequestError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store):
        self.store = store
        self.speech = LocalSpeech(LANGUAGES)
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(20)
        self.new_cookie = None

    def send_data(self, data, media_type, status=HTTPStatus.OK, cache="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if self.new_cookie:
            self.send_header("Set-Cookie", f"{COOKIE}={self.new_cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age=31536000")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, payload, status=HTTPStatus.OK):
        self.send_data(json.dumps(payload, ensure_ascii=False).encode(),
                       "application/json; charset=utf-8", status)

    def owner(self):
        cookies = SimpleCookie()
        cookies.load(self.headers.get("Cookie", ""))
        morsel = cookies.get(COOKIE)
        if morsel and re.fullmatch(ID, morsel.value):
            return morsel.value
        if not self.new_cookie:
            self.new_cookie = uuid4().hex
        return self.new_cookie

    def body(self, max_bytes):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise RequestError(400, "invalid") from exc
        if length <= 0:
            raise RequestError(400, "empty")
        if length > max_bytes:
            raise RequestError(413, "large")
        data = self.rfile.read(length)
        if len(data) != length:
            raise RequestError(400, "invalid")
        return data

    def body_json(self):
        if self.headers.get_content_type() != "application/json":
            raise RequestError(415, "invalid")
        data = json.loads(self.body(24_000))
        if not isinstance(data, dict):
            raise RequestError(400, "invalid")
        return data

    @staticmethod
    def language(value):
        if not isinstance(value, str) or value not in LANGUAGES:
            raise RequestError(400, "language")
        return value

    def conversation(self, owner, identifier):
        item = self.server.store.get(owner, identifier)
        if item is None:
            raise RequestError(404, "missing")
        return item

    def static(self, path):
        allowed = re.fullmatch(r"/(?:assets/[\w.-]+|[\w.-]+)", path)
        relative = "index.html" if path == "/" else path[1:] if allowed else ""
        file = WEB_ROOT / relative
        if not relative or not file.is_file():
            raise RequestError(404, "missing")
        media_type = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self.send_data(file.read_bytes(), media_type, cache="public, max-age=3600" if relative == "assets/farm.webp" else "no-cache")

    def get(self, path):
        if path == "/api/health":
            self.send_json({"status": "ok"})
            return
        if path == "/api/config":
            self.owner()
            self.send_json({"speech": capabilities()})
            return
        if not path.startswith("/api/"):
            self.static(path)
            return
        owner = self.owner()
        if path == "/api/conversations":
            self.send_json(self.server.store.list(owner))
        elif match := re.fullmatch(rf"/api/conversations/({ID})", path):
            self.send_json(self.conversation(owner, match[1]))
        elif match := re.fullmatch(rf"/api/media/({ID})", path):
            data = self.server.store.preview(owner, match[1])
            if not data:
                raise RequestError(404, "missing")
            self.send_data(data, "image/jpeg")
        else:
            raise RequestError(404, "missing")

    def turn(self, owner, item, language, text="", topic=None, attachment=None, turn_id=None):
        if turn_id and any(message.get("turn") == turn_id for message in item["messages"]):
            return item
        evidence = attachment["evidence"] if attachment else None
        assistant, context = advise(item["context"], text, language, evidence, topic)
        message = {"role": "user", "text": text, "language": language, "turn": turn_id}
        if attachment:
            message["media"] = {"id": attachment["id"], "kind": attachment["kind"]}
        answer = {"role": "assistant", "language": language, **assistant}
        messages = [*item["messages"], message, answer]
        title = item["title"] or text[:76]
        if not self.server.store.save(owner, item, messages, context, title, language, attachment):
            current = self.conversation(owner, item["id"])
            if turn_id and any(m.get("turn") == turn_id for m in current["messages"]):
                return current
            raise RequestError(409, "retry")
        return self.conversation(owner, item["id"])

    def post(self, path, query):
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise RequestError(403, "invalid")
        if path == "/api/speech":
            data = self.body_json()
            language = self.language(data.get("language"))
            text = data.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > 2400:
                raise RequestError(400, "invalid")
            audio = self.server.speech.synthesize(text, LANGUAGES[language][3])
            self.send_data(audio, "audio/mpeg")
            return
        if path == "/api/transcribe":
            language = query.get("language", ["en"])[0]
            if language != "auto":
                self.language(language)
            fallback = self.language(query.get("fallback", ["en"])[0])
            self.send_json(self.server.speech.transcribe(self.body(8_000_000), language, fallback))
            return
        owner = self.owner()
        if path == "/api/conversations":
            data = self.body_json()
            language = self.language(data.get("language"))
            self.send_json(self.server.store.create(owner, language), HTTPStatus.CREATED)
            return
        match = re.fullmatch(rf"/api/conversations/({ID})/(turns|media)", path)
        if not match:
            raise RequestError(404, "missing")
        item = self.conversation(owner, match[1])
        if match[2] == "turns":
            data = self.body_json()
            language = self.language(data.get("language"))
            text, topic, turn_id = data.get("text", ""), data.get("topic"), data.get("turn")
            spoken = data.get("speechLanguage")
            if spoken is not None:
                spoken = self.language(spoken)
            if (not isinstance(text, str) or len(text) > 1600 or
                    (topic is not None and (not isinstance(topic, str) or topic not in TOPICS)) or
                    (turn_id is not None and (not isinstance(turn_id, str) or len(turn_id) > 48)) or
                    (not text.strip() and not topic)):
                raise RequestError(400, "invalid")
            if topic is None:
                language = reply_language(text, language, spoken)
            self.send_json(self.turn(owner, item, language, text.strip(), topic, turn_id=turn_id))
            return
        language = self.language(query.get("language", [item["language"]])[0])
        kind = query.get("kind", [""])[0]
        if kind not in {"image", "video"}:
            raise RequestError(400, "invalid")
        turn_id = query.get("turn", [""])[0][:48] or None
        if turn_id and any(message.get("turn") == turn_id for message in item["messages"]):
            self.send_json(item)
            return
        data = self.body(20_000_000 if kind == "video" else 8_000_000)
        preview, evidence = inspect(data, kind)
        attachment = {"id": uuid4().hex, "preview": preview, "kind": kind, "evidence": evidence}
        self.send_json(self.turn(owner, item, language, attachment=attachment, turn_id=turn_id))

    def dispatch(self):
        url = urlsplit(self.path)
        try:
            if self.command == "POST":
                self.post(url.path, parse_qs(url.query))
            else:
                self.get(url.path)
        except RequestError as exc:
            self.send_json({"error": exc.code}, exc.status)
        except MediaError as exc:
            status = 503 if str(exc) in {"busy", "unavailable"} else 422
            self.send_json({"error": str(exc)}, status)
        except (json.JSONDecodeError, UnicodeError):
            self.send_json({"error": "invalid"}, 400)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return

    do_GET = do_HEAD = do_POST = dispatch


def main():
    port = int(os.environ.get("PORT", "3000"))
    host = os.environ.get("HOST", "0.0.0.0")
    server = Server((host, port), Store(os.environ.get("FARM_DATA", "data")))
    print(f"Kisan Mitra listening on http://localhost:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
