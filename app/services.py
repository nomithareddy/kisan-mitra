"""Network data providers. Only the fixed upstream hosts are contacted."""
import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .knowledge import schemes


GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
MET_FORECAST = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
# Open-Meteo and MET Norway both ask clients to identify themselves.
USER_AGENT = "KisanMitra/1.0 (+https://github.com/nomithareddy/kisan-mitra)"
IST = timezone(timedelta(hours=5, minutes=30))
LOG = logging.getLogger("kisan.services")

# Demo districts resolve without a geocoding round trip.
KNOWN_PLACES = {
    "guntur": {"name": "Guntur", "admin1": "Andhra Pradesh", "latitude": 16.3008, "longitude": 80.4428},
    "krishna": {"name": "Machilipatnam", "admin1": "Andhra Pradesh", "latitude": 16.1875, "longitude": 81.1389},
    "machilipatnam": {"name": "Machilipatnam", "admin1": "Andhra Pradesh", "latitude": 16.1875, "longitude": 81.1389},
    "vijayawada": {"name": "Vijayawada", "admin1": "Andhra Pradesh", "latitude": 16.5062, "longitude": 80.6480},
    "warangal": {"name": "Warangal", "admin1": "Telangana", "latitude": 17.9689, "longitude": 79.5941},
    "hyderabad": {"name": "Hyderabad", "admin1": "Telangana", "latitude": 17.3850, "longitude": 78.4867},
    "delhi": {"name": "Delhi", "admin1": "Delhi", "latitude": 28.6139, "longitude": 77.2090},
    "lucknow": {"name": "Lucknow", "admin1": "Uttar Pradesh", "latitude": 26.8467, "longitude": 80.9462},
    "patna": {"name": "Patna", "admin1": "Bihar", "latitude": 25.5941, "longitude": 85.1376},
    "pune": {"name": "Pune", "admin1": "Maharashtra", "latitude": 18.5204, "longitude": 73.8567},
}
FORECAST_TTL = 20 * 60
STALE_TTL = 6 * 60 * 60
_forecasts = {}
_forecast_lock = Lock()
AGMARKNET = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

PLACES = {
    "హైదరాబాద్": "Hyderabad", "हैदराबाद": "Hyderabad", "గుంటూరు": "Guntur",
    "गुंटूर": "Guntur", "విజయవాడ": "Vijayawada", "विजयवाड़ा": "Vijayawada",
    "వరంగల్": "Warangal", "वारंगल": "Warangal", "दिल्ली": "Delhi", "ఢిల్లీ": "Delhi",
    "लखनऊ": "Lucknow", "లక్నో": "Lucknow", "पटना": "Patna", "పాట్నా": "Patna",
    "पुणे": "Pune", "పూణే": "Pune", "కృష్ణా": "Krishna", "कृष्णा": "Krishna",
}


def fetch_json(url, **params):
    request = Request(f"{url}?{urlencode(params)}", headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=6) as response:
            result = json.loads(response.read(2_000_000))
            return result if isinstance(result, dict) else {}
    except HTTPError as error:
        LOG.warning("upstream %s returned HTTP %s", url.split("/")[2], error.code)
        error.close()
    except (URLError, TimeoutError, ValueError, OSError) as error:
        LOG.warning("upstream %s failed: %s", url.split("/")[2], type(error).__name__)
    return {}


def locate(place, state, language):
    query = PLACES.get(place, place)
    known = KNOWN_PLACES.get(query.strip().casefold())
    if known and (not state or state in {known["admin1"].casefold(), known["name"].casefold()}):
        return dict(known)
    result = fetch_json(GEOCODE, name=query, count=10, language=language, countryCode="IN")
    candidates = result.get("results", [])
    if state:
        candidates = [item for item in candidates if state in {
            item.get(key, "").casefold() for key in ("admin1", "admin2")
        }]
    return candidates[0] if candidates else None


def open_meteo_forecast(latitude, longitude):
    payload = fetch_json(FORECAST, latitude=latitude, longitude=longitude,
                         current="temperature_2m,relative_humidity_2m,wind_speed_10m",
                         daily="temperature_2m_max,precipitation_probability_max,precipitation_sum",
                         timezone="Asia/Kolkata", forecast_days=3)
    try:
        current, daily = payload["current"], payload["daily"]
        days = [{"date": day, "temp": temp, "chance": chance, "rain": rain}
                for day, temp, chance, rain in zip(daily["time"], daily["temperature_2m_max"],
                    daily["precipitation_probability_max"], daily["precipitation_sum"])]
        if not days or any(value is None for day in days for value in day.values()):
            return None
        return {"current": {"temperature": current["temperature_2m"], "humidity": current["relative_humidity_2m"],
                            "wind": current["wind_speed_10m"], "time": current["time"]},
                "forecast": days, "source": "https://open-meteo.com/"}
    except (KeyError, TypeError):
        return None


def met_norway_forecast(latitude, longitude):
    payload = fetch_json(MET_FORECAST, lat=round(latitude, 4), lon=round(longitude, 4))
    try:
        series = payload["properties"]["timeseries"]
        days, covered, has_chance = {}, None, False
        for entry in series:
            moment = datetime.fromisoformat(entry["time"].replace("Z", "+00:00"))
            data = entry["data"]
            day = days.setdefault(moment.astimezone(IST).date().isoformat(), {"temp": None, "chance": 0, "rain": 0.0})
            temperature = data["instant"]["details"].get("air_temperature")
            if temperature is not None:
                day["temp"] = temperature if day["temp"] is None else max(day["temp"], temperature)
            window = data.get("next_1_hours") or data.get("next_6_hours")
            hours = 1 if "next_1_hours" in data else 6
            if not window or (covered and moment < covered):
                continue
            details = window.get("details", {})
            day["rain"] += details.get("precipitation_amount", 0) or 0
            if details.get("probability_of_precipitation") is not None:
                has_chance = True
                day["chance"] = max(day["chance"], details["probability_of_precipitation"])
            covered = moment + timedelta(hours=hours)
        first = series[0]
        now = first["data"]["instant"]["details"]
        start = datetime.fromisoformat(first["time"].replace("Z", "+00:00")).astimezone(IST)
        # MET Norway gives no precipitation probability outside some regions; report the amount only.
        forecast = [{"date": date, "temp": round(day["temp"], 1), "chance": round(day["chance"]) if has_chance else None,
                     "rain": round(day["rain"], 1)}
                    for date, day in sorted(days.items()) if day["temp"] is not None][:3]
        if not forecast:
            return None
        return {"current": {"temperature": now["air_temperature"], "humidity": now["relative_humidity"],
                            "wind": round(now["wind_speed"] * 3.6, 1), "time": start.strftime("%Y-%m-%dT%H:%M")},
                "forecast": forecast, "source": "https://www.met.no/en"}
    except (KeyError, TypeError, ValueError, IndexError):
        return None


def forecast_for(latitude, longitude):
    """Return a three-day forecast, trying each free provider and reusing recent results."""
    key = (round(latitude, 2), round(longitude, 2))
    now = time.monotonic()
    with _forecast_lock:
        cached = _forecasts.get(key)
    if cached and now - cached[0] < FORECAST_TTL:
        return cached[1]
    for provider in (open_meteo_forecast, met_norway_forecast):
        result = provider(round(latitude, 3), round(longitude, 3))
        if result:
            with _forecast_lock:
                _forecasts[key] = (now, result)
            return result
    if cached and now - cached[0] < STALE_TTL:
        return cached[1]
    return None


def weather(place, language, tomorrow=False):
    if os.environ.get("FARM_WEATHER", "1") == "0":
        return None
    city, _, region = place.partition(",")
    match = locate(city.strip(), region.strip().casefold(), language)
    if not match:
        return None
    result = forecast_for(match["latitude"], match["longitude"])
    i = int(tomorrow)
    try:
        day = result["forecast"][i]
        return {"place": ", ".join(filter(None, (match["name"], match.get("admin1")))),
                "date": day["date"], "temp": round(day["temp"]),
                "chance": None if day["chance"] is None else int(day["chance"]),
                "rain": round(day["rain"], 1), "source": result["source"]}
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


def weather_summary(place, language, latitude=None, longitude=None):
    if os.environ.get("FARM_WEATHER", "1") == "0":
        return None
    city, _, region = place.partition(",")
    match = locate(city.strip(), region.strip().casefold(), language) if latitude is None else None
    if latitude is None:
        if not match:
            return None
        latitude, longitude = match["latitude"], match["longitude"]
    name = ", ".join(filter(None, (match["name"], match.get("admin1")))) if match else None
    result = forecast_for(latitude, longitude)
    if not result:
        return None
    return {"place": name, "mode": "live", **result}


SAMPLE_PRICES = {
    "rice": 2250, "tomato": 1800, "cotton": 7000, "chilli": 3200, "maize": 2100,
    "wheat": 2400, "groundnut": 5500, "banana": 2000, "onion": 1600, "potato": 1500,
}


def market_quote(crop, district):
    crop = crop.strip().casefold()
    price = market_price(crop, district)
    common = {"crop": crop, "district": district, "unit": "INR/quintal"}
    if price:
        return {**common, **price, "mode": "live", "source": "https://agmarknet.gov.in/"}
    sample = SAMPLE_PRICES.get(crop)
    return {**common, "price": sample, "mode": "sample" if sample else "unavailable",
            "source": "https://www.enam.gov.in/web/"}
