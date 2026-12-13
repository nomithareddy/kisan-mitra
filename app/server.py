"""FastAPI gateway for the same-origin browser and Android clients."""
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4
import json

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, model_validator

from . import knowledge, sarvam, services
from .advisor import advise
from .farm_plan import PlanTurn, calendar, plan_turn
from .farm_profile import PROFILE_CROPS, ProfileUpdate, SpokenAnswer, crop_question, parse_answer
from .farm_records import RecordEntry, RecordSpeech, farm_date, interpret_record
from .media import MediaError, ServerSpeech, capabilities, inspect
from .store import Store

WEB_ROOT = Path(__file__).resolve().parents[1] / "web"
LANGUAGE_CONFIG = json.loads((WEB_ROOT / "languages.json").read_text())
LANGUAGES = {entry[0]: entry for entry in LANGUAGE_CONFIG if len(entry) > 4 and entry[4]}
COOKIE = "kisan_browser"
ID = re.compile(r"[0-9a-f]{32}")
TOPICS = {"crop", "weather", "market", "scheme", "water", "soil", "seed", "harvest", "organic"}
REPLY_SCRIPTS = {"te": re.compile(r"[\u0c00-\u0c7f]"), "hi": re.compile(r"[\u0900-\u097f]")}
ACKNOWLEDGEMENT = re.compile(r"(?:ok(?:ay)?|yes|no|hmm+|thanks|thank you)[.!?\s]*", re.I)


def language(code):
    if not isinstance(code, str) or code not in LANGUAGES:
        raise HTTPException(400, "language")
    return code


def reply_language(text, fallback, speech_language=None):
    counts = {lang: sum(char.isalpha() for char in script.findall(text))
              for lang, script in REPLY_SCRIPTS.items()}
    strongest = max(counts.values())
    if strongest:
        candidates = [lang for lang, count in counts.items() if count == strongest]
        return next((lang for lang in (speech_language, fallback) if lang in candidates), candidates[0])
    if not re.search(r"\b[a-z]{2,}\b", text, re.I) or ACKNOWLEDGEMENT.fullmatch(text.strip()):
        return fallback
    return speech_language or "en"


class NewConversation(BaseModel):
    language: str = "en"


class TurnInput(NewConversation):
    text: str = Field("", max_length=1600)
    topic: str | None = None
    turn: str | None = Field(None, max_length=48)
    speechLanguage: str | None = None

    @model_validator(mode="after")
    def check_turn(self):
        if self.topic is not None and self.topic not in TOPICS:
            raise ValueError("Unsupported topic")
        if not self.text.strip() and not self.topic:
            raise ValueError("Provide text or a topic")
        return self


class ChatInput(TurnInput):
    conversation_id: str | None = None


class SpeechInput(NewConversation):
    text: str = Field(min_length=1, max_length=2400)


class CropAssessment(BaseModel):
    scope: str
    confidence: str
    crop: str | None = None
    symptoms: list[str] = Field(default_factory=list)
    reported_symptoms: str | None = None
    missing: str | None = None
    severity: str | None = None
    observations: list[str]
    possibilities: list[str]
    next_steps: list[str]
    prevention: list[str] = Field(default_factory=list)
    safety: str
    knowledge_source: str | None = None
    frames: int | None = None
    yellow_brown_pct: int | None = None
    provider: str | None = None


class FarmContext(BaseModel):
    crop: str | None = None
    growth_stage: str | None = None
    symptoms: list[str] = Field(default_factory=list)
    reported_symptoms: str | None = None
    duration: str | None = None
    location: str | None = None
    soil: str | None = None
    recent_rainfall: str | None = None
    irrigation_frequency: str | None = None
    fertilization: str | None = None
    pesticide: str | None = None
    reason: str | None = None
    visual: dict | None = None
    intent: str | None = None
    pending: str | None = None
    requested_duration: bool | None = None
    forecast_tomorrow: bool | None = None
    market_crop: str | None = None


class Message(BaseModel):
    role: str
    text: str
    language: str
    kind: str | None = None
    links: list[dict] | None = None
    media: dict | None = None
    assessment: CropAssessment | None = None
    mode: str | None = None
    turn: str | None = None


class Conversation(BaseModel):
    id: str
    title: str
    language: str
    created: str
    updated: str
    revision: int
    context: FarmContext
    messages: list[Message]


def owner(request):
    value = request.cookies.get(COOKIE, "")
    if ID.fullmatch(value):
        return value
    if not hasattr(request.state, "owner"):
        request.state.owner = uuid4().hex
    return request.state.owner


def get_conversation(store, browser, identifier):
    if item := store.get(browser, identifier):
        return item
    raise HTTPException(404, "missing")


def generate_advice(previous, original, code, evidence=None, topic=None, frames=()):
    from .intelligence import complete

    answer, context = advise(previous, original, code, evidence, topic)
    return complete(answer, context, original, code, frames), context


def save_turn(request, identifier, code, original="", topic=None, attachment=None, turn_id=None):
    store, browser = request.app.state.store, owner(request)
    item = get_conversation(store, browser, identifier)
    if turn_id and any(message.get("turn") == turn_id for message in item["messages"]):
        return item
    evidence = attachment["evidence"] if attachment else None
    frames = attachment.get("frames", ()) if attachment else ()
    answer, context = generate_advice(item["context"], original, code, evidence, topic, frames)
    if answer["kind"] == "followup" and context.get("pending") == "crop":
        prompt = crop_question(store.get_profile(browser)["profile"], code)
        if prompt:
            answer["text"] = prompt
    message = {"role": "user", "text": original, "language": code, "turn": turn_id}
    if attachment:
        message["media"] = {"id": attachment["id"], "kind": attachment["kind"]}
    messages = [*item["messages"], message, {"role": "assistant", "language": code, **answer}]
    title = item["title"] or original[:76]
    if not store.save(browser, item, messages, context, title, code, attachment):
        current = get_conversation(store, browser, identifier)
        if not turn_id or not any(message.get("turn") == turn_id for message in current["messages"]):
            raise HTTPException(409, "retry")
        return current
    return get_conversation(store, browser, identifier)


async def bounded_body(request, limit):
    length = request.headers.get("content-length")
    if length is not None and (not length.isdecimal() or int(length) > limit):
        raise HTTPException(413, "large")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "large")
        body.extend(chunk)
    if not body:
        raise HTTPException(400, "empty")
    return bytes(body)


BINARY_REQUEST = {"requestBody": {"required": True, "content": {
    "application/octet-stream": {"schema": {"type": "string", "format": "binary"}},
}}}


def create_app(store=None, speech=None):
    @asynccontextmanager
    async def lifespan(application):
        application.state.store = store or Store(os.getenv("FARM_DATA", "data"), os.getenv("DATABASE_URL") or None)
        application.state.speech = speech or ServerSpeech(LANGUAGES)
        try:
            yield
        finally:
            if store is None:
                application.state.store.engine.dispose()

    application = FastAPI(title="Kisan Mitra API", version="1.0", lifespan=lifespan)

    @application.middleware("http")
    async def headers(request, call_next):
        if request.method in {"POST", "DELETE"} and request.headers.get("Sec-Fetch-Site") == "cross-site":
            return JSONResponse({"error": "invalid"}, 403)
        if request.method == "POST" and "json" in request.headers.get("content-type", ""):
            length = request.headers.get("content-length", "")
            if length and (not length.isdecimal() or int(length) > 24_000):
                return JSONResponse({"error": "large"}, 413)
            if len(await request.body()) > 24_000:
                return JSONResponse({"error": "large"}, 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=(self)"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        elif request.url.path == "/sw.js":
            response.headers["Cache-Control"] = "no-cache"
        if hasattr(request.state, "owner"):
            response.set_cookie(COOKIE, request.state.owner, httponly=True, samesite="strict",
                                secure=request.url.scheme == "https", max_age=31_536_000)
        return response

    @application.exception_handler(HTTPException)
    async def http_error(_, exc):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_, exc):
        code = "language" if any(error["loc"][-1] == "language" for error in exc.errors()) else "invalid"
        return JSONResponse({"error": code}, status_code=400)

    @application.exception_handler(MediaError)
    async def invalid_media(_, exc):
        code = str(exc)
        return JSONResponse({"error": code}, status_code=503 if code in {"busy", "unavailable", "wisprUnavailable"} else 422)

    @application.get("/api/health")
    def health():
        return {"status": "ok"}

    @application.get("/api/config")
    def config(request: Request):
        from .intelligence import provider
        owner(request)
        selected = provider()
        speech_options = capabilities()
        preferences = {"local", "browser", "android"}
        if speech_options["wispr"]:
            preferences.add("wispr")
        preference = os.getenv("SPEECH_PROVIDER", "").strip().lower()
        return {"speech": speech_options, "mode": "ai" if selected else "demo",
                "provider": selected.name if selected else None,
                "speech_preference": preference if preference in preferences else None}

    @application.get("/api/languages")
    @application.get("/languages.json", include_in_schema=False)
    def languages():
        return LANGUAGE_CONFIG

    @application.get("/api/farm-profile")
    def farm_profile(request: Request):
        return request.app.state.store.get_profile(owner(request))

    @application.post("/api/farm-profile/answer")
    def farm_profile_answer(data: SpokenAnswer):
        try:
            return parse_answer(data.field, data.text)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @application.post("/api/farm-profile")
    def save_farm_profile(request: Request, data: ProfileUpdate):
        if data.profile.acres is not None and any(
            planting.acres is not None and planting.acres > data.profile.acres for planting in data.profile.plantings
        ):
            raise HTTPException(400, "profilePlotAcres")
        result = request.app.state.store.save_profile(owner(request), data.profile.model_dump(), data.revision)
        if result is None:
            raise HTTPException(409, "profileChanged")
        return result

    @application.get("/api/farm-plan")
    def get_farm_plan(request: Request):
        store, farmer = request.app.state.store, owner(request)
        return calendar(store.plan_settings(farmer), store.get_profile(farmer)["profile"])

    @application.post("/api/farm-plan")
    def update_farm_plan(request: Request, data: PlanTurn):
        store, farmer = request.app.state.store, owner(request)
        settings, profile = store.plan_settings(farmer), store.get_profile(farmer)["profile"]
        try:
            changes, question = plan_turn(data.text, settings, profile)
        except ValueError as error:
            raise HTTPException(400, str(error)) from None
        return calendar(store.plan_settings(farmer, changes) if changes else settings, profile, question)

    @application.get("/api/farm-records")
    def list_farm_records(request: Request, crop: str | None = Query(None, max_length=32),
                          field: str = Query("", max_length=80)):
        if crop is not None and crop not in PROFILE_CROPS:
            raise HTTPException(400, "recordScope")
        return request.app.state.store.farm_records(owner(request), crop, field)

    @application.post("/api/farm-records/interpret")
    def interpret_farm_record(request: Request, data: RecordSpeech):
        store, farmer = request.app.state.store, owner(request)
        try:
            result = interpret_record(data.text, data.draft, store.get_profile(farmer)["profile"])
        except ValueError as error:
            raise HTTPException(400, str(error)) from None
        if result["intent"] == "summary":
            result["records"] = store.farm_records(farmer, result["crop"], result["field"])
        return result

    @application.post("/api/farm-records", status_code=201)
    def save_farm_record(request: Request, data: RecordEntry):
        if data.occurred.year < 2000 or data.occurred > farm_date():
            raise HTTPException(400, "recordDate")
        if data.crop is not None and data.crop not in PROFILE_CROPS:
            raise HTTPException(400, "recordScope")
        result = request.app.state.store.add_record(owner(request), data.model_dump(mode="json"))
        if result is None:
            raise HTTPException(409, "recordChanged")
        return result

    @application.delete("/api/farm-records/{identifier}", status_code=204)
    def remove_farm_record(request: Request, identifier: str):
        if not request.app.state.store.remove_record(owner(request), identifier):
            raise HTTPException(404, "missing")
        return Response(status_code=204)

    @application.post("/api/conversations", status_code=201, response_model=Conversation, response_model_exclude_unset=True)
    def create(request: Request, data: NewConversation):
        return request.app.state.store.create(owner(request), language(data.language))

    @application.get("/api/conversations")
    def history(request: Request):
        return request.app.state.store.list(owner(request))

    @application.get("/api/conversations/{identifier}", response_model=Conversation, response_model_exclude_unset=True)
    def reopen(request: Request, identifier: str):
        return get_conversation(request.app.state.store, owner(request), identifier)

    @application.delete("/api/conversations/{identifier}", status_code=204)
    def delete(request: Request, identifier: str):
        if not request.app.state.store.delete(owner(request), identifier):
            raise HTTPException(404, "missing")
        return Response(status_code=204)

    @application.get("/api/media/{identifier}")
    def preview(request: Request, identifier: str):
        data = request.app.state.store.preview(owner(request), identifier)
        if not data:
            raise HTTPException(404, "missing")
        return Response(data, media_type="image/jpeg")

    @application.post("/api/conversations/{identifier}/turns", response_model=Conversation, response_model_exclude_unset=True)
    def turn(request: Request, identifier: str, data: TurnInput):
        code = language(data.language)
        spoken = language(data.speechLanguage) if data.speechLanguage is not None else None
        if data.topic is None:
            code = reply_language(data.text, code, spoken)
        return save_turn(request, identifier, code, data.text.strip(), data.topic, turn_id=data.turn)

    @application.post("/api/chat", response_model=Conversation, response_model_exclude_unset=True)
    def chat(request: Request, data: ChatInput):
        identifier = data.conversation_id or create(request, data)["id"]
        return turn(request, identifier, data)

    @application.post("/api/speech")
    def synthesize(request: Request, data: SpeechInput, provider: Literal["local", "sarvam"] = "local"):
        if not data.text.strip():
            raise HTTPException(400, "invalid")
        _, _, locale, voice, *_ = LANGUAGES[language(data.language)]
        if provider == "sarvam":
            try:
                audio = sarvam.synthesize(data.text, locale)
            except sarvam.SarvamError:
                raise HTTPException(503, "unavailable") from None
        else:
            audio = request.app.state.speech.synthesize(data.text, voice)
        return Response(audio, media_type="audio/mpeg", headers={"X-Speech-Provider": provider})

    @application.post("/api/speech/transcribe", openapi_extra=BINARY_REQUEST)
    @application.post("/api/transcribe", include_in_schema=False)
    async def transcribe(request: Request, language_code: str = Query("en", alias="language"), fallback: str = "en",
                         provider: Literal["local", "wispr"] = "local",
                         purpose: Literal["conversation", "language-choice"] = "conversation"):
        code = language_code if language_code == "auto" else language(language_code)
        data = await bounded_body(request, 8_000_000)
        options = {"provider": "wispr"} if provider == "wispr" else {}
        if purpose == "language-choice":
            options["language_choice"] = True
        return await run_in_threadpool(request.app.state.speech.transcribe, data, code, language(fallback), **options)

    def checked_kind(kind):
        if kind not in {"image", "video"}:
            raise HTTPException(400, "invalid")
        return kind

    async def media_data(request, kind):
        from .intelligence import provider
        data = await bounded_body(request, 20_000_000 if kind == "video" else 8_000_000)
        return await run_in_threadpool(inspect, data, kind, bool(provider()))

    @application.post("/api/conversations/{identifier}/media", openapi_extra=BINARY_REQUEST)
    async def add_media(request: Request, identifier: str, kind: str, language_code: str | None = Query(None, alias="language"),
                        turn: str | None = Query(None, max_length=48)):
        checked_kind(kind)
        item = get_conversation(request.app.state.store, owner(request), identifier)
        code = language(language_code or item["language"])
        if turn and any(message.get("turn") == turn for message in item["messages"]):
            return item
        preview_data, evidence, frames = await media_data(request, kind)
        attachment = {"id": uuid4().hex, "preview": preview_data, "kind": kind, "evidence": evidence, "frames": frames}
        return await run_in_threadpool(save_turn, request, identifier, code, attachment=attachment, turn_id=turn)

    @application.post("/api/media/upload", openapi_extra=BINARY_REQUEST)
    async def upload(request: Request, conversation_id: str, kind: str, language_code: str | None = Query(None, alias="language")):
        return await add_media(request, conversation_id, kind, language_code, None)

    async def analyze(request, kind, text, code):
        _, evidence, frames = await media_data(request, kind)
        answer, context = await run_in_threadpool(generate_advice, {}, text, language(code), evidence, "crop", frames)
        return {"answer": answer, "context": context, "evidence": evidence}

    @application.post("/api/analyze/image", openapi_extra=BINARY_REQUEST)
    async def analyze_image(request: Request, text: str = Query("", max_length=1600), language_code: str = Query("en", alias="language")):
        return await analyze(request, "image", text, language_code)

    @application.post("/api/analyze/video", openapi_extra=BINARY_REQUEST)
    async def analyze_video(request: Request, text: str = Query("", max_length=1600), language_code: str = Query("en", alias="language")):
        return await analyze(request, "video", text, language_code)

    @application.get("/api/weather")
    def weather(place: str = Query("", max_length=90), language_code: str = Query("en", alias="language"),
                latitude: float | None = Query(None, ge=-90, le=90), longitude: float | None = Query(None, ge=-180, le=180)):
        language(language_code)
        if (latitude is None) != (longitude is None) or (latitude is None and not place.strip()):
            raise HTTPException(400, "invalid")
        result = services.weather_summary(place, language_code, latitude, longitude)
        if not result:
            raise HTTPException(503, "weather_unavailable")
        return result

    @application.get("/api/market-prices")
    def prices(crop: str = Query(min_length=1, max_length=48), district: str = Query(min_length=1, max_length=90)):
        return services.market_quote(crop, district)

    @application.get("/api/demo-scenarios")
    def demo_scenarios():
        return knowledge.SCENARIOS

    @application.get("/api/schemes")
    def schemes(language_code: str = Query("en", alias="language")):
        return services.schemes(language(language_code))

    @application.get("/")
    def index():
        return FileResponse(WEB_ROOT / "index.html")

    @application.get("/{path:path}", include_in_schema=False)
    def static(path: str):
        if not re.fullmatch(r"(?:assets/[\w.-]+|[\w.-]+)", path) or not (WEB_ROOT / path).is_file():
            return JSONResponse({"error": "missing"}, 404)
        return FileResponse(WEB_ROOT / path)

    return application


app = create_app()


if __name__ == "__main__":
    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "8000")))
