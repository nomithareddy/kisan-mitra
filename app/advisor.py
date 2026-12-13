"""Conversation state, multilingual intent matching, and guidance selection."""
import re
import unicodedata

from . import content, knowledge, services

CROPS = {
    "rice": ("paddy|rice|dhan|vari", "వరి|వరిలో|వడ్లు", "धान|चावल"),
    "tomato": ("tomato|tomatoes|tamatar", "టమాటా|టమైటా|టొమాటో|టమోట", "टमाटर"),
    "cotton": ("cotton|kapas|patti", "పత్తి", "कपास"),
    "chilli": ("chilli|chili|chillies|mirchi", "మిరప|మిర్చి", "मिर्च"),
    "maize": ("maize|corn|makka", "మొక్కజొన్న", "मक्का"),
    "wheat": ("wheat|gehu", "గోధుమ", "गेहूँ|गेहूं|गेहू"),
    "groundnut": ("groundnut|peanut", "వేరుశనగ", "मूंगफली"),
    "banana": ("banana|kela", "అరటి", "केला"),
    "onion": ("onion|pyaz", "ఉల్లి", "प्याज|प्याज़"),
    "potato": ("potato|aloo", "బంగాళాదుంప", "आलू"),
    "sugarcane": ("sugarcane|sugar cane|ganna", "చెరకు", "गन्ना"),
    "millet": ("millet|bajra|ragi", "సజ్జ|రాగి|జొన్న", "बाजरा|रागी|ज्वार"),
    "chickpea": ("chickpea|chana", "శనగ", "चना"),
    "soybean": ("soybean|soya", "సోయాబీన్", "सोयाबीन"),
    "mustard": ("mustard|sarson", "ఆవాలు", "सरसों"),
    "mango": ("mango|aam", "మామిడి", "आम की"),
}
SYMPTOMS = {
    "spots": ("spot|spots|lesion|lesions|blight|daag|dhabbe|machalu",
              "మచ్చ|పొట్టు|అగ్గి తెగులు|స్పాట్", "धब्ब|धबे|दाग|झुलसा|चित्ती"),
    "pest": ("pest|pests|insect|insects|holes|worms|caterpillar|whiteflies|aphids|keede|purugulu", "పురుగు|పురుగ|తెల్లదోమ|రంధ్ర", "कीड़|कीट|इल्ली|सफेद मक्खी|छेद"),
    "yellow": ("yellow|yellowing|peele|pasupu", "పసుపు|పస్పు|పచ్చగా మారి", "पील"),
    "wilt": ("wilt|wilting|drooping|dying|murjha", "వాడి", "मुरझ"),
    "drying": ("drying|dried up|drying out|sookh", "ఎండిపో|ఎండిపై|ఎండుతున్న", "सूख"),
    "curl": ("curl|curling|curled", "ముడుచు|ముడత", "मुड़|सिकुड़"),
    "rot": ("rot|rotting|mould|mold", "కుళ్ళు|కుళ్లు", "सड़|फफूंद"),
}
INTENTS = {
    "harvest": ("harvest|harvesting|when to pick", "కోత|పంట కోయ", "कटाई|फसल काट"),
    "organic": ("organic|compost|vermicompost", "సేంద్రియ|కంపోస్టు", "जैविक|कम्पोस्ट|कंपोस्ट"),
    "market": ("price|prices|mandi|market rate|sell|bhav|daam", "ధర|మార్కెట్|అమ్మాల", "भाव|मंडी|दाम|बेच"),
    "scheme": ("scheme|pm kisan|pm-kisan|subsidy|yojana", "పథకం|రైతు బంధు|పీఎం కిసాన్|పిఎం కిసాన్", "योजना|पीएम किसान|सब्सिडी|किस्त"),
    "weather": ("weather|forecast|rain tomorrow|rain today|will it rain|mausam|barish", "వాతావరణ|వర్షం పడ|వర్ష సూచన|రేపు వాన|వాన పడ|వర్షం వస్తుందా", "मौसम|बारिश होगी|पूर्वानुमान|बारिश का"),
    "water": ("irrigate|irrigation|watering|water my|water the|when to water|sinchai|paani", "నీరు|నీళ్ళు|నీళ్లు|సాగునీరు|తడి", "सिंचाई|पानी"),
    "soil": ("soil|fertiliser|fertilizer|urea|nutrient|manure|khad|mitti|eruvu", "నేల|మట్టి|ఎరువు|యూరియా|పోషక", "मिट्टी|खाद|उर्वरक|यूरिया|पोषक"),
    "seed": ("seed|seeds|variety|sow|sowing|planting|which crop|what crop|beej|fasal chun", "విత్తన|విత్తే|ఏ పంట వేయ|పంట ఎంపిక|రకం", "बीज|बुवाई|कौन सी फसल|किस्म|बोना"),
    "crop": ("disease|plant problem|sick plant|bad leaves", "తెగులు|ఆకు సమస్య", "बीमारी|रोग|पत्ती में समस्या"),
}
SOIL = {
    "wet": ("waterlogged|standing water|flooded|too wet", "నీరు నిలి|నిల్వ నీరు", "जलभराव|पानी भरा|पानी जमा"),
    "moist": ("moist|damp", "తేమ|తడిగా", "नम|गीली"),
    "dry": ("dry|dry soil", "పొడిగా|పొడి నేల", "सूखी|सूखा|सूखी मिट्टी"),
}
STAGES = {
    "seedling": ("seedling|nursery|sprouting", "నారు|మొలక", "नर्सरी|अंकुर"),
    "flowering": ("flowering|flowers", "పూత|పూలు", "फूल"),
    "fruiting": ("fruiting|fruit set", "కాత|కాయలు", "फल लग|फल आने"),
    "ripening": ("ripening|harvest", "కోత|పండిన", "पकने|कटाई"),
}
DURATION = re.compile(
    r"(?:\d{1,3}|one|two|three|four|five|six|seven|ten|a few|a|एक|दो|तीन|चार|पाँच|कुछ|ఒక|రెండు|మూడు|నాలుగు|ఐదు|కొన్ని)"
    r"\s*(?:days?|weeks?|months?|दिनों?|हफ़्ते|हफ्ते|सप्ताह|महीने|రోజులు|రోజుల|రోజు|వారాలు|వారాల|నెలలు|నెలల)"
    r"|yesterday|today|last week|कल से|आज से|पिछले हफ्ते|నిన్నటి నుంచి|ఈ రోజు|గత వారం",
    re.I,
)
FREQUENCY = re.compile(
    r"daily|twice a week|every \d+ days?|once a week|रोज़|रोज|हर \d+ दिन|हफ्ते में|ప్రతి రోజు|రోజూ|వారానికి"
)
LOCATION = re.compile(
    r"\b(?:in|near|location is|district is) ([\w ,.-]{2,90})[?!।]?$"
    r"|([\w\u0900-\u097f\u0c00-\u0c7f ,.-]{2,90})\s+(?:में|ज़िले में|లో)$"
)
FARM_LOCATION = re.compile(
    r"\b(?:my farm is (?:in|near)|i farm (?:in|near)|i am from|location is|district is)\s+(.{2,90})$"
    r"|(?:मेरा खेत|मेरा गाँव|నా పొలం|మా ఊరు)\s+(.{2,90})$"
)
NEGATIVE = re.compile(r"\b(?:no|not|without)\b|नहीं|नही|లేదు|లేవు|కాదు")
# Recorded Telugu speech can distort both words in the borrowed phrase “brown spots”.
TELUGU_BROWN_SPOTS = re.compile(r"బ్ర(?:్ర)?[ోౌ](?:న్|ం)(?:స్)?\s*(?:స్పర్(?:ట్|స్)|పోట్స్)")


def contains(text, aliases):
    latin, telugu, hindi = aliases
    return (bool(re.search(rf"(?<!\w)(?:{latin})(?!\w)", text))
            or any(value in text for value in telugu.split("|"))
            or any(value in text for value in hindi.split("|")))


def matches(text, choices):
    return [key for key, aliases in choices.items() if contains(text, aliases)]


def clean(text):
    normalized = unicodedata.normalize("NFC", text).casefold().strip().rstrip(".?!।")
    return TELUGU_BROWN_SPOTS.sub("బ్రౌన్ స్పాట్స్", normalized)


def reply(language, key, kind="guidance", links=(), **values):
    return {"text": content.say(key, language, **values), "kind": kind,
            "links": [{"url": url, "label": label} for url, label in links]}


def extract(state, text, original, pending, intent, symptoms, topic=None):
    # Telugu uses the word for wheat as part of the phrase for the colour brown.
    crop_text = re.sub(r"గ[ోొ]ధుమ\s*రంగు", " ", text)
    found_crops = matches(crop_text, CROPS)
    if found_crops:
        crop = found_crops[0]
        if state.get("crop") and state["crop"] != crop and intent != "market":
            for field in ("symptoms", "reported_symptoms", "duration", "growth_stage", "fertilization",
                          "reason", "requested_duration", "pesticide", "visual"):
                state.pop(field, None)
        if intent != "market":
            state["crop"] = crop
    elif pending == "crop" and text and len(text.split()) <= 4 and not symptoms and not NEGATIVE.search(text):
        state["crop"] = original.strip()[:48].rstrip(".?!।")
    if symptoms:
        state["symptoms"] = list(dict.fromkeys([*state.get("symptoms", []), *symptoms]))
        state["reason"] = original[:200]
    if pending == "symptoms" and text and not symptoms:
        state["reported_symptoms"] = original[:200]
    duration = DURATION.search(text)
    if duration and not intent in {"water", "weather", "market"}:
        state["duration"] = duration[0]
    elif pending == "duration" and text:
        state["duration"] = original[:100]
    for field, choices in (("growth_stage", STAGES), ("soil", SOIL)):
        found = matches(text, choices)
        if found:
            state[field] = found[0]
    frequency = FREQUENCY.search(text)
    if frequency:
        state["irrigation_frequency"] = frequency[0]
    if any(phrase in text for phrase in ("rained", "rain yesterday", "बारिश हुई", "వర్షం పడింది", "వాన పడింది")):
        state["recent_rainfall"] = original[:150]
    if intent == "soil" and any(word in text for word in (
        "applied", "added", "used", "डाली", "डाला", "దాణా", "వేశాను", "వేశాం"
    )):
        state["fertilization"] = original[:150]
    if any(term in text for term in ("sprayed", "pesticide used", "कीटनाशक डाला", "छिड़काव किया", "పిచికారీ చేశ", "మందు వేశ")):
        state["pesticide"] = original[:150]
    if len(text) > 1:
        known = next((place for place in services.PLACES if place in text), None)
        location = FARM_LOCATION.search(text)
        if not location and (topic or intent) in {"weather", "market"}:
            location = LOCATION.search(text)
        if location:
            place = re.sub(r"\s+(?:today|tomorrow|ఈ రోజు|రేపు|आज|कल)$", "", location[1] or location[2])
            place = place.strip()
            if place not in {"my district", "my village", "my area", "our village", "my location"}:
                state["location"] = place[:90]
        elif known:
            state["location"] = known
        elif pending == "location" and not intent and len(text.split()) <= 9 and not NEGATIVE.search(text):
            state["location"] = original.strip().rstrip(".?!।")[:90]
    return found_crops


def advise(previous, original, language, evidence=None, topic=None):
    state = previous.copy()
    text = clean(original)
    pending = state.pop("pending", None)
    spoken_symptoms = [
        symptom for symptom in matches(text, SYMPTOMS)
        if any(contains(clause, SYMPTOMS[symptom]) and not NEGATIVE.search(clause)
               for clause in re.split(r"[,;.!?।]|\bbut\b|लेकिन|కానీ", text))
    ]
    scheme = knowledge.find_scheme(text, language)
    raw_intents = matches(text, INTENTS)
    intent = "scheme" if scheme else raw_intents[0] if raw_intents else None
    crops = extract(state, text, original, pending, intent, spoken_symptoms, topic)
    if evidence:
        state["visual"] = evidence

    def ask(field, key, **options):
        state["pending"] = field
        return reply(language, key, "followup", **options), state

    if topic:
        intent = topic
    elif pending == "soil" and intent == "soil" and matches(text, SOIL):
        intent = "water"
    elif spoken_symptoms and intent not in {"market", "weather", "scheme"}:
        intent = "crop"
    elif not intent and (pending or not text or not crops):
        intent = state.get("intent")
    elif not intent and crops:
        intent = "crop"
    if evidence and not text:
        intent = "crop"
    state["intent"] = intent

    if intent == "weather":
        state["forecast_tomorrow"] = bool(
            any(word in text for word in ("tomorrow", "రేపు", "आने वाले कल", "कल")) or
            pending == "location" and state.get("forecast_tomorrow")
        )
        if not state.get("location"):
            return ask("location", "place_question")
        forecast = services.weather(state["location"], language, state["forecast_tomorrow"])
        links = [(content.WEATHER, "Open-Meteo")]
        if not forecast:
            return ask("location", "weather_unavailable", links=links)
        if "met.no" in forecast.get("source", ""):
            links = [(forecast["source"], "MET Norway")]
        chance = forecast["chance"]
        tip = "rain_tip" if (chance or 0) >= 50 or forecast["rain"] >= 2 else "dry_tip"
        key = "weather" if chance is not None else "weather_amount"
        return reply(language, key, links=links, tip=content.say(tip, language), **forecast), state

    if intent == "market":
        market_crop = (crops[0] if crops else state.get("market_crop")) or state.get("crop")
        if not market_crop:
            return ask("market_crop", "market_crop")
        state["market_crop"] = market_crop
        if not state.get("location"):
            return ask("location", "place_question", links=[(content.MARKET, "e-NAM")])
        price = services.market_quote(market_crop, state["location"])
        if price["mode"] == "live":
            names = CROPS.get(market_crop, (market_crop,) * 3)
            display = names[content.LANGS.index(language)].split("|")[0]
            return reply(language, "price", links=[("https://agmarknet.gov.in/", "AGMARKNET")],
                         crop=display, **{key: price[key] for key in ("market", "date", "price")}), state
        if price["mode"] == "sample":
            return reply(language, "sample_price", links=[(content.MARKET, "e-NAM")], price=price["price"]), state
        return reply(language, "market", links=[(content.MARKET, "e-NAM")]), state

    if intent == "scheme":
        if scheme:
            return {"kind": "guidance", "text": " ".join(scheme[key] for key in
                    ("name", "summary", "eligibility", "documents", "apply")),
                    "links": [{"url": scheme["url"], "label": scheme["name"]}]}, state
        return reply(language, "scheme_overview", links=[(item["url"], item["name"])
                     for item in knowledge.schemes(language)]), state
    if intent == "water":
        if not state.get("soil"):
            return ask("soil", "soil_question")
        return reply(language, f"water_{state['soil']}"), state
    if intent in {"seed", "soil", "harvest", "organic"}:
        return reply(language, intent), state
    if intent != "crop":
        state["intent"] = "crop"
        return ask("crop", "unknown")

    crop = state.get("crop")
    if not crop:
        result, state = ask("crop", "crop_question")
    elif not state.get("symptoms") and not (state.get("visual") or state.get("reported_symptoms")):
        question = "tomato_symptom_question" if crop == "tomato" else "symptom_question"
        result, state = ask("symptoms", question)
    elif pending not in {"crop", "symptoms"} and not (state.get("duration") or state.get("requested_duration")):
        state["requested_duration"] = True
        result, state = ask("duration", "duration_question")
    else:
        symptoms = state.get("symptoms", [])
        key, links = "general_crop", []
        if "spots" in symptoms and crop == "rice":
            key, links = "rice_spots", [(content.RICE, "TNAU Agritech")]
        elif "spots" in symptoms and crop == "tomato":
            key, links = "tomato_spots", [(knowledge.CROPS["tomato"]["source"], "TNAU Agritech")]
        elif crop == "tomato" and {"yellow", "drying"}.issubset(symptoms):
            key = "tomato_yellow_drying"
        elif "pest" in symptoms or "curl" in symptoms:
            key = "pest"
        elif "wilt" in symptoms or "drying" in symptoms:
            key = "wilt"
        elif "yellow" in symptoms:
            key = "yellow"
        result = reply(language, key, links=links)
    if result["kind"] == "guidance" and crop in knowledge.CROPS and not result["links"]:
        source = knowledge.CROPS[crop]["source"]
        label = "TNAU Agritech" if "tnau.ac.in" in source else "ICAR" if "ccari.res.in" in source else "NIPHM"
        result["links"] = [{"url": source, "label": label}]
    visual = evidence or (state.get("visual") if result["kind"] == "guidance" else None)
    if visual:
        key = "visual_unclear" if visual["unclear"] else "visual_colour"
        result["text"] += "\n\n" + content.say(key, language, count=visual["count"], pct=visual["pct"])
    return result, state
