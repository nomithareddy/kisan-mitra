"""Interpret spoken farm transactions and validate confirmed records."""
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field

from .advisor import matches
from .farm_profile import NUMBERS, PROFILE_CROPS, ProfileModel, normalized

MAX_PAISE = 1_000_000_000
INR = r"(?:₹|rs\.?|inr|rupees?|రూపాయ[\w\u0c00-\u0c7f]*|రూపల[\w\u0c00-\u0c7f]*|रुपय[\w\u0900-\u097f]*|रुपए|रुपये)"
DIGITS = r"\d+(?:,\d+)*(?:\.\d+)?"
EDGE = r"[\w\u0900-\u097f\u0c00-\u0c7f]"
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
KINDS = {
    "sale": ("sold|sell|sale|sales|earned|income|received|revenue", "అమ్మా|అమ్మిన|అమ్మకం|అమ్మకాలు|వచ్చాయి|ఆదాయం", "बेच|बिक्री|कमाए|कमाई|आमदनी|मिले"),
    "wage": ("wages?|labou?r|workers?|mazdoori|kooli", "కూలి|కూలీల|జీతం", "मज़दूरी|मजदूरी|मज़दूर|मजदूर"),
    "expense": ("spent|spend|paid|expense|expenses|cost|bought|purchased|kharcha", "ఖర్చు|కొన్నా|చెల్లించా|ఇచ్చాను", "खर्च|ख़र्च|खरीद|ख़रीद|दिए|दिये|भुगतान"),
}
ITEMS = {
    "seed": ("seeds?|beej", "విత్తన", "बीज"),
    "fertilizer": ("fertiliz(?:er|ers)|fertilis(?:er|ers)|manure", "ఎరువు|ఎరువుల", "खाद|उर्वरक"),
    "fuel": ("fuel|diesel|petrol", "డీజిల్|ఇంధనం", "डीज़ल|डीजल|ईंधन"),
    "rent": ("rent|rental|tractor", "అద్దె|ట్రాక్టర్", "किराया|किराये|ट्रैक्टर"),
}
SUMMARY = re.compile(
    r"how much|show (?:my |the )?(?:records|totals|sales|expenses|balance)|what(?:'s| is) my|"
    r"^profit$|^balance$|^total$|^summary$|లాభం|ఎంత (?:వచ్చ|ఖర్చు|మిగిలి)|లెక్కలు చూప|మొత్తం చెప్ప|"
    r"कितना|कितनी|मुनाफ़ा|मुनाफा|हिसाब दिखा|खर्च बताओ|कमाई बताओ"
)
UNIT_PRICE = re.compile(r"\b(?:each|per (?:day|kg|kilo|acre|worker|bag)|apiece)\b|చొప్పున|ఒక్కొక్కరికి|प्रति |हर एक|के हिसाब से")
OTHER_CURRENCY = re.compile(r"[$€£]|\b(?:usd|eur|gbp|dollars?|euros?|pounds?)\b|డాలర్|डॉलर")
NEGATIVE = re.compile(r"(?:^|\s)[−-]\s*\d|\bnegative\b|\bminus\b|మైనస్|माइनस")
QUANTITY = re.compile(r"^\s*(?:bags?|kg\b|kilos?|kilograms?|quintals?|workers?|people|"
                      r"ఎకర|కిలో|బస్తా|మంది|एकड़|किलो|क्विंटल|बोरी|मज़दूर|मजदूर)")
FIELD_SPLIT = re.compile(r"[,;।\n]+|\s+(?:and|మరియు|తో పాటు|और|तथा)\s+")
YESTERDAY = re.compile(r"\byesterday\b|నిన్న|बीते कल|कल\b")
TODAY = re.compile(r"\btoday\b|ఈ రోజు|ఈరోజు|आज")
FUTURE = re.compile(r"\btomorrow\b|\bnext week\b|\bwill (?:pay|buy|sell)\b|రేపు|आने वाले कल|अगले हफ्ते")
UNSPECIFIED_PAST = re.compile(r"\b(?:last (?:week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|days ago)\b|గత వారం|पिछले हफ्ते")
WORDS = {
    **{word: value for word, value in NUMBERS.items() if isinstance(value, int) and " " not in word},
    "a": 1, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
    "పదకొండు": 11, "పన్నెండు": 12, "పదిహేను": 15, "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40, "యాభై": 50,
    "ग्यारह": 11, "बारह": 12, "पंद्रह": 15, "बीस": 20, "तीस": 30, "चालीस": 40,
    "पचास": 50, "सौ": 100,
}
SCALES = {
    "hundred": 100, "hundreds": 100, "వంద": 100, "వందలు": 100, "వందల": 100, "సౌ": 100, "सौ": 100,
    "thousand": 1000, "thousands": 1000, "వెయ్యి": 1000, "వేయి": 1000, "వేలు": 1000, "వేల": 1000,
    "హజార్": 1000, "हज़ार": 1000, "हजार": 1000,
    "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "లక్ష": 100_000, "లక్షలు": 100_000,
    "లక్షల": 100_000, "लाख": 100_000,
}
RECORDED_VARIANTS = {
    "वरिकी": "వరికి", "పన్నేండు": "పన్నెండు", "రొపాయ": "రూపాయ", "కోలి": "కూలి",
}
COUNT_REQUIRED = {"hundreds", "thousands", "lakhs", "వందలు", "వందల", "వేలు", "వేల", "లక్షలు", "లక్షల"}
NUMBER = rf"(?:{DIGITS}|{'|'.join(re.escape(word) for word in sorted(WORDS.keys() | SCALES.keys(), key=len, reverse=True))})"
NUMBER_SPAN = re.compile(rf"(?<!{EDGE})(?<!\.){NUMBER}(?:(?:[ -]+(?:and +)?){NUMBER})*(?!{EDGE}|[.,]\d)")
CURRENCY_BEFORE = re.compile(rf"{INR}\s*$")
CURRENCY_AFTER = re.compile(rf"^\s*{INR}(?!{EDGE})")


def farm_date():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


class RecordDraft(ProfileModel):
    kind: Literal["sale", "wage", "expense"] | None = None
    amount_paise: int | None = Field(None, strict=True, gt=0, le=MAX_PAISE)
    crop: str | None = Field(None, max_length=32)
    field: str = Field("", max_length=80)
    item: Literal["seed", "fertilizer", "fuel", "rent"] | None = None
    occurred: date | None = None


class RecordSpeech(ProfileModel):
    text: str = Field(min_length=1, max_length=360)
    draft: RecordDraft = Field(default_factory=RecordDraft)


class RecordEntry(RecordDraft):
    id: str = Field(pattern=r"^[a-zA-Z0-9-]{8,48}$")
    occurred: date
    kind: Literal["sale", "wage", "expense"]
    amount_paise: int = Field(strict=True, gt=0, le=MAX_PAISE)


def number_value(phrase):
    group = total = Decimal(0)
    previous = None
    last_scale = 1_000_000
    for word in re.split(r"[ -]+", phrase):
        if word == "and":
            continue
        if word in SCALES:
            scale = SCALES[word]
            if not group and word in COUNT_REQUIRED:
                return None
            if scale == 100 and group < 100:
                group = (group or 1) * scale
            elif 100 < scale < last_scale:
                total += (group or 1) * scale
                group, last_scale = Decimal(0), scale
            else:
                return None
            previous = None
            continue
        if word in WORDS:
            number = Decimal(WORDS[word])
        else:
            if "," in word and not re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?", word):
                return None
            number = Decimal(word.replace(",", ""))
        if previous is not None and not (20 <= previous <= 90 and previous % 10 == 0 and 0 < number < 10):
            return None
        group += number
        previous = number
    amount = (total + group) * 100
    return int(amount) if 0 < amount <= MAX_PAISE and amount == amount.to_integral_value() else None


def amount_from(text):
    text = DATE.sub(" ", text)
    if OTHER_CURRENCY.search(text):
        return None, True
    spans = [span for span in NUMBER_SPAN.finditer(text)
             if span[0] != "a" and not QUANTITY.search(text[span.end():])]
    if not spans:
        return None, False
    if UNIT_PRICE.search(text) or NEGATIVE.search(text) or len(spans) != 1:
        return None, True
    span = spans[0]
    amount = number_value(span[0])
    marked = CURRENCY_BEFORE.search(text[:span.start()]) or CURRENCY_AFTER.search(text[span.end():])
    return amount, bool(marked)


def field_from(text, profile):
    fields = FIELD_SPLIT.split((profile or {}).get("fields", ""))
    named = [field.strip()[:80] for field in fields if field.strip() and normalized(field) in text]
    if len(named) > 1:
        raise ValueError("recordScope")
    return named[0] if named else ""


def entry_date(text, today):
    explicit = DATE.findall(text)
    if len(explicit) > 1 or FUTURE.search(text) or (not explicit and UNSPECIFIED_PAST.search(text)):
        raise ValueError("recordDate")
    try:
        when = date.fromisoformat(explicit[0]) if explicit else today - timedelta(days=bool(YESTERDAY.search(text)))
    except ValueError:
        raise ValueError("recordDate") from None
    if not date(2000, 1, 1) <= when <= today:
        raise ValueError("recordDate")
    return when


def interpret_record(original, draft, profile=None, today=None):
    today = today or farm_date()
    text = normalized(original)
    for misheard, spelling in RECORDED_VARIANTS.items():
        text = text.replace(misheard, spelling)
    crops = matches(text, PROFILE_CROPS)
    if len(crops) > 1:
        raise ValueError("recordScope")
    crop = next(iter(crops), None)
    field = field_from(text, profile)
    if SUMMARY.search(text):
        return {"intent": "summary", "crop": crop, "field": field}

    kinds = matches(text, KINDS)
    if "sale" in kinds and len(kinds) > 1:
        raise ValueError("recordKind")
    kind = kinds[0] if kinds else draft.kind
    item = next(iter(matches(text, ITEMS)), draft.item)
    amount, marked = amount_from(text)
    if amount is None and marked:
        raise ValueError("recordAmount")
    if amount and not (kind or marked or draft.amount_paise or re.fullmatch(NUMBER_SPAN, text)):
        amount = None
    if not (kind or amount):
        return {"intent": "help"}

    profile_crops = {
        planting["crop"] for planting in (profile or {}).get("plantings", [])
        if planting.get("crop") in PROFILE_CROPS
    }
    default_crop = next(iter(profile_crops)) if len(profile_crops) == 1 else None
    when = entry_date(text, today) if (DATE.search(text) or YESTERDAY.search(text) or TODAY.search(text)
                                       or FUTURE.search(text) or UNSPECIFIED_PAST.search(text)
                                       or not draft.occurred) else draft.occurred
    next_draft = RecordDraft(
        kind=kind, amount_paise=amount or draft.amount_paise, crop=crop or draft.crop or default_crop,
        field=field or draft.field, occurred=when, item=item if kind == "expense" else None,
    )
    missing = "recordKind" if not kind else "recordAmount" if next_draft.amount_paise is None else None
    return {"intent": "draft", "draft": next_draft.model_dump(mode="json"), "missing": missing}
