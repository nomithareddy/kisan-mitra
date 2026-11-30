"""Structured and localized guidance derived from reported field observations."""
from . import content, knowledge

CHECKS = {
    "rice": ("Compare the shape of spots across several leaves and check where affected patches appear.",
             "కొన్ని ఆకులపై మచ్చల ఆకారాన్ని, పొలంలో సమస్య ఉన్న చోట్లను పోల్చండి.",
             "कई पत्तों के धब्बों का आकार और खेत में उनका फैलाव देखें।"),
    "wheat": ("Check whether raised reddish spots rub off onto your fingers.",
              "ఎర్రటి మచ్చలను మెల్లగా తాకితే రంగు వేలికి అంటుతుందో చూడండి.",
              "देखें कि उभरे लाल धब्बों का रंग उँगली पर लगता है या नहीं।"),
    "tomato": ("Compare older and newer leaves, look underneath them, and feel the soil near the roots.",
               "పాత, కొత్త ఆకులను పోల్చండి. వాటి కింది వైపు, వేర్ల దగ్గర మట్టి తేమ చూడండి.",
               "पुरानी और नई पत्तियाँ मिलाएँ। उनके नीचे और जड़ों के पास मिट्टी की नमी देखें।"),
    "cotton": ("Look under young leaves for insects or stickiness and check buds and bolls for damage.",
               "లేత ఆకుల కింద పురుగులు లేదా జిగురు, మొగ్గలు, కాయలపై నష్టం చూడండి.",
               "कोमल पत्तियों के नीचे कीड़े या चिपचिपाहट और कलियों व बोंडों में नुकसान देखें।"),
    "chilli": ("Look for scarring or tiny insects on curled young leaves and compare nearby plants.",
               "ముడుచుకున్న లేత ఆకులపై గీతలు, చిన్న పురుగులు చూసి పక్క మొక్కలతో పోల్చండి.",
               "मुड़ी कोमल पत्तियों पर खरोंच या छोटे कीड़े देखें और आसपास के पौधों से तुलना करें।"),
    "groundnut": ("Compare younger and older leaves and check whether yellow plants sit in wet patches.",
                   "లేత, పాత ఆకులు పోల్చి పసుపెక్కిన మొక్కలు తడి ప్రాంతాల్లో ఉన్నాయేమో చూడండి.",
                   "नई और पुरानी पत्तियों की तुलना करें और देखें कि पीले पौधे गीले हिस्सों में हैं या नहीं।"),
    "maize": ("Inspect the base of wilted stalks and look for fresh feeding damage inside the leaf whorl.",
              "వాడిన మొక్క కాండం అడుగు భాగాన్ని, మధ్య ఆకుల్లో పురుగులు తిన్న గుర్తులను చూడండి.",
              "मुरझाए तनों का आधार देखें और बीच की मुड़ी पत्तियों में खाने के ताज़ा निशान खोजें।"),
    "sugarcane": ("Check whether centre shoots are drying and whether damage clusters in wet areas.",
                  "మధ్య చిగుళ్లు ఎండుతున్నాయా, తడి చోట్ల నష్టం ఎక్కువగా ఉందా చూడండి.",
                  "देखें कि बीच की कोपलें सूख रही हैं या गीले हिस्सों में नुकसान ज़्यादा है।"),
    "onion": ("Look between young leaves for tiny insects or silvery streaks.",
              "లేత ఆకుల మధ్య చిన్న పురుగులు లేదా వెండి రంగు గీతలు చూడండి.",
              "कोमल पत्तियों के बीच छोटे कीड़े या चाँदी जैसी लकीरें देखें।"),
    "potato": ("Look for wet-looking edges on leaf spots and check how fast they are spreading.",
               "ఆకు మచ్చల అంచులు తడిగా కనిపిస్తున్నాయా, మచ్చలు ఎంత వేగంగా వ్యాపిస్తున్నాయో చూడండి.",
               "धब्बों के किनारे गीले जैसे हैं या नहीं और वे कितनी तेज़ी से फैल रहे हैं, देखें।"),
}
POSSIBILITIES = {
    "rice": ("Rice blast, brown spot or stress", "అగ్గి తెగులు, గోధుమ మచ్చ తెగులు లేదా మొక్కపై ఒత్తిడి", "धान का ब्लास्ट, भूरा धब्बा या तनाव"),
    "tomato": ("Root stress, nutrient imbalance, leaf disease or insects", "వేర్ల సమస్య, పోషకాల లోపం, ఆకు తెగులు లేదా పురుగులు", "जड़ों का तनाव, पोषण असंतुलन, पत्ती रोग या कीड़े"),
    "cotton": ("Sap-sucking insects, boll damage or moisture stress", "రసం పీల్చే పురుగులు, కాయ నష్టం లేదా తేమ సమస్య", "रस चूसने वाले कीट, बोंड का नुकसान या नमी का तनाव"),
    "chilli": ("Thrips, mites, leaf-curl disease or moisture stress", "తామర పురుగులు, నల్లులు, ఆకు ముడత తెగులు లేదా తేమ సమస్య", "थ्रिप्स, माइट, पत्ती मुड़ने का रोग या नमी का तनाव"),
    "groundnut": ("Leaf spot, root stress or nutrient imbalance", "ఆకు మచ్చ, వేర్ల ఒత్తిడి లేదా పోషకాల అసమతుల్యత", "पत्ती धब्बा, जड़ों का तनाव या पोषक तत्वों का असंतुलन"),
    "maize": ("Root stress, stalk rot or feeding damage", "వేర్ల ఒత్తిడి, కాండం కుళ్లు లేదా పురుగుల నష్టం", "जड़ों का तनाव, तना सड़न या कीट का नुकसान"),
    "wheat": ("Rust, leaf disease or moisture stress", "తుప్పు తెగులు, ఆకు తెగులు లేదా తేమ సమస్య", "रतुआ, पत्ती रोग या नमी का तनाव"),
    "sugarcane": ("Shoot borers, stem disease or poor drainage", "కాండం తొలిచే పురుగులు, కాండం తెగులు లేదా నీరు నిలవడం", "तना छेदक, तने का रोग या खराब जल निकासी"),
    "onion": ("Thrips, leaf disease or excess moisture", "తామర పురుగులు, ఆకు తెగులు లేదా ఎక్కువ తేమ", "थ्रिप्स, पत्ती रोग या ज़्यादा नमी"),
    "potato": ("Leaf blight or moisture-related stress", "ఆకు మాడు తెగులు లేదా తేమ సమస్య", "पत्ती झुलसा या नमी का तनाव"),
}
PREVENT = ("Scout affected and healthy areas regularly and record changes.",
           "సమస్య ఉన్న, ఆరోగ్యమైన ప్రాంతాలను తరచుగా చూసి మార్పులను గుర్తుంచుకోండి.",
           "प्रभावित और स्वस्थ हिस्सों का नियमित निरीक्षण करें और बदलाव दर्ज करें।")


def annotate(answer, context, language):
    """Include the case evidence and the limits of a keyless assessment."""
    index = content.LANGS.index(language)
    crop, visual = context.get("crop"), context.get("visual")
    check = CHECKS[crop][index] if crop in CHECKS else None
    known_cases = context.get("symptoms") or context.get("reported_symptoms")
    safety = content.say("visual_safety" if visual else "general_safety", language)
    guidance = answer["kind"] == "guidance"
    if not visual and (not guidance or context.get("intent") != "crop"):
        return None
    if guidance:
        if check:
            answer["text"] += f"\n\n{check}"
        answer["text"] += f"\n\n{safety}"
    values = {
        "scope": "colour-and-context" if visual else "reported-symptoms",
        "confidence": "limited",
        "crop": crop,
        "symptoms": context.get("symptoms", []),
        "reported_symptoms": context.get("reason") or context.get("reported_symptoms"),
        "missing": context.get("pending"),
        "severity": None,
        "observations": [],
        "possibilities": [POSSIBILITIES[crop][index]] if guidance and known_cases and crop in POSSIBILITIES else [],
        "next_steps": [check] if check and guidance else [],
        "prevention": [PREVENT[index]] if guidance else [],
        "safety": safety,
        "knowledge_source": knowledge.CROPS.get(crop, {}).get("source"),
    }
    if visual:
        key = "visual_unclear" if visual["unclear"] else "visual_colour"
        observation = content.say(key, language, count=visual["count"], pct=visual["pct"])
        values.update(frames=visual["count"], yellow_brown_pct=None if visual["unclear"] else visual["pct"],
                      observations=[observation])
        if answer["kind"] == "followup":
            answer["text"] += f"\n\n{safety}"
    return values
