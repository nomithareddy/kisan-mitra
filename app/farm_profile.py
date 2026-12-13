"""Farm records assembled from confirmed onboarding answers."""
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .advisor import CROPS, matches


class ProfileModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Planting(ProfileModel):
    crop: str | None = Field(None, max_length=32)
    detail: str = Field(min_length=1, max_length=240)
    acres: float | None = Field(None, gt=0, le=100_000)


class FarmProfile(ProfileModel):
    language: Literal["en", "te", "hi"]
    name: str = Field("", max_length=80)
    acres: float | None = Field(None, gt=0, le=100_000)
    fields: str = Field("", max_length=240)
    plantings: list[Planting] = Field(default_factory=list, max_length=12)
    boundaries: list[Planting] = Field(default_factory=list, max_length=12)

    @field_validator("boundaries")
    @classmethod
    def boundary_without_area(cls, plantings):
        if any(planting.acres is not None for planting in plantings):
            raise ValueError("Boundary plantings do not have a block area")
        return plantings


class ProfileUpdate(ProfileModel):
    revision: int = Field(ge=0, le=2**63 - 2)
    profile: FarmProfile


class SpokenAnswer(ProfileModel):
    field: Literal["name", "acres", "fields", "plantings", "boundaries"]
    text: str = Field(min_length=1, max_length=360)


PROFILE_CROPS = {
    **CROPS,
    "mango": ("mango|mangoes|mangos|aam", "మామిడి|మామడి", "आम|मामिड|मामड|मामड़"),
    "coconut": ("coconut|coconuts|nariyal|kobbari", "కొబ్బరి|కోబ్బరి", "नारियल|कोब्बर|कोबर"),
    "guava": ("guava|guavas|amrood|jama", "జామ", "अमरूद"),
}

NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "half": .5, "quarter": .25,
    "one and a half": 1.5, "two and a half": 2.5,
    "ఒక": 1, "ఒక్క": 1, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5,
    "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "అర": .5,
    "పావు": .25, "సగం": .5, "ఒకటిన్నర": 1.5, "రెండున్నర": 2.5, "మూడున్నర": 3.5,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6,
    "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "आधा": .5, "आधे": .5, "अर": .5,
    "डेढ़": 1.5, "डेढ": 1.5, "ढाई": 2.5, "साढ़े तीन": 3.5,
}
QUANTITY = r"\d+(?:\.\d+)?(?:\s+and\s+a\s+half)?|" + "|".join(
    re.escape(word) for word in sorted(NUMBERS, key=len, reverse=True)
)
ACRES = re.compile(
    rf"(?<!\w)(?P<number>{QUANTITY})\s*(?:[-–]\s*|an?\s+)?"
    r"(?:acres?\b|[ఎఏ]క్?క?ర[\u0c00-\u0c7f]*|एकड[़]?|एकर(?:ाल[ुो]?)?)"
)
NEGATIVE_AREA = re.compile(r"(?:^|[\s:])-\s*\d|\bnegative\b|మైనస్|माइनस", re.I)
NAME_PREFIX = re.compile(
    r"^(?:my name is|my name’s|call me|i am|i'm|నా పేరు|నన్ను|मेरा नाम|मुझे)\s+",
    re.I,
)
NAME_SUFFIX = re.compile(r"\s+(?:అని పిలవండి|అంటారు|है|कहें|कहिए)$")
PLANTING_PARTS = re.compile(r"[,;।\n]+|\s+(?:and|మరియు|తో పాటు|ఇంకా|और|तथा)\s+", re.I)
BOUNDARY = re.compile(r"\b(?:borders?|boundar(?:y|ies)|perimeter|bunds?)\b|గట్ల|గట్టు|చుట్టూ|సరిహద్దు|मेड़|मेड़|किनार|सीमा", re.I)
EMPTY_ANSWER = {"no", "none", "nothing", "skip", "లేదు", "లేవు", "దాటవేయండి", "नहीं", "कोई नहीं", "छोड़ें"}
PLANTING_TRANSCRIPT = {
    "أرَ ఎకర": "అర ఎకర", "ఎకరన్లో": "ఎకరంలో", "పులం గట్ల": "పొలం గట్ల", "కొర్బరి": "కొబ్బరి",
}


def normalized(text):
    return unicodedata.normalize("NFC", text).casefold().strip().rstrip(".?!।")


def acres_from(text, *, require_unit=False):
    text = normalized(text)
    if NEGATIVE_AREA.search(text):
        return None
    values = [item["number"] for item in ACRES.finditer(text)]
    if not values and not require_unit and re.fullmatch(QUANTITY, text):
        values = [text]
    if len(values) != 1:
        return None
    number = values[0]
    if number in NUMBERS:
        value = NUMBERS[number]
    elif number.endswith(" and a half"):
        value = float(number.removesuffix(" and a half")) + .5
    else:
        value = float(number)
    return value if 0 < value <= 100_000 else None


def planting_details(text, *, boundary=False):
    for variant, spelling in PLANTING_TRANSCRIPT.items():
        text = text.replace(variant, spelling)
    plots, boundaries = [], []
    for chunk in PLANTING_PARTS.split(text):
        chunk = chunk.strip(" .?!।")
        if not chunk or normalized(chunk) in EMPTY_ANSWER:
            continue
        crops = matches(normalized(chunk), PROFILE_CROPS)
        on_boundary = boundary or bool(BOUNDARY.search(chunk))
        # A distance or plot size mentioned with boundary trees is not a planted area.
        acres = acres_from(chunk, require_unit=True) if not on_boundary and len(crops) == 1 else None
        entries = boundaries if on_boundary else plots
        for crop in crops or [None]:
            entries.append(Planting(crop=crop, detail=chunk[:240], acres=acres).model_dump())
    return {"plantings": plots[:12], "boundaries": boundaries[:12]}


def parse_answer(field, text):
    text = " ".join(text.split()).strip(" .?!।")
    if not text:
        raise ValueError("invalid")
    if normalized(text) in EMPTY_ANSWER:
        return {field: {"acres": None, "plantings": [], "boundaries": []}.get(field, "")}
    if field == "acres":
        value = acres_from(text)
        if value is None:
            raise ValueError("profileAcres")
        return {field: value}
    if field == "name":
        value = NAME_SUFFIX.sub("", NAME_PREFIX.sub("", text)).strip()
        if len(value) > 80 or len(value.split()) > 8 or not any(char.isalpha() for char in value):
            raise ValueError("profileName")
        return {field: value}
    if field == "fields":
        return {field: text[:240]}
    records = planting_details(text, boundary=field == "boundaries")
    if field == "boundaries":
        return {field: records[field]}
    return records if records["boundaries"] else {field: records[field]}


def crop_question(profile, language):
    if not profile:
        return None
    crops = dict.fromkeys(
        planting.get("crop") for field in ("plantings", "boundaries") for planting in profile.get(field, [])
        if planting.get("crop") in PROFILE_CROPS
    )
    if not 1 <= len(crops) <= 5:
        return None
    index = {"en": 0, "te": 1, "hi": 2}[language]
    names = ", ".join(PROFILE_CROPS[crop][index].split("|")[0] for crop in crops)
    return {
        "en": f"Your farm profile lists {names}. Which crop is affected?",
        "te": f"మీ పొలం వివరాల్లో {names} ఉన్నాయి. ఏ పంటకు సమస్య వచ్చింది?",
        "hi": f"आपके खेत के विवरण में {names} दर्ज हैं। किस फसल में समस्या है?",
    }[language]
