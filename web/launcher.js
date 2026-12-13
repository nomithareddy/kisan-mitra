import {icon} from "./icons.js";

const tiles = [
  ["ask", "mic"], ["doctor", "leaf"], ["farm", "farm"], ["records", "wallet"],
  ["weather", "cloud"], ["market", "chart"], ["scheme", "book"], ["history", "history"],
  ["care", "water"], ["soil", "soil"], ["nearby", "pin"],
];
const quickTools = ["doctor", "farm", "weather", "market"];
const serviceTools = ["records", "scheme", "history", "care", "soil", "nearby"];

const labels = {
  en: {
    navigation: "Farm tools", profile: "Farm Profile", ask: "Ask Mitra", doctor: "Crop Doctor",
    farm: "My Farm", records: "Money & Records", weather: "Farm weather", market: "Mandi prices",
    scheme: "Government schemes", history: "History", care: "Crop Care", soil: "Soil & Crops",
    nearby: "Nearby Help", upcoming: "In development",
    quick: "Quick actions", services: "Farm services", speak: "Tap & speak", listen: "Listen",
    guide: "Tap the microphone and say what you need. Speak in Telugu, Hindi, or English. You can also show a crop photo or video.",
    thisMonth: "This month on your farm",
    marketHint: "Say your crop and a nearby mandi, town, or district.",
    schemeHint: "Say which scheme you want help with, such as PM-KISAN.",
    weatherHint: "Ask by voice about the weather in your village or a nearby town.",
    plans: {
      care: "Keep track of care tasks and treatment reminders for your crops.",
      soil: "Use your soil test results to explore suitable crops.",
      nearby: "Find local input shops and equipment rentals.",
    },
  },
  te: {
    navigation: "పొలం పనిముట్లు", profile: "పొలం వివరాలు", ask: "మిత్రను అడగండి", doctor: "పంట వైద్యుడు",
    farm: "నా పొలం", records: "డబ్బు లెక్కలు", weather: "పొలం వాతావరణం", market: "మార్కెట్ ధరలు",
    scheme: "ప్రభుత్వ పథకాలు", history: "పాత సంభాషణలు", care: "పంట సంరక్షణ", soil: "నేల, పంటలు",
    nearby: "దగ్గరలో సహాయం", upcoming: "తయారవుతోంది",
    quick: "త్వరగా తెరవండి", services: "పొలం సేవలు", speak: "నొక్కి మాట్లాడండి", listen: "వినండి",
    guide: "మైక్రోఫోన్ నొక్కి మీకు ఏ సహాయం కావాలో చెప్పండి. తెలుగు, హిందీ లేదా ఇంగ్లీష్‌లో మాట్లాడండి. పంట ఫోటో లేదా వీడియో కూడా చూపవచ్చు.",
    thisMonth: "ఈ నెల మీ పొలంలో",
    marketHint: "మీ పంట పేరు, దగ్గర్లోని మార్కెట్, పట్టణం లేదా జిల్లా చెప్పండి.",
    schemeHint: "పీఎం కిసాన్ వంటి ఏ పథకం గురించి తెలుసుకోవాలో చెప్పండి.",
    weatherHint: "మీ ఊరి లేదా దగ్గర్లోని పట్టణం వాతావరణం గురించి అడగండి.",
    plans: {
      care: "పంట సంరక్షణ పనులు, చికిత్స గుర్తింపులను చూడండి.",
      soil: "నేల పరీక్ష ఫలితాల ఆధారంగా సరిపోయే పంటలను తెలుసుకోండి.",
      nearby: "దగ్గర్లోని వ్యవసాయ దుకాణాలు, అద్దె యంత్రాలను కనుగొనండి.",
    },
  },
  hi: {
    navigation: "खेती के काम", profile: "खेत की जानकारी", ask: "मित्र से पूछें", doctor: "फसल डॉक्टर",
    farm: "मेरा खेत", records: "खर्च और कमाई", weather: "खेत का मौसम", market: "मंडी भाव",
    scheme: "सरकारी योजनाएँ", history: "पिछली बातें", care: "फसल की देखभाल", soil: "मिट्टी और फसलें",
    nearby: "आस-पास मदद", upcoming: "तैयार हो रहा है",
    quick: "ज़रूरी काम", services: "खेती की सेवाएँ", speak: "दबाकर बोलें", listen: "सुनें",
    guide: "माइक्रोफ़ोन दबाकर बताइए आपको क्या मदद चाहिए। तेलुगु, हिन्दी या अंग्रेज़ी में बोलें। फसल की तस्वीर या वीडियो भी दिखा सकते हैं।",
    thisMonth: "इस महीने आपके खेत में",
    marketHint: "अपनी फसल और पास की मंडी, शहर या ज़िले का नाम बताइए।",
    schemeHint: "जिस योजना में मदद चाहिए उसका नाम बताइए, जैसे पीएम किसान।",
    weatherHint: "अपने गाँव या पास के शहर का मौसम बोलकर पूछिए।",
    plans: {
      care: "फसल की देखभाल और उपचार की याद रखने में मदद पाएँ।",
      soil: "मिट्टी जाँच के नतीजों से उपयुक्त फसलें खोजें।",
      nearby: "पास की कृषि दुकानें और किराये की मशीनें खोजें।",
    },
  },
};

export const tools = lang => labels[lang];
export const voiceTools = new Set(["ask", "doctor", "weather", "market", "scheme"]);
export const voiceTopics = {weather: "weather", market: "market", scheme: "scheme"};

export function launcher(lang, nextTask = "") {
  const copy = tools(lang);
  const tile = view => `<button type="button" class="launcher-tile" data-action="tool" data-view="${view}">
    <span class="tile-art" data-art="${view}" aria-hidden="true">
      ${icon(tiles.find(([key]) => key === view)[1], 24)}
    </span><span>${copy[view]}</span></button>`;
  return `<div class="farm-home">
    <section class="ask-hero" aria-labelledby="ask-hero-title">
      <button class="hero-speak" type="button" data-action="quick-ask">
        <span class="hero-mic">${icon("mic", 28)}</span>
        <span><strong id="ask-hero-title">${copy.ask}</strong><small>${icon("waves", 14)} ${copy.speak}</small></span>
      </button>
      <button class="hero-listen" type="button" data-action="voice-guide">${icon("volume", 16)}<span>${copy.listen}</span></button>
    </section>
    <nav class="launcher" aria-label="${copy.navigation}">
      <section aria-labelledby="quick-tools-title"><h2 id="quick-tools-title">${copy.quick}</h2>
        <div class="launcher-grid quick-grid">${quickTools.map(tile).join("")}</div></section>
      <section aria-labelledby="farm-services-title"><h2 id="farm-services-title">${copy.services}</h2>
        <div class="launcher-grid service-grid">${serviceTools.map(tile).join("")}</div></section>
    </nav>
    ${nextTask ? `<section class="next-farm-task"><span class="tile-icon">${icon("farm", 23)}</span>
      <div><h2>${copy.thisMonth}</h2><p>${nextTask}</p></div>
      <button class="primary" type="button" data-action="home-plan-read" aria-label="${copy.listen}">${icon("volume", 19)}</button></section>` : ""}
    <div id="launcher-install"></div></div>`;
}

export function upcomingTool(lang, view) {
  const copy = tools(lang);
  const symbol = tiles.find(([id]) => id === view)?.[1];
  return `<section class="tool-preview">
    <span class="tile-icon">${icon(symbol, 32)}</span>
    <h2>${copy.upcoming}</h2><p>${copy.plans[view]}</p>
  </section>`;
}
