export const labels = {
  en: {
    nav: "Navigation", home: "Home", doctor: "Crop Doctor", ask: "Ask Mitra", history: "History",
    settings: "Settings", weather: "Farm weather", location: "Town or district", lookup: "Check weather",
    locate: "Use my location", weatherError: "Live weather is not responding right now. Please try again in a minute.",
    locationError: "Location is unavailable. Enter a nearby town instead.", loading: "Checking…",
    rainTip: "Check field conditions before irrigating or spraying.", dryTip: "Check moisture near the roots before watering.", humidity: "Humidity", wind: "Wind", rain: "Rain chance", rainAmount: "Rain", nearby: "Near you", install: "Install app",
  },
  te: {
    nav: "మెనూ", home: "హోమ్", doctor: "పంట వైద్యుడు", ask: "మిత్రను అడగండి", history: "చరిత్ర",
    settings: "సెట్టింగులు", weather: "పొలం వాతావరణం", location: "పట్టణం లేదా జిల్లా", lookup: "వాతావరణం చూడండి",
    locate: "నా స్థానం వాడండి", weatherError: "ప్రస్తుతం వాతావరణ సమాచారం అందడం లేదు. ఒక నిమిషం తర్వాత మళ్లీ ప్రయత్నించండి.",
    locationError: "స్థానం అందుబాటులో లేదు. దగ్గరలోని పట్టణాన్ని నమోదు చేయండి.", loading: "చూస్తున్నాను…",
    rainTip: "నీరు పెట్టే లేదా పిచికారీ చేసే ముందు పొలం పరిస్థితి చూడండి.", dryTip: "నీరు పెట్టే ముందు వేర్ల దగ్గర తేమ చూడండి.", humidity: "తేమ", wind: "గాలి", rain: "వర్ష అవకాశం", rainAmount: "వర్షం", nearby: "మీ దగ్గర", install: "యాప్‌ను ఇన్‌స్టాల్ చేయండి",
  },
  hi: {
    nav: "मेनू", home: "होम", doctor: "फसल डॉक्टर", ask: "मित्र से पूछें", history: "पिछली बातें",
    settings: "सेटिंग्स", weather: "खेत का मौसम", location: "शहर या ज़िला", lookup: "मौसम देखें",
    locate: "मेरी जगह इस्तेमाल करें", weatherError: "लाइव मौसम अभी जवाब नहीं दे रहा है। एक मिनट बाद फिर कोशिश करें।",
    locationError: "स्थान उपलब्ध नहीं है। पास का शहर लिखें।", loading: "देख रहे हैं…",
    rainTip: "सिंचाई या छिड़काव से पहले खेत की स्थिति देखें।", dryTip: "पानी देने से पहले जड़ों के पास की नमी देखें।", humidity: "नमी", wind: "हवा", rain: "बारिश की संभावना", rainAmount: "बारिश", nearby: "आपके पास", install: "ऐप इंस्टॉल करें",
  },
};

export type Language = keyof typeof labels;
