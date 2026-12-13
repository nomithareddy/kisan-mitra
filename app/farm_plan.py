"""Build a rolling, month-level crop calendar from district extension references."""
import json
import re
from datetime import date
from pathlib import Path
from pydantic import Field

from .advisor import FARM_LOCATION, matches
from .farm_profile import PROFILE_CROPS, ProfileModel, normalized
from .farm_records import farm_date

REFERENCE = json.loads((Path(__file__).resolve().parents[1] / "knowledge" / "crop_calendar.json").read_text())
DISTRICTS = {code: district["aliases"] for code, district in REFERENCE["districts"].items()}
WATER = {
    "rainfed": ("rainfed|rain fed|rain-fed|rain only|only rain|no (?:assured |dependable |reliable )?irrigation|no canal|depend on rain",
                "వర్షాధార|వాన మీద|వర్షం మీద|సాగునీరు లేదు|కాలువ లేదు|వాన నీరు|వర్షపు నీరు",
                "बारानी|वर्षा आधारित|बारिश पर|सिंचाई नहीं|सिर्फ बारिश"),
    "irrigated": ("irrigated|irrigation|canal|borewell|bore well|tube well|drip|well water",
                  "కాలువ|బోరు|సాగునీరు|బావి|బిందు సేద్యం", "नहर|बोरवेल|ट्यूबवेल|कुआँ|कुआं|सिंचाई|ड्रिप"),
    "unknown": ("not sure|don.t know|unknown|unreliable", "తెలియదు|ఖచ్చితంగా తెలియదు", "पता नहीं|मालूम नहीं"),
}
QUERY = re.compile(r"^(?:when|what|which|show|how|can i|should i|is it)\b|ఎప్పుడు|ఏ నెల|ఏం చేయ|ఏమి చేయ|कब|किस महीने|क्या कर")
NEXT = re.compile(r"next month|వచ్చే నెల|తర్వాత నెల|अगले महीने")
NOW = re.compile(r"this month|this week|today|tomorrow|ఈ నెల|ఈ వారం|ఈ రోజు|ఈరోజు|రేపు|इस महीने|इस हफ्ते|आज|कल")
ACTIONS = {
    "harvest": ("harvest|harvesting|reap", "కోత|కోయ", "कटाई|काट"),
    "sow": ("sow|sowing|plant|planting", "విత్త|నాటు|నాట", "बुवाई|बोना|रोप"),
    "market": ("sell|sale|market", "అమ్మ|మార్కెట్", "बेच|बिक्री|मंडी"),
}
MONTHS = (
    ("january", "జనవరి", "जनवरी"), ("february", "ఫిబ్రవరి", "फ़रवरी", "फरवरी"),
    ("march", "మార్చి", "मार्च"), ("april", "ఏప్రిల్", "अप्रैल"),
    ("may", "మే", "मई"), ("june", "జూన్", "जून"), ("july", "జూలై", "जुलाई"),
    ("august", "ఆగస్టు", "अगस्त"), ("september", "సెప్టెంబర్", "सितंबर", "सितम्बर"),
    ("october", "అక్టోబర్", "अक्टूबर"), ("november", "నవంబర్", "नवंबर", "नवम्बर"),
    ("december", "డిసెంబర్", "दिसंबर", "दिसम्बर"),
)


class PlanTurn(ProfileModel):
    text: str = Field(min_length=1, max_length=360)


def profile_crops(profile):
    return list(dict.fromkeys(
        block["crop"] for block in (profile or {}).get("plantings", []) if block.get("crop") in PROFILE_CROPS
    ))


def plan_turn(text, settings, profile):
    text = normalized(text)
    districts = matches(text, DISTRICTS)
    if len(districts) > 1 or (not districts and settings.get("district") and FARM_LOCATION.search(text)):
        raise ValueError("planDistrict")
    waters = matches(text, WATER)
    if "unknown" in waters:
        waters = ["unknown"]
    elif "rainfed" in waters and ("no " in text or "లేదు" in text or "नहीं" in text):
        waters = ["rainfed"]
    if len(waters) > 1:
        raise ValueError("planWater")
    crops = matches(text, PROFILE_CROPS)
    query = bool(QUERY.search(text))
    changes = {}
    if districts:
        changes["district"] = districts[0]
    if waters:
        changes["water"] = waters[0]
    if crops and (not query or not (settings.get("crops") or profile_crops(profile))):
        changes["crops"] = crops[:6]
    if re.search(r"use (?:my )?profile crops|పొలం వివరాల్లోని పంటలు|प्रोफ़ाइल की फसलें", text):
        changes["crops"] = None
    ask_month = next((index for index, aliases in enumerate(MONTHS, 1)
                      if re.search(rf"\b{aliases[0]}\b", text) or any(alias in text for alias in aliases[1:])), None)
    focus = "next" if NEXT.search(text) else "now" if NOW.search(text) else ask_month
    action = next(iter(matches(text, ACTIONS)), None) if query else None
    return changes, {"month": focus, "action": action, "crops": crops if query else []}


def add_month(first, offset):
    year, index = divmod(first.year * 12 + first.month - 1 + offset, 12)
    return date(year, index + 1, 1)


def month_sequence(first, last):
    return [(first + index - 1) % 12 + 1 for index in range((last - first) % 12 + 1)]


def crop_tasks(window, month):
    sow, harvest = window.get("sow", []), window["harvest"]
    tasks = []
    if sow:
        if month == (sow[0] - 2) % 12 + 1:
            tasks.append("prepare")
        if month in sow:
            tasks.append("sow")
        elif month in month_sequence(sow[-1], harvest[0])[1:-1]:
            tasks.append("scout")
    elif month == (harvest[0] - 2) % 12 + 1:
        tasks.append("scout")
    if month in harvest:
        tasks.extend(("harvest", "market"))
    return tasks


def calendar(settings, profile=None, request=None, today=None):
    today = today or farm_date()
    request = request or {}
    from_profile = not settings.get("crops")
    crops = settings.get("crops") or profile_crops(profile)[:6]
    district = REFERENCE["districts"].get(settings.get("district"))
    water = settings.get("water")
    missing = "planDistrict" if not district else "planWater" if not water else "planCrops" if not crops else None
    response = {
        "settings": {**settings, "crops": crops, "from_profile": from_profile and bool(crops)},
        "districts": {code: entry["names"] for code, entry in REFERENCE["districts"].items()},
        "district": district["names"] if district else None,
        "acres": (profile or {}).get("acres"), "missing": missing, "months": [],
        "uncovered": [], "withheld": [], "sources": [], "available_crops": list(district["crops"]) if district else [],
        "focus": None, "action": request.get("action"), "requested_crops": request.get("crops", []),
    }
    if missing:
        return response

    selected = list(dict.fromkeys((*crops, *response["requested_crops"])))[:6]
    windows = []
    references = {}
    for crop in selected:
        if crop not in district["crops"]:
            response["uncovered"].append(crop)
        for window in district["crops"].get(crop, []):
            if window.get("irrigation") and water != "irrigated":
                response["withheld"].append({"crop": crop, "season": window["season"]})
                continue
            windows.append((crop, window))
            for reference in window["sources"]:
                references[reference] = REFERENCE["sources"][reference]

    first = today.replace(day=1)
    for index in range(12):
        start = add_month(first, index)
        tasks = [
            {"crop": crop, "season": window["season"], "action": action}
            for crop, window in windows for action in crop_tasks(window, start.month)
        ]
        response["months"].append({"date": start.isoformat(), "tasks": tasks})
    focus = request.get("month")
    if focus == "next":
        response["focus"] = 1
    elif isinstance(focus, int):
        response["focus"] = (focus - today.month) % 12
    elif focus == "now" or not request.get("action"):
        response["focus"] = 0
    response["sources"] = list(references.values())
    return response
