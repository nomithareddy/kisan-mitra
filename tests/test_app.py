import io
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import Mock, call, patch

import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

from app.advisor import advise
from app.language_id import SpokenLanguageDetector
from app.media import MediaError, ServerSpeech, inspect
from app.server import LANGUAGES, create_app
from app.store import Store

CASES = (
    ("en", "My rice leaves have brown spots.", "Three days", "blast"),
    ("te", "వరి ఆకులపై గోధుమ రంగు మచ్చలు ఉన్నాయి.", "మూడు రోజులు", "అగ్గి తెగులు"),
    ("hi", "धान की पत्तियों पर भूरे धब्बे हैं।", "तीन दिन", "ब्लास्ट"),
)


def image_bytes(colour):
    stream = io.BytesIO()
    Image.new("RGB", (180, 160), colour).save(stream, "PNG")
    return stream.getvalue()


class AdvisorTests(unittest.TestCase):
    def test_supported_language_followups(self):
        for language, question, response, expected in CASES:
            with self.subTest(language=language):
                answer, state = advise({}, question, language)
                self.assertEqual(answer["kind"], "followup")
                self.assertEqual(state["pending"], "duration")
                answer, state = advise(state, response, language)
                self.assertEqual(answer["kind"], "guidance")
                self.assertIn(expected, answer["text"])
                self.assertEqual(state["crop"], "rice")

    def test_memory_and_change_of_crop(self):
        _, state = advise({}, "My tomato has yellowing leaves", "en")
        _, state = advise(state, "two days", "en")
        answer, state = advise(state, "My rice now has brown spots", "en")
        self.assertEqual(state["crop"], "rice")
        self.assertNotIn("duration", state)
        self.assertEqual(state["symptoms"], ["spots"])
        self.assertEqual(answer["kind"], "followup")

    def test_telugu_tomato_voice_transcript_preserves_crop_and_symptoms(self):
        answer, state = advise({}, "నా టమైటా ముక్క పాడై పోయంది.", "te")
        self.assertEqual(state["crop"], "tomato")
        self.assertEqual(state["pending"], "symptoms")
        self.assertIn("టమాటా మొక్కలో", answer["text"])

        details = "టమైటా మొక్కా ఆకులు, పస్పురంగులు, ఎండిపై ఉన్ననై."
        for previous in (state, {"intent": "crop", "pending": "crop"}):
            with self.subTest(pending=previous["pending"]):
                answer, updated = advise(previous, details, "te")
                self.assertEqual(updated["crop"], "tomato")
                self.assertEqual(updated["symptoms"], ["yellow", "drying"])
                self.assertEqual(answer["kind"], "guidance")
                self.assertIn("టమాటా ఆకులు పసుపెక్కి ఎండుతున్నాయని", answer["text"])

    def test_mixed_language_and_irrigation(self):
        _, state = advise({}, "వరి leaves have spots", "te")
        self.assertEqual(state["crop"], "rice")
        _, state = advise(state, "three days", "te")
        answer, state = advise(state, "When to irrigate?", "te")
        self.assertEqual(answer["kind"], "followup")
        answer, state = advise(state, "నేల పొడిగా ఉంది", "te")
        self.assertEqual(answer["kind"], "guidance")
        self.assertEqual(state["soil"], "dry")
        self.assertIn("చల్లని సమయంలో", answer["text"])
        self.assertEqual(state["crop"], "rice")

    def test_telugu_spoken_english_leaf_spots_reaches_duration_followup(self):
        for report in ("వరి ఆకులపై బ్రౌన్ స్పాట్స్ ఉన్నాయి.",
                       "మా పలం యొక్క వరి మొక్క ఆకులకు బ్రోన్ స్పర్ట్ ఉనైత",
                       "मापलం యొక్క వరి మొక్క ఆకులకు బ్రోంస్ పోట్స్ ఉన్నై",
                       "వరి మొక్క ఆకులకు బ్ర్రోంస్పర్స్ ఉన్నై"):
            with self.subTest(report=report):
                followup, state = advise({}, report, "te")
                self.assertEqual(state["crop"], "rice")
                self.assertEqual(state["symptoms"], ["spots"])
                self.assertEqual(state["pending"], "duration")
                self.assertIn("ఎన్ని రోజుల", followup["text"])
                answer, state = advise(state, "మూడు రోజల నంచి.", "te")
                self.assertEqual(answer["kind"], "guidance")
                self.assertIn("అగ్గి తెగులు", answer["text"])

    def test_telugu_brown_colour_does_not_imply_wheat(self):
        answer, state = advise({}, "ఆకులపై గోధుమ రంగు మచ్చలు ఉన్నాయి", "te")
        self.assertEqual(answer["kind"], "followup")
        self.assertNotIn("crop", state)
        self.assertEqual(state["pending"], "crop")
        _, state = advise({}, "గోధుమ పంటపై గోధుమరంగు మచ్చలు", "te")
        self.assertEqual(state["crop"], "wheat")

    def test_provides_guidance_after_resolving_missing_crop(self):
        _, state = advise({}, "ఆకులపై గోధుమ రంగు మచ్చలు ఉన్నాయి", "te")
        answer, state = advise(state, "ఇది వరి పంట", "te")
        self.assertEqual(state["crop"], "rice")
        self.assertEqual(answer["kind"], "guidance")
        self.assertIn("అగ్గి తెగులు", answer["text"])

    def test_no_inference_from_negated_pest(self):
        _, state = advise({}, "My tomato has spots, but no insects", "en")
        self.assertEqual(state["symptoms"], ["spots"])

    def test_weather_provenance_and_unavailable_result(self):
        with patch("app.services.weather", return_value=None):
            answer, state = advise({}, "weather near Guntur", "en")
            self.assertEqual(state["location"], "guntur")
            self.assertIn("could not verify", answer["text"])
        data = {"temp": 32, "chance": 65, "rain": 3.2, "date": "2026-11-29", "place": "Guntur"}
        with patch("app.services.weather", return_value=data):
            answer, _ = advise(state, "Vijayawada", "en")
            self.assertIn("65 percent", answer["text"])
            self.assertEqual(answer["links"][0]["label"], "Open-Meteo")

    def test_market_without_key_and_pm_kisan(self):
        with patch.dict("os.environ", {"MARKET_API_KEY": ""}):
            answer, state = advise({}, "rice mandi price", "hi")
            self.assertEqual(state["pending"], "location")
            answer, _ = advise(state, "Guntur", "hi")
            self.assertIn("e-NAM", answer["links"][0]["label"])
        answer, _ = advise({}, "पीएम किसान की स्थिति", "hi")
        self.assertIn("pmkisan.gov.in", answer["links"][0]["url"])

    def test_image_analysis_reacts_to_pixels(self):
        for colour, ratio, unclear in (("#3a861b", 0, False), ("#d5b329", 100, False),
                                       ("#101010", 0, True)):
            preview, evidence = inspect(image_bytes(colour), "image")
            self.assertTrue(preview.startswith(b"\xff\xd8"))
            self.assertEqual(evidence, {"count": 1, "pct": ratio, "unclear": unclear})
        with self.assertRaises(MediaError):
            inspect(b"bad image", "image")


class LanguageDetectorTests(unittest.TestCase):
    def test_supported_language_can_win_among_mixed_scores(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "lid-labels.txt").write_text("en\nhi\nte\nta\nla\n")
            with patch("app.language_id.ort.InferenceSession") as session:
                detector = SpokenLanguageDetector(directory, ("en", "hi", "te"))
            for probabilities, expected in (
                ([0.22, 0.02, 0.03, 0.35, 0.38], "en"),
                ([0.10, 0.03, 0.04, 0.82, 0.01], "ta"),
                ([0.13, 0.10, 0.10, 0.35, 0.32], None),
            ):
                with self.subTest(probabilities=probabilities):
                    session.return_value.run.return_value = [np.log([probabilities])]
                    self.assertEqual(detector.detect([200] * 16_000), expected)

    def test_short_language_choice_retries_the_same_recording_when_detection_is_wrong(self):
        with patch.dict("os.environ", {"FARM_LANGUAGE_DATA": ""}):
            speech = ServerSpeech(LANGUAGES)
        speech.detector = Mock()
        speech.detector.detect.return_value = "kn"
        wav_path, samples = Path("speech.wav"), [200] * 8_000
        with patch.object(speech, "decode_whisper", side_effect=(
            {"text": "The logo.", "language": "en"},
            {"text": "تեղగులో మాటలా డాలి", "language": "te"},
        )) as decode:
            normal = speech.transcribe_local(wav_path, samples, "auto", "en")
            self.assertEqual(normal, {"text": "", "language": "kn", "provider": "local"})
            decode.assert_not_called()
            choice = speech.transcribe_language_choice(wav_path, samples, "en")
            self.assertEqual(choice["text"], "تեղగులో మాటలా డాలి")
            self.assertEqual(decode.call_args_list, [
                call(wav_path, samples, "en", language_choice=True),
                call(wav_path, samples, "te", language_choice=True),
            ])


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.store = Store(cls.directory.name)
        cls.app = create_app(cls.store)
        cls.client = TestClient(cls.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.store.engine.dispose()
        cls.directory.cleanup()

    def setUp(self):
        self.client.cookies.clear()

    def request(self, path, body=None, client=None):
        client = client or self.client
        if isinstance(body, dict):
            response = client.post(path, json=body)
        elif body is not None:
            response = client.post(path, content=body)
        else:
            response = client.get(path)
        if response.is_error:
            raise HTTPError(str(response.url), response.status_code, response.reason_phrase,
                            response.headers, io.BytesIO(response.content))
        if response.headers.get("content-type", "").startswith("application/json"):
            return response.json()
        return response.content

    def test_serves_assets_and_config(self):
        self.assertIn(b"Kisan Mitra", self.request("/"))
        self.assertEqual(self.request("/api/health"), {"status": "ok"})
        self.assertEqual(len(self.request("/languages.json")), 23)
        self.assertIn("speech", self.request("/api/config"))
        self.assertGreater(len(self.request("/assets/farm.webp")), 1000)

    def test_replies_follow_language_changes_without_resetting_crop_context(self):
        item = self.request("/api/conversations", {"language": "en"})
        path = f"/api/conversations/{item['id']}"
        cases = (
            ("వరి ఆకులపై మచ్చలు", "en", "en", "te", "ఎన్ని రోజుల"),
            ("तीन दिन", "en", None, "hi", "ब्लास्ट"),
            ("What about the spots?", "hi", None, "en", "blast"),
        )
        for question, fallback, speech_language, expected, keyword in cases:
            with self.subTest(language=expected):
                item = self.request(path + "/turns", {
                    "text": question, "language": fallback, "speechLanguage": speech_language,
                })
                self.assertEqual(item["language"], expected)
                self.assertEqual(item["messages"][-1]["language"], expected)
                self.assertIn(keyword, item["messages"][-1]["text"])
                self.assertEqual(item["context"]["crop"], "rice")
        self.assertEqual(self.request(path)["messages"], item["messages"])

    def test_transliterated_speech_keeps_reported_language_and_short_reply_uses_fallback(self):
        item = self.request("/api/conversations", {"language": "en"})
        turns = f"/api/conversations/{item['id']}/turns"
        first = self.request(turns, {
            "text": "dhan spots", "language": "en", "speechLanguage": "hi",
        })
        self.assertEqual(first["language"], "hi")
        followup = self.request(turns, {"text": "3", "language": "hi"})
        self.assertEqual(followup["language"], "hi")
        topic = self.request(turns, {"text": "PM-KISAN", "topic": "scheme", "language": "hi"})
        self.assertEqual(topic["language"], "hi")
        self.assertIn("पीएम किसान", topic["messages"][-1]["text"])

    def test_session_followup_upload_reopen_ownership_and_idempotency(self):
        self.request("/api/config")
        item = self.request("/api/conversations", {"language": "te"})
        path = f"/api/conversations/{item['id']}"
        data = {"language": "te", "text": "వరి ఆకులపై మచ్చలు", "turn": "first"}
        first = self.request(path + "/turns", data)
        self.assertEqual(first["messages"][-1]["kind"], "followup")
        self.assertEqual(len(self.request(path + "/turns", data)["messages"]), 2)
        second = self.request(path + "/turns", {
            "language": "te", "text": "మూడు రోజులుగా", "turn": "second",
        })
        self.assertEqual(second["messages"][-1]["kind"], "guidance")
        image = self.request(path + "/media?kind=image&language=te&turn=photo", image_bytes("#d5b329"))
        self.assertEqual(image["context"]["visual"]["pct"], 100)
        url = "/api/media/" + image["messages"][-2]["media"]["id"]
        self.assertTrue(self.request(url).startswith(b"\xff\xd8"))
        self.assertEqual(self.request("/api/conversations")[0]["crop"], "rice")
        self.assertEqual(self.request(path)["messages"], image["messages"])
        other = TestClient(self.app)
        self.assertEqual(self.request("/api/conversations", client=other), [])
        for protected in (path, url):
            with self.assertRaises(HTTPError) as error:
                self.request(protected, client=other)
            self.assertEqual(error.exception.code, 404)

    def test_bad_inputs_and_unsupported_language(self):
        for path, data, expected in (
            ("/api/conversations", {"language": "ta"}, 400),
            ("/api/conversations", {"language": ["en"]}, 400),
            ("/api/speech", {"language": "en", "text": ""}, 400),
        ):
            with self.assertRaises(HTTPError) as error:
                self.request(path, data)
            self.assertEqual(error.exception.code, expected)

    def test_store_survives_reopen(self):
        item = self.store.create("reopen-owner", "hi")
        self.assertTrue(self.store.save("reopen-owner", item, [{"role": "user", "text": "धान"}],
                                        {"crop": "rice"}, "धान", "hi"))
        reopened = Store(self.directory.name)
        self.assertEqual(reopened.get("reopen-owner", item["id"])["title"], "धान")
        self.assertFalse(reopened.save("reopen-owner", item, [], {}, "", "hi"))


if __name__ == "__main__":
    unittest.main()


def test_market_tile_uses_crop_and_location_in_the_same_turn(monkeypatch, tmp_path):
    monkeypatch.delenv("MARKET_API_KEY", raising=False)
    with TestClient(create_app(Store(tmp_path))) as client:
        response = client.post("/api/chat", json={"language": "en", "text": "Rice in Guntur", "topic": "market"})
    result = response.json()
    assert result["context"]["location"] == "guntur"
    assert "demonstration data" in result["messages"][-1]["text"]


def test_api_contract_and_demo_reference_pack(tmp_path):
    with TestClient(create_app(Store(tmp_path))) as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert {"/api/chat", "/api/analyze/image", "/api/analyze/video", "/api/speech/transcribe",
                "/api/weather", "/api/schemes", "/api/market-prices"} <= paths.keys()
        assert len(client.get("/api/demo-scenarios").json()) == 10
        schemes = client.get("/api/schemes?language=te").json()
        assert {item["id"] for item in schemes} == {"pm-kisan", "pmfby", "kcc", "soil-health-card"}
        assert "బీమా" in next(item["summary"] for item in schemes if item["id"] == "pmfby")
        with patch.dict("os.environ", {"MARKET_API_KEY": "", "FARM_WEATHER": "0"}):
            price = client.get("/api/market-prices?crop=tomato&district=Guntur").json()
            assert price["mode"] == "sample" and price["unit"] == "INR/quintal"
            assert client.get("/api/weather?place=Guntur").status_code == 503


def test_delete_removes_preview_and_protects_other_browser(tmp_path):
    app = create_app(Store(tmp_path))
    with TestClient(app) as client:
        chat = client.post("/api/chat", json={"text": "My tomato leaves have brown spots."}).json()
        path = "/api/conversations/" + chat["id"]
        result = client.post(path + "/media?kind=image", content=image_bytes("#d5b329")).json()
        preview_path = "/api/media/" + result["messages"][-2]["media"]["id"]
        other = TestClient(app)
        assert other.delete(path).status_code == 404
        assert client.get(preview_path).status_code == 200
        assert client.delete(path).status_code == 204
        assert client.get(preview_path).status_code == 404
        assert client.get(path).status_code == 404
        assert client.get("/api/conversations").json() == []


def test_structured_visual_has_no_unsupported_certainty_or_severity(tmp_path):
    with TestClient(create_app(Store(tmp_path))) as client:
        response = client.post("/api/analyze/image", params={"text": "My tomato leaves have spots for three days"},
                               content=image_bytes("#d5b329"))
        assert response.status_code == 200
        answer = response.json()["answer"]
        assert answer["mode"] == "demo"
        assert answer["assessment"]["crop"] == "tomato"
        assert answer["assessment"]["severity"] is None
        assert answer["assessment"]["confidence"] == "limited"
        assert answer["assessment"]["yellow_brown_pct"] == 100
        assert answer["assessment"]["next_steps"]
        assert "preliminary" in answer["text"]
        assert client.post("/api/analyze/video", content=b"").status_code == 400


def test_failed_ai_returns_existing_advice(tmp_path):
    with patch.dict("os.environ", {"FARM_AI_PROVIDER": "openai", "OPENAI_API_KEY": "test-key"}):
        with patch("app.intelligence.Provider.assess", side_effect=TimeoutError):
            with TestClient(create_app(Store(tmp_path))) as client:
                response = client.post("/api/chat", json={"text": "My rice leaves have spots for three days."})
                answer = response.json()["messages"][-1]
                assert answer["mode"] == "fallback"
                assert "blast" in answer["text"]


def test_weather_dashboard_real_fields_with_mock_upstream():
    from app.services import weather_summary

    payload = {
        "current": {"temperature_2m": 27, "relative_humidity_2m": 65, "wind_speed_10m": 12, "time": "2026-11-30T10:00"},
        "daily": {"time": ["2026-11-30"], "temperature_2m_max": [32],
                  "precipitation_probability_max": [70], "precipitation_sum": [8.2]},
    }
    with patch.dict("os.environ", {"FARM_WEATHER": "1"}):
        with patch("app.services.fetch_json", return_value=payload):
            forecast = weather_summary("", "hi", 16.306, 80.437)
            assert forecast["current"]["humidity"] == 65
            assert forecast["forecast"][0]["chance"] == 70
            assert forecast["mode"] == "live"


def test_ai_assessment_uses_safe_actions_and_rejects_dosage(tmp_path):
    response = {
        "observations": "A few leaf spots appear elongated.",
        "possibilities": ["Possible rice blast"],
        "action_ids": ["compare_plants", "unknown_action"],
    }
    with patch.dict("os.environ", {"FARM_AI_PROVIDER": "openai", "OPENAI_API_KEY": "test-key"}):
        with patch("app.intelligence.Provider.assess", return_value=response):
            with TestClient(create_app(Store(tmp_path))) as client:
                question = {"text": "My rice leaves have spots for three days."}
                answer = client.post("/api/chat", json=question).json()["messages"][-1]
                assert answer["mode"] == "ai"
                assert "Preliminary AI observation" in answer["text"]
                assert len(answer["assessment"]["next_steps"]) == 1
                response["observations"] = "Use 20 ml per litre."
                answer = client.post("/api/chat", json=question).json()["messages"][-1]
                assert answer["mode"] == "fallback"
                assert "20 ml" not in answer["text"]


def test_weather_falls_back_to_met_norway_and_caches():
    from app import services

    met = {"properties": {"timeseries": [
        {"time": "2026-12-13T03:00:00Z", "data": {
            "instant": {"details": {"air_temperature": 26.0, "relative_humidity": 70, "wind_speed": 3.0}},
            "next_1_hours": {"details": {"precipitation_amount": 1.5, "probability_of_precipitation": 60}}}},
        {"time": "2026-12-13T04:00:00Z", "data": {
            "instant": {"details": {"air_temperature": 30.4, "relative_humidity": 60, "wind_speed": 2.0}},
            "next_1_hours": {"details": {"precipitation_amount": 0.5, "probability_of_precipitation": 40}}}},
        {"time": "2026-12-14T00:00:00Z", "data": {
            "instant": {"details": {"air_temperature": 24.0, "relative_humidity": 80, "wind_speed": 1.0}},
            "next_6_hours": {"details": {"precipitation_amount": 3.0, "probability_of_precipitation": 75}}}},
    ]}}
    calls = []

    def upstream(url, **params):
        calls.append(url)
        return met if url == services.MET_FORECAST else {}

    services._forecasts.clear()
    with patch.dict("os.environ", {"FARM_WEATHER": "1"}), patch("app.services.fetch_json", side_effect=upstream):
        today = services.weather("Guntur", "en")
        assert today == {"place": "Guntur, Andhra Pradesh", "date": "2026-12-13", "temp": 30, "chance": 60, "rain": 2.0,
                         "source": "https://www.met.no/en"}
        summary = services.weather_summary("గుంటూరు", "te")
        assert summary["source"] == "https://www.met.no/en"
        assert summary["current"]["wind"] == 10.8
        assert summary["forecast"][1] == {"date": "2026-12-14", "temp": 24.0, "chance": 75, "rain": 3.0}
    # Known district needs no geocoding, and the second lookup is served from cache.
    assert services.GEOCODE not in calls
    assert calls == [services.FORECAST, services.MET_FORECAST]
    services._forecasts.clear()


def test_weather_unavailable_when_all_providers_fail():
    from app import services

    services._forecasts.clear()
    with patch.dict("os.environ", {"FARM_WEATHER": "1"}), patch("app.services.fetch_json", return_value={}):
        assert services.weather_summary("Warangal", "en") is None
        assert services.weather("Warangal", "en") is None


def test_met_norway_without_probability_reports_amount_only(tmp_path):
    from app import services

    met = {"properties": {"timeseries": [
        {"time": "2026-12-13T06:00:00Z", "data": {
            "instant": {"details": {"air_temperature": 23.6, "relative_humidity": 70, "wind_speed": 2.0}},
            "next_1_hours": {"details": {"precipitation_amount": 0.5}}}},
    ]}}
    services._forecasts.clear()
    upstream = lambda url, **params: met if url == services.MET_FORECAST else {}
    with patch.dict("os.environ", {"FARM_WEATHER": "1"}), patch("app.services.fetch_json", side_effect=upstream):
        day = services.weather("Patna", "en")
        assert day["chance"] is None and day["rain"] == 0.5
        with TestClient(create_app(Store(tmp_path))) as client:
            answer = client.post("/api/chat", json={"text": "What is the weather in Patna?"}).json()["messages"][-1]
            assert "0.5 millimetres of rain expected" in answer["text"]
            assert "percent" not in answer["text"]
            assert answer["links"][0]["label"] == "MET Norway"
    services._forecasts.clear()
