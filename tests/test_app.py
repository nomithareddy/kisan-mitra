import io
import json
import tempfile
import threading
import unittest
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from unittest.mock import patch

import numpy as np
from PIL import Image

from app.advisor import advise
from app.language_id import SpokenLanguageDetector
from app.media import MediaError, inspect
from app.server import Server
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


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.store = Store(cls.directory.name)
        cls.server = Server(("127.0.0.1", 0), cls.store)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()
        cls.directory.cleanup()

    def setUp(self):
        self.client = build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, path, body=None, client=None):
        client = client or self.client
        headers = {}
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        with client.open(Request(self.base + path, data=body, headers=headers), timeout=5) as response:
            raw = response.read()
            if response.headers.get_content_type() == "application/json":
                return json.loads(raw)
            return raw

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
        other = build_opener(HTTPCookieProcessor(CookieJar()))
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
