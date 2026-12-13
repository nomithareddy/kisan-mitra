from fastapi.testclient import TestClient
import pytest

from app.farm_profile import parse_answer
from app.server import create_app
from app.store import Store


@pytest.mark.parametrize(("text", "expected"), [
    ("I farm one and a half acres", 1.5),
    ("నా దగ్గర రెండున్నర ఎకరాలు ఉన్నాయి", 2.5),
    ("मेरे पास दो एकड़ ज़मीन है", 2),
    ("ना दग्गर 2 एकराल पोलं ఉంది", 2),
    ("ఆకులు", None),
    ("I have two hectares", None),
    ("-2 acres", None),
    ("2 acres and 3 acres", None),
])
def test_spoken_acreage_checks_units_and_ambiguity(text, expected):
    if expected is None:
        with pytest.raises(ValueError, match="profileAcres"):
            parse_answer("acres", text)
    else:
        assert parse_answer("acres", text) == {"acres": expected}


def test_spoken_plantings_keep_block_area_separate_from_boundary_trees():
    speech = "అర ఎకరంలో మామిడి చెట్లు, ప్రతి ఎకరం గట్ల మీద కొబ్బరి చెట్లు"
    result = parse_answer("plantings", speech)
    assert result["plantings"] == [{"crop": "mango", "detail": "అర ఎకరంలో మామిడి చెట్లు", "acres": .5}]
    assert result["boundaries"] == [{"crop": "coconut", "detail": "ప్రతి ఎకరం గట్ల మీద కొబ్బరి చెట్లు", "acres": None}]
    assert parse_answer("name", "నా పేరు రవి") == {"name": "రవి"}
    assert parse_answer("fields", "దాటవేయండి") == {"fields": ""}
    mixed_script = parse_answer("plantings", "أرَ ఎకరన్లో మామిడి చెట్లు ఉన్నాయి")
    assert mixed_script["plantings"][0]["acres"] == .5
    boundary = parse_answer("boundaries", "పులం గట్ల మీద కొర్బరి చెట్లు ఉన్నాయ్")
    assert boundary["boundaries"][0]["crop"] == "coconut"


def test_confirmed_profile_persists_and_helps_a_new_private_chat(tmp_path):
    store = Store(tmp_path)
    app = create_app(store)
    with TestClient(app) as farmer:
        assert farmer.get("/api/farm-profile").json() == {"profile": None, "revision": 0}
        fields = farmer.post("/api/farm-profile/answer", json={
            "field": "plantings", "text": "half an acre of mango trees and coconut trees along each field boundary",
        }).json()
        assert farmer.get("/api/farm-profile").json()["profile"] is None
        profile = {"language": "te", "name": "రవి", "acres": 2, "fields": "ఉత్తర పొలం", **fields}
        committed = farmer.post("/api/farm-profile", json={"profile": profile, "revision": 0})
        assert committed.status_code == 200
        assert committed.json()["revision"] == 1
        assert farmer.post("/api/farm-profile", json={"profile": profile, "revision": 0}).status_code == 409
        assert farmer.get("/api/farm-profile").headers["cache-control"] == "no-store"
        saved = farmer.get("/api/farm-profile").json()["profile"]
        assert saved["name"] == "రవి" and saved["plantings"][0]["acres"] == .5
        assert saved["boundaries"][0]["acres"] is None

        first = farmer.post("/api/chat", json={"text": "ఆకుల మీద మచ్చలు ఉన్నాయి", "language": "te"}).json()
        assert first["context"]["pending"] == "crop" and not first["context"].get("crop")
        assert "మామిడి" in first["messages"][-1]["text"] and "కొబ్బరి" in first["messages"][-1]["text"]
        crop_named = farmer.post("/api/chat", json={"text": "వరి ఆకుల మీద మచ్చలు", "language": "te"}).json()
        assert crop_named["context"]["crop"] == "rice"
        assert "మామిడి" not in crop_named["messages"][-1]["text"]
        cookies = dict(farmer.cookies)

    with TestClient(create_app(Store(tmp_path)), cookies=cookies) as reopened:
        assert reopened.get("/api/farm-profile").json()["profile"] == saved
        edited = dict(saved, acres=3)
        assert reopened.post("/api/farm-profile", json={"profile": edited, "revision": 1}).json()["revision"] == 2

    with TestClient(create_app(Store(tmp_path))) as other:
        assert other.get("/api/farm-profile").json() == {"profile": None, "revision": 0}
        response = other.post("/api/chat", json={"text": "ఆకుల మీద మచ్చలు ఉన్నాయి", "language": "te"}).json()
        assert "మామిడి" not in response["messages"][-1]["text"]
