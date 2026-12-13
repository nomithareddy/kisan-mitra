export const profileSteps = ["language", "name", "acres", "fields", "plantings", "boundaries"];
export const emptyProfile = language => ({language, name: "", acres: null, fields: "", plantings: [], boundaries: []});

export const profileCopy = {
  en: {
    profileLoading: "Opening your farm profile…", profileSaving: "Saving your farm profile…",
    profileChanged: "This profile changed in another tab. Open Profile again to see the latest details.",
    profileAcres: "How much land do you farm in total? Say the number in acres, such as two acres.",
    profilePlotAcres: "A planting area is larger than the farm. Correct the acreage before saving.",
    profileName: "What name should I call you?", profileEdit: "Change",
    profileSay: "Speak", profileSkip: "Skip", profileSave: "Save profile", profileRead: "Hear profile",
    profileSaved: "Your farm profile is saved.", profileUnset: "Not added", profileContinue: "Continue",
    profileReview: "Check your details. Say save, or say which detail to change.",
    profileConfirmError: "Please say save profile, or tell me which detail to change.",
    profileCorrection: "Which detail should I change? Say language, name, total land, fields, crops, or boundary trees.",
    profileGreeting: "Namaste, {name}.", profileWelcome: "Welcome to your farm profile.",
    profileOpening: "Namaste. I’m Kisan Mitra. Which language would you like? Say Telugu, Hindi, or English.",
    fields: {
      language: ["Preferred language", ""],
      name: ["Name", "What name should I call you?"],
      acres: ["Total land", "How many acres do you farm in total?"],
      fields: ["Fields", "Do you have names for your fields? Tell me the names, or say skip."],
      plantings: ["Crops and trees", "What crops or trees are growing? Say the area if you know it, for example, half an acre of mango trees."],
      boundaries: ["Boundary trees", "Which trees grow along your field boundaries? Say skip if there are none."],
    },
    saveWords: ["yes", "yes save", "yes save it", "save", "save it", "save profile", "correct", "that is correct"],
    skipWords: ["skip", "skip this", "no", "none", "none yet", "no trees"],
    changeWords: ["no", "change", "edit", "correct it"],
    editWords: {language: /language/, name: /name/, acres: /land|acre/, fields: /field(?:s| names)?$/, plantings: /crop|planting/, boundaries: /boundar|border/},
  },
  te: {
    profileLoading: "మీ పొలం వివరాలు తెరుస్తున్నాను…", profileSaving: "మీ పొలం వివరాలు భద్రపరుస్తున్నాను…",
    profileChanged: "మరో ట్యాబ్‌లో వివరాలు మారాయి. తాజా వివరాల కోసం పొలం వివరాలను మళ్లీ తెరవండి.",
    profileAcres: "మీరు సాగు చేసే పొలం మొత్తం ఎన్ని ఎకరాలు? ఉదాహరణకు రెండు ఎకరాలు అని చెప్పండి.",
    profilePlotAcres: "ఒక పంట విస్తీర్ణం మొత్తం పొలం కంటే ఎక్కువగా ఉంది. భద్రపరిచే ముందు విస్తీర్ణం సరిచేయండి.",
    profileName: "మిమ్మల్ని ఏ పేరుతో పిలవాలి?", profileEdit: "మార్చండి",
    profileSay: "మాట్లాడండి", profileSkip: "దాటవేయండి", profileSave: "వివరాలు భద్రపరచండి", profileRead: "వివరాలు వినండి",
    profileSaved: "మీ పొలం వివరాలు భద్రపరిచాను.", profileUnset: "చేర్చలేదు", profileContinue: "కొనసాగించండి",
    profileReview: "వివరాలు సరిగా ఉంటే సేవ్ చేయండి అని చెప్పండి. లేదా ఏ వివరాన్ని మార్చాలో చెప్పండి.",
    profileConfirmError: "సేవ్ చేయండి అని చెప్పండి. లేదా ఏ వివరాన్ని మార్చాలో చెప్పండి.",
    profileCorrection: "ఏ వివరాన్ని మార్చాలి? భాష, పేరు, ఎకరాలు, పొలాలు, పంటలు లేదా గట్ల చెట్లు అని చెప్పండి.",
    profileGreeting: "నమస్కారం {name} గారూ.", profileWelcome: "మీ పొలం వివరాలకు స్వాగతం.",
    profileOpening: "నమస్కారం. నేను కిసాన్ మిత్ర. మీరు ఏ భాషలో మాట్లాడాలనుకుంటున్నారు? తెలుగు, హిందీ లేదా ఇంగ్లీష్ అని చెప్పండి.",
    fields: {
      language: ["మీ భాష", ""],
      name: ["పేరు", "మిమ్మల్ని ఏ పేరుతో పిలవాలి?"],
      acres: ["మొత్తం పొలం", "మీరు సాగు చేసే పొలం మొత్తం ఎన్ని ఎకరాలు?"],
      fields: ["పొలాల పేర్లు", "మీ పొలాలకు పేర్లు ఉన్నాయా? ఉంటే చెప్పండి. లేకపోతే దాటవేయండి అని చెప్పండి."],
      plantings: ["పంటలు, చెట్లు", "మీ పొలంలో ఏ పంటలు లేదా చెట్లు ఉన్నాయి? విస్తీర్ణం తెలిస్తే, అర ఎకరంలో మామిడి చెట్లు ఉన్నట్టు చెప్పండి."],
      boundaries: ["గట్ల మీద చెట్లు", "మీ పొలం గట్ల మీద ఏ చెట్లు ఉన్నాయి? లేకపోతే దాటవేయండి అని చెప్పండి."],
    },
    saveWords: ["అవును", "సరే", "సేవ్", "సరిగ్గా ఉంది", "yes", "save", "save it", "save profile", "avunu", "सेव चैयंडी"],
    skipWords: ["దాటవేయండి", "దాటవేయి", "లేదు", "లేవు", "తర్వాత చెబుతాను", "స్కిప్"],
    changeWords: ["లేదు", "మార్చండి", "సరిచేయండి", "మార్చాలి"],
    editWords: {language: /భాష/, name: /పేరు/, acres: /ఎకర|విస్తీర్ణ|మొత్తం/, fields: /పొలాల/, plantings: /పంట/, boundaries: /గట్ల|సరిహద్దు/},
  },
  hi: {
    profileLoading: "खेत की जानकारी खोल रहे हैं…", profileSaving: "खेत की जानकारी सहेज रहे हैं…",
    profileChanged: "जानकारी दूसरे टैब में बदल गई है। नई जानकारी देखने के लिए प्रोफ़ाइल फिर खोलें।",
    profileAcres: "आप कुल कितने एकड़ में खेती करते हैं? जैसे दो एकड़।",
    profilePlotAcres: "एक फसल का रकबा कुल ज़मीन से ज़्यादा है। सहेजने से पहले रकबा ठीक करें।",
    profileName: "मैं आपको किस नाम से बुलाऊँ?", profileEdit: "बदलें",
    profileSay: "बोलें", profileSkip: "छोड़ें", profileSave: "जानकारी सहेजें", profileRead: "जानकारी सुनें",
    profileSaved: "आपके खेत की जानकारी सहेज दी है।", profileUnset: "दर्ज नहीं", profileContinue: "आगे बढ़ें",
    profileReview: "जानकारी सही है तो सहेजें कहें। या बताइए क्या बदलना है।",
    profileConfirmError: "जानकारी सहेजें कहें, या बताइए किस जानकारी को बदलना है।",
    profileCorrection: "क्या बदलना है? भाषा, नाम, कुल ज़मीन, खेत, फसलें या मेड़ के पेड़ कहें।",
    profileGreeting: "नमस्ते {name} जी।", profileWelcome: "आपके खेत की जानकारी में स्वागत है।",
    profileOpening: "नमस्ते। मैं किसान मित्र हूँ। आप किस भाषा में बात करना चाहते हैं? तेलुगु, हिंदी या अंग्रेज़ी कहें।",
    fields: {
      language: ["पसंदीदा भाषा", ""],
      name: ["नाम", "मैं आपको किस नाम से बुलाऊँ?"],
      acres: ["कुल ज़मीन", "आप कुल कितने एकड़ में खेती करते हैं?"],
      fields: ["खेतों के नाम", "क्या आपके खेतों के नाम हैं? नाम बताइए, या छोड़ें कहें।"],
      plantings: ["फसलें और पेड़", "आपके खेत में कौन सी फसलें या पेड़ हैं? रकबा पता हो तो बताइए, जैसे आधा एकड़ आम के पेड़।"],
      boundaries: ["मेड़ के पेड़", "आपके खेत की मेड़ पर कौन से पेड़ हैं? अगर कोई नहीं है तो छोड़ें कहें।"],
    },
    saveWords: ["हाँ", "हां", "सही है", "सहेजें", "सेव करें", "हाँ सेव करें", "सेव कर दो",
      "जानकारी सहेजें", "yes", "save"],
    skipWords: ["छोड़ें", "छोड़ दो", "नहीं", "कोई नहीं", "स्किप"],
    changeWords: ["नहीं", "बदलें", "बदलना है", "सुधारें"],
    editWords: {language: /भाषा/, name: /नाम/, acres: /एकड़|ज़मीन|जमीन|रकबा/, fields: /खेतों के नाम|खेत$/, plantings: /फसल/, boundaries: /मेड़|किनारे/},
  },
};

const acreWords = {en: "acres", te: "ఎకరాలు", hi: "एकड़"};
const teluguSave = /^(?:(?:అ[వబ]ు?ను|అవునండి|సరే)\s+)?(?:వివరాలు\s+)?(?:సేవ్?\s+(?:చేయండి|చెయ్యండి|చెయండి)|భద్రపరచండి)$/;

export function profileValue(profile, field, lang, languageName) {
  if (field === "language") return languageName;
  if (field === "acres") {
    return profile.acres == null ? "" : `${new Intl.NumberFormat(lang).format(profile.acres)} ${acreWords[lang]}`;
  }
  const value = profile[field];
  return Array.isArray(value) ? [...new Set(value.map(planting => planting.detail))].join(", ") : value || "";
}

export function profileGreeting(profile, lang) {
  const words = profileCopy[lang];
  return profile.name ? words.profileGreeting.replace("{name}", () => profile.name) : words.profileWelcome;
}

export function spokenProfileText(profile, lang, languageName) {
  return profileSteps.map(field => {
    const value = profileValue(profile, field, lang, languageName);
    return value ? `${profileCopy[lang].fields[field][0]}. ${value}.` : "";
  }).join(" ").trim();
}

export function profileCommand(text, lang, reviewing) {
  const phrase = text.normalize("NFC").toLowerCase().replace(/[.?!,।]+/g, " ").replace(/\s+/g, " ").trim();
  const words = profileCopy[lang];
  if (reviewing) {
    if (words.saveWords.includes(phrase) || (lang === "te" && teluguSave.test(phrase))) return "save";
    if (words.changeWords.includes(phrase)) return "change";
    return Object.entries(words.editWords).find(([, pattern]) => pattern.test(phrase))?.[0];
  }
  if (words.skipWords.includes(phrase)) return "skip";
}
