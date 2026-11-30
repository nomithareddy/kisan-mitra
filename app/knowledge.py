"""Versioned, local reference material shared by the deterministic advisor and API."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "knowledge"
LANGUAGES = ("en", "te", "hi")


def load(name):
    return json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8"))


SCHEMES = load("schemes")
CROPS = load("crops")
SCENARIOS = load("scenarios")


def schemes(language):
    index = LANGUAGES.index(language)
    return [
        {**{key: item[key] for key in ("id", "url", "source_year", "reference") if key in item},
         **{key: item[key][index] for key in ("name", "summary", "eligibility", "documents", "apply")}}
        for item in SCHEMES
    ]


def find_scheme(text, language):
    for record, localized in zip(SCHEMES, schemes(language)):
        if any(alias in text for alias in record["aliases"]):
            return localized
    return None
