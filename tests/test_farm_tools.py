from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.farm_plan import calendar
from app.farm_records import RecordDraft, farm_date, interpret_record
from app.server import create_app
from app.store import Store

PROFILE = {
    "language": "te", "name": "Ravi", "acres": 2, "fields": "North field, East field",
    "plantings": [
        {"crop": "rice", "detail": "rice block", "acres": 1.5},
        {"crop": "mango", "detail": "mango trees", "acres": 0.5},
    ],
    "boundaries": [{"crop": "coconut", "detail": "boundary coconuts", "acres": None}],
}


def test_calendar_rollover_and_irrigation_filter():
    today = date(2026, 12, 13)
    plan = calendar({"district": "guntur", "water": "irrigated"}, PROFILE, today=today)
    assert [month["date"] for month in plan["months"][:2]] == ["2026-12-01", "2027-01-01"]
    assert len(plan["months"]) == 12
    assert plan["acres"] == 2 and plan["settings"]["from_profile"]
    assert plan["settings"]["crops"] == ["rice", "mango"]
    april = plan["months"][4]
    assert {"crop": "mango", "season": "orchard", "action": "harvest"} in april["tasks"]
    assert all(task["action"] != "sow" for month in plan["months"] for task in month["tasks"] if task["crop"] == "mango")
    dry = calendar({"district": "guntur", "water": "rainfed"}, PROFILE, today=today)
    assert {row["season"] for row in dry["withheld"] if row["crop"] == "rice"} == {"kharif", "rabi"}
    assert all(task["crop"] != "rice" for month in dry["months"] for task in month["tasks"])
    assert all(source["url"].startswith("https://") for source in plan["sources"])


def test_spoken_plan_reopens_and_query_does_not_replace_profile_crops(tmp_path):
    app = create_app(Store(tmp_path))
    with TestClient(app) as farmer, TestClient(app) as visitor:
        assert farmer.post("/api/farm-profile", json={"revision": 0, "profile": PROFILE}).status_code == 200
        assert farmer.get("/api/farm-plan").json()["missing"] == "planDistrict"
        reply = farmer.post("/api/farm-plan", json={"text": "గుంటూరు"}).json()
        assert reply["missing"] == "planWater"
        reply = farmer.post("/api/farm-plan", json={"text": "మాకు కాలువ నీరు ఉంది"}).json()
        assert len(reply["months"]) == 12 and reply["settings"]["crops"] == ["rice", "mango"]
        answer = farmer.post("/api/farm-plan", json={"text": "మామిడి కోత ఎప్పుడు?"}).json()
        assert answer["action"] == "harvest" and answer["requested_crops"] == ["mango"]
        assert farmer.get("/api/farm-plan").json()["settings"]["crops"] == ["rice", "mango"]
        assert visitor.get("/api/farm-plan").json()["missing"] == "planDistrict"
        assert farmer.post("/api/farm-plan", json={"text": "I farm in Delhi now"}).json()["error"] == "planDistrict"
        unsure = farmer.post("/api/farm-plan", json={"text": "I am not sure I will have canal water"}).json()
        assert unsure["settings"]["water"] == "unknown" and unsure["withheld"]
        rainfed = farmer.post("/api/farm-plan", json={"text": "I have no dependable irrigation"}).json()
        assert rainfed["settings"]["water"] == "rainfed" and rainfed["withheld"]


@pytest.mark.parametrize("text,kind,amount", [
    ("I spent five hundred and twenty-five rupees on rice seed", "expense", 52500),
    ("పన్నెండు వందల రూపాయలు వరికి కూలి ఇచ్చాను", "wage", 120000),
    ("वरिकी పన్నేండు వందల రొపాయలు కోలి ఇచ్చాను", "wage", 120000),
    ("धान के लिए बारह सौ रुपये मज़दूरी दी", "wage", 120000),
    ("I sold rice for ₹1,20,000.50", "sale", 12000050),
    ("धान ₹८५०० में बेचा", "sale", 850000),
])
def test_record_parser_preserves_rupees_and_paise(text, kind, amount):
    result = interpret_record(text, RecordDraft(), today=date(2026, 12, 13))
    assert result["missing"] is None
    assert result["draft"]["kind"] == kind
    assert result["draft"]["amount_paise"] == amount
    assert result["draft"]["crop"] == "rice"


@pytest.mark.parametrize("text,error", [
    ("I paid ₹500 each to two workers", "recordAmount"),
    ("I spent 1200 or 1500 rupees on rice", "recordAmount"),
    ("I sold rice for 75 dollars", "recordAmount"),
    ("వరికి వందల రూపాయలు కూలి ఇచ్చాను", "recordAmount"),
    ("I spent ₹1500 and sold rice", "recordKind"),
    ("I will pay 1200 rupees in wages tomorrow", "recordDate"),
])
def test_unclear_transactions_reprompt(text, error):
    with pytest.raises(ValueError, match=error):
        interpret_record(text, RecordDraft())


def test_record_draft_confirmation_totals_and_idempotency(tmp_path):
    app = create_app(Store(tmp_path))
    with TestClient(app) as farmer, TestClient(app) as visitor:
        farmer.post("/api/farm-profile", json={"revision": 0, "profile": PROFILE}).raise_for_status()
        source = farmer.post("/api/farm-records/interpret", json={"text": "I paid wages for rice in the North field"})
        assert source.json()["missing"] == "recordAmount"
        result = farmer.post("/api/farm-records/interpret", json={
            "text": "1200 rupees yesterday", "draft": source.json()["draft"],
        }).json()
        entry = {"id": "wage-0000001", **result["draft"]}
        assert entry["field"] == "North field" and entry["amount_paise"] == 120000
        assert entry["occurred"] < farm_date().isoformat()
        assert farmer.get("/api/farm-records").json()["totals"]["count"] == 0
        for _ in range(2):
            assert farmer.post("/api/farm-records", json=entry).status_code == 201
        assert farmer.post("/api/farm-records", json={**entry, "amount_paise": 250000}).status_code == 409
        farmer.post("/api/farm-records", json={**entry, "id": "sale-0000001", "kind": "sale",
                                             "amount_paise": 850000}).raise_for_status()
        summary = farmer.post("/api/farm-records/interpret", json={"text": "How much did I earn from rice?"}).json()
        assert summary["records"]["totals"] == {"sales": 850000, "costs": 120000, "count": 2}
        assert summary["records"]["groups"][0]["field"] == "North field"
        assert visitor.get("/api/farm-records").json()["totals"]["count"] == 0
        assert visitor.delete("/api/farm-records/wage-0000001").status_code == 404
        assert farmer.delete("/api/farm-records/wage-0000001").status_code == 204
        assert farmer.get("/api/farm-records?crop=rice").json()["totals"]["costs"] == 0
