"""Network data providers. Only the fixed upstream hosts are contacted."""
import json
import os
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
AGMARKNET = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

PLACES = {
    "హైదరాబాద్": "Hyderabad", "हैदराबाद": "Hyderabad", "గుంటూరు": "Guntur",
    "गुंटूर": "Guntur", "విజయవాడ": "Vijayawada", "विजयवाड़ा": "Vijayawada",
    "వరంగల్": "Warangal", "वारंगल": "Warangal", "दिल्ली": "Delhi", "ఢిల్లీ": "Delhi",
    "लखनऊ": "Lucknow", "లక్నో": "Lucknow", "पटना": "Patna", "పాట్నా": "Patna",
    "पुणे": "Pune", "పూణే": "Pune",
}


def fetch_json(url, **params):
    try:
        with urlopen(f"{url}?{urlencode(params)}", timeout=4) as response:
            result = json.loads(response.read(250_000))
            return result if isinstance(result, dict) else {}
    except (URLError, TimeoutError, ValueError, OSError):
        return {}


def locate(place, state, language):
    query = PLACES.get(place, place)
    result = fetch_json(GEOCODE, name=query, count=10, language=language, countryCode="IN")
    candidates = result.get("results", [])
    if state:
        candidates = [item for item in candidates if state in {
            item.get(key, "").casefold() for key in ("admin1", "admin2")
        }]
    return candidates[0] if candidates else None


def weather(place, language, tomorrow=False):
    if os.environ.get("FARM_WEATHER", "1") == "0":
        return None
    city, _, region = place.partition(",")
    match = locate(city.strip(), region.strip().casefold(), language)
    if not match:
        return None
    result = fetch_json(FORECAST, latitude=match["latitude"], longitude=match["longitude"],
                        daily="temperature_2m_max,precipitation_probability_max,precipitation_sum",
                        timezone="Asia/Kolkata", forecast_days=2).get("daily", {})
    i = int(tomorrow)
    try:
        return {"place": ", ".join(filter(None, (match["name"], match.get("admin1")))),
                "date": result["time"][i], "temp": round(result["temperature_2m_max"][i]),
                "chance": int(result["precipitation_probability_max"][i]),
                "rain": round(result["precipitation_sum"][i], 1)}
    except (KeyError, IndexError, TypeError):
        return None


def market_price(crop, place):
    key = os.environ.get("MARKET_API_KEY")
    if not key:
        return None
    district, _, _ = place.partition(",")
    result = fetch_json(AGMARKNET, **{
        "api-key": key, "format": "json", "limit": 1,
        "filters[commodity]": {"rice": "Paddy(Dhan)(Common)", "chilli": "Green Chilli"}.get(crop, crop.title()),
        "filters[district]": PLACES.get(district, district).strip().title(),
    })
    if result.get("records"):
        record = result["records"][0]
        if all(record.get(field) for field in ("market", "arrival_date", "modal_price")):
            return {"market": record["market"], "date": record["arrival_date"], "price": record["modal_price"]}
    return None
