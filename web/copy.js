import languageConfig from "./languages.json";

export const copy = {
  en: {
    assessment: "Assessment details", possibleCauses: "Possible causes", prevention: "Prevention",
    deleteChat: "Delete", confirmDelete: "Permanently delete this conversation and its photos?", demoMode: "Keyless demo guidance", aiMode: "AI-assisted guidance", fallbackMode: "Local guidance · AI provider unavailable",
    videoQuick: "Add a crop video", pest: "Pest control",
    tagline: "Speak. Show. Solve.", home: "Home", history: "Conversations", language: "Language",
    heroLabel: "VOICE-FIRST FARM ASSISTANT", heroLine1: "Your field.", heroLine2: "Your voice.",
    heroBody: "Talk about your crop, show what you see, and get practical farming guidance in your language.",
    voiceLabel: "VOICE ASSISTANT", ready: "How can I help you today?",
    listening: "Listening…", startingMic: "Opening microphone…", transcribing: "Understanding your words…",
    hello: "Hello.", welcomeIntro: "I’m Kisan Mitra. How can I help you today?",
    startVoice: "Tap to start voice", resumeVoice: "Resume voice", pauseVoice: "Pause voice", voiceReady: "Ready to listen",
    lightTheme: "Switch to light theme", darkTheme: "Switch to dark theme", hearGuidance: "Hear guidance",
    thinking: "Checking your question…", uploading: "Looking at your crop…", speaking: "Speaking…",
    cropPhoto: "Show your crop", type: "Use text", topics: "What can I ask?",
    topicNote: "Choose a topic or ask in your own words.",
    topicsList: [
      ["crop", "leaf", "Crop health", "Spots, pests and plant symptoms"],
      ["weather", "cloud", "Weather & water", "Rain forecasts and irrigation"],
      ["market", "chart", "Mandi prices", "Find official market rates"],
      ["scheme", "book", "Farmer schemes", "Help with PM-KISAN"],
    ],
    greeting: "Namaste. I’m Kisan Mitra. Tell me which crop you are growing and what you need help with.",
    languageTitle: "Choose your language", languageHint: "Say English, Hindi or Telugu, or tap a language below.",
    moreLanguages: "Other Indian languages", unavailableLang: "Voice for this language is unavailable. Choose Telugu, Hindi or English.",
    chooseVoice: "Say a language", unsupported: "I missed the language. Try saying ‘I want Telugu,’ or tap your language.",
    newChat: "New conversation", repeat: "Repeat answer", stop: "Stop speaking", back: "Go back",
    another: "Ask another question", transcript: "Conversation", you: "You", assistant: "Kisan Mitra",
    attachTitle: "Show your crop", attachHint: "Show an affected leaf close up, or record a short clip in good light.",
    takePhoto: "Take a photo", takeVideo: "Record a video", upload: "Choose from gallery",
    cameraPreview: "Live camera preview", cameraOpening: "Opening camera…", capturePhoto: "Capture photo",
    devicePhoto: "Use device camera", cameraPermission: "Allow camera access in your browser, or choose a photo from your gallery.",
    cameraUnavailable: "The live camera is unavailable here. Try the device camera or choose a photo from your gallery.",
    attachDetails: "Images up to 8 MB. Videos up to 30 seconds and 20 MB.",
    placeholder: "Describe your farming problem…", placeholderMarket: "Crop and mandi, for example: cotton price in Guntur", placeholderWeather: "For example: will it rain in Guntur tomorrow?", send: "Send", close: "Close", emptyHistory: "Your saved conversations will appear here.",
    untitled: "Crop conversation", image: "Crop photo", video: "Crop video frames", continue: "Continue conversation",
    retry: "The conversation changed. Please try again.", error: "Something went wrong. Please try again.",
    permission: "Allow microphone access, or use the text option.", noSpeech: "I didn’t hear that. Try speaking closer to the microphone.",
    voiceUnavailable: "Microphone speech is unavailable here. Use text or try a supported browser on HTTPS or localhost.",
    playback: "Tap Repeat answer to play the audio.", large: "This file is too large. Choose a smaller file.",
    decode: "I couldn’t open that file. Try a clear JPG, PNG, WebP, MP4 or WebM.",
    video_length: "Choose a video under 30 seconds at 4K resolution or lower.",
    unavailable: "This feature is unavailable on the running server.", busy: "The assistant is busy. Please try again.",
    saved: "Conversations are saved on this installation.", keyless: "Runs without an API key",
    evidence: "Crop guidance", help: "Voice commands", commandIntro: "Say a command while Kisan Mitra is listening.",
    auto: "Detect the spoken language", fixed: "Use the selected language for speech recognition",
    mode: "Recognition language", localMode: "On this server", browserMode: "Browser speech service", androidMode: "Android voice typing",
    wisprMode: "Wispr Flow (online)", wisprNotice: "Wispr Flow transcribes your recordings online.",
    wisprUnavailable: "Wispr Flow is unavailable. In Language settings, try another speech provider, or use text.",
    provider: "Speech provider", dictate: "Use your device dictation or Wispr Flow in this field.",
  },
  te: {
    assessment: "పరిశీలన వివరాలు", possibleCauses: "సాధ్యమైన కారణాలు", prevention: "నివారణ",
    androidMode: "ఆండ్రాయిడ్ మాటల గుర్తింపు",
    deleteChat: "తొలగించండి", confirmDelete: "ఈ సంభాషణను, ఫోటోలను శాశ్వతంగా తొలగించాలా?", demoMode: "కీ అవసరం లేని నమూనా మార్గదర్శకం", aiMode: "ఏఐ సహాయంతో మార్గదర్శకం", fallbackMode: "ఏఐ అందుబాటులో లేదు. స్థానిక మార్గదర్శకం",
    videoQuick: "పంట వీడియో జోడించండి", pest: "పురుగు నియంత్రణ",
    tagline: "మాట్లాడండి. చూపించండి. పరిష్కరించండి.", home: "మొదటి పేజీ", history: "సంభాషణలు", language: "భాష",
    heroLabel: "మాటలతో వ్యవసాయ సహాయం", heroLine1: "మీ పొలం.", heroLine2: "మీ మాట.",
    heroBody: "మీ పంట గురించి చెప్పండి, సమస్యను చూపించండి, మీ భాషలో వ్యవసాయ సలహా పొందండి.",
    voiceLabel: "మాటల సహాయకుడు", ready: "ఈ రోజు మీకు ఎలా సహాయం చేయగలను?",
    listening: "వింటున్నాను…", startingMic: "మైక్రోఫోన్ తెరుస్తున్నాను…", transcribing: "మీ మాటలను అర్థం చేసుకుంటున్నాను…",
    thinking: "మీ ప్రశ్నను పరిశీలిస్తున్నాను…", uploading: "మీ పంటను పరిశీలిస్తున్నాను…", speaking: "చెబుతున్నాను…",
    cropPhoto: "పంటను చూపించండి", type: "రాసి అడగండి", topics: "ఏం అడగవచ్చు?",
    topicNote: "ఒక విషయం ఎంచుకోండి లేదా మీ మాటల్లో అడగండి.",
    topicsList: [
      ["crop", "leaf", "పంట ఆరోగ్యం", "ఆకు మచ్చలు, పురుగులు, లక్షణాలు"],
      ["weather", "cloud", "వాతావరణం, నీరు", "వర్ష సూచన, సాగునీరు"],
      ["market", "chart", "మార్కెట్ ధరలు", "అధికారిక ధరలు చూడండి"],
      ["scheme", "book", "రైతు పథకాలు", "పీఎం కిసాన్ సహాయం"],
    ],
    greeting: "నమస్కారం. నేను కిసాన్ మిత్ర. మీరు ఏ పంట పండిస్తున్నారు? మీకు ఏ సహాయం కావాలో చెప్పండి.",
    languageTitle: "మీ భాషను ఎంచుకోండి", languageHint: "తెలుగు, హిందీ లేదా ఇంగ్లీష్ అని చెప్పండి లేదా కింద ఎంచుకోండి.",
    moreLanguages: "ఇతర భారతీయ భాషలు", unavailableLang: "ఈ భాషలో మాటల సదుపాయం అందుబాటులో లేదు. తెలుగు, హిందీ లేదా ఇంగ్లీష్ ఎంచుకోండి.",
    chooseVoice: "భాష పేరు చెప్పండి", unsupported: "భాష పేరు అర్థం కాలేదు. ‘నాకు తెలుగు కావాలి’ అని చెప్పండి లేదా మీ భాషపై నొక్కండి.",
    hello: "నమస్కారం.", welcomeIntro: "నేను కిసాన్ మిత్ర. ఈ రోజు మీకు ఎలా సహాయం చేయగలను?",
    startVoice: "మాట్లాడటానికి నొక్కండి", resumeVoice: "మాట్లాడటం కొనసాగించండి", pauseVoice: "వాయిస్ ఆపండి", voiceReady: "వినడానికి సిద్ధంగా ఉన్నాను",
    lightTheme: "లైట్ థీమ్‌కు మారండి", darkTheme: "డార్క్ థీమ్‌కు మారండి", hearGuidance: "సలహా వినండి",
    newChat: "కొత్త సంభాషణ", repeat: "జవాబు మళ్లీ చెప్పండి", stop: "మాట్లాడటం ఆపు", back: "వెనక్కి వెళ్ళు",
    another: "మరో ప్రశ్న అడుగు", transcript: "సంభాషణ", you: "మీరు", assistant: "కిసాన్ మిత్ర",
    attachTitle: "మీ పంటను చూపించండి", attachHint: "సమస్య ఉన్న ఆకును దగ్గరగా చూపించండి లేదా మంచి వెలుతురులో చిన్న వీడియో తీయండి.",
    takePhoto: "ఫోటో తీయండి", takeVideo: "వీడియో తీయండి", upload: "గ్యాలరీ నుంచి ఎంచుకోండి",
    cameraPreview: "కెమెరా ప్రత్యక్ష దృశ్యం", cameraOpening: "కెమెరా తెరుస్తున్నాను…", capturePhoto: "ఇప్పుడు ఫోటో తీయండి",
    devicePhoto: "పరికరంలోని కెమెరా వాడండి", cameraPermission: "బ్రౌజర్‌లో కెమెరాకు అనుమతి ఇవ్వండి లేదా గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి.",
    cameraUnavailable: "ఇక్కడ కెమెరా దృశ్యం కనిపించడం లేదు. పరికరంలోని కెమెరాను వాడండి లేదా గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి.",
    attachDetails: "ఫోటో 8 ఎంబీ వరకు. వీడియో 30 సెకన్లు, 20 ఎంబీ వరకు.",
    placeholder: "వ్యవసాయ సమస్యను వివరించండి…", placeholderMarket: "పంట, మార్కెట్ పేరు చెప్పండి. ఉదా: గుంటూరులో పత్తి ధర", placeholderWeather: "ఉదా: రేపు గుంటూరులో వర్షం పడుతుందా?", send: "పంపండి", close: "మూసివేయండి", emptyHistory: "దాచిన సంభాషణలు ఇక్కడ కనిపిస్తాయి.",
    untitled: "పంట సంభాషణ", image: "పంట ఫోటో", video: "పంట వీడియో ఫ్రేములు", continue: "సంభాషణ కొనసాగించండి",
    retry: "సంభాషణ మారింది. మళ్లీ ప్రయత్నించండి.", error: "సమస్య వచ్చింది. మళ్లీ ప్రయత్నించండి.",
    permission: "మైక్రోఫోన్‌కు అనుమతి ఇవ్వండి లేదా రాసి అడగండి.", noSpeech: "మీ మాట వినబడలేదు. మైక్రోఫోన్‌కు దగ్గరగా మాట్లాడండి.",
    voiceUnavailable: "ఇక్కడ మైక్రోఫోన్ ద్వారా మాట్లాడటం సాధ్యం కాదు. రాసి అడగండి లేదా మద్దతు ఉన్న బ్రౌజర్‌ను వాడండి.",
    playback: "వినడానికి జవాబు మళ్లీ చెప్పండి నొక్కండి.", large: "ఫైలు పెద్దది. చిన్న ఫైలు ఎంచుకోండి.",
    decode: "ఫైలు తెరవలేకపోయాను. JPG, PNG, WebP, MP4 లేదా WebM ఫైలు ఎంచుకోండి.",
    video_length: "30 సెకన్ల లోపు, 4K లేదా తక్కువ రిజల్యూషన్ వీడియో ఎంచుకోండి.",
    unavailable: "ఈ సర్వర్‌లో ఈ సదుపాయం అందుబాటులో లేదు.", busy: "సహాయకుడు బిజీగా ఉన్నాడు. మళ్లీ ప్రయత్నించండి.",
    saved: "సంభాషణలు ఈ సర్వర్‌లో దాచబడతాయి.", keyless: "ఏపీఐ కీ లేకుండా పని చేస్తుంది",
    evidence: "పంట సలహా", help: "మాటల ఆదేశాలు", commandIntro: "కిసాన్ మిత్ర వింటున్నప్పుడు ఆదేశం చెప్పండి.",
    auto: "మాట్లాడే భాషను గుర్తించండి", fixed: "ఎంచుకున్న భాషలో మాటలను గుర్తించండి",
    mode: "మాటల గుర్తింపు భాష", localMode: "ఈ సర్వర్‌లో", browserMode: "బ్రౌజర్ మాటల సేవ",
    wisprMode: "Wispr Flow (ఆన్‌లైన్)", wisprNotice: "మీ మాటలను రాతగా మార్చడానికి రికార్డింగ్ Wispr Flowకి పంపబడుతుంది.",
    wisprUnavailable: "Wispr Flow అందుబాటులో లేదు. భాష సెట్టింగుల్లో మరో మాటల సేవ ఎంచుకోండి లేదా రాసి అడగండి.",
    provider: "మాటల సేవ", dictate: "ఇక్కడ మీ పరికర డిక్టేషన్ లేదా Wispr Flow వాడవచ్చు.",
  },
  hi: {
    assessment: "आकलन का विवरण", possibleCauses: "संभावित कारण", prevention: "रोकथाम",
    androidMode: "एंड्रॉइड वॉइस टाइपिंग",
    deleteChat: "हटाएँ", confirmDelete: "यह बातचीत और इससे जुड़ी तस्वीरें हमेशा के लिए हटाएँ?", demoMode: "बिना कुंजी का डेमो मार्गदर्शन", aiMode: "एआई की मदद से मार्गदर्शन", fallbackMode: "एआई उपलब्ध नहीं। स्थानीय मार्गदर्शन",
    videoQuick: "फसल का वीडियो जोड़ें", pest: "कीट नियंत्रण",
    tagline: "बोलें। दिखाएँ। हल पाएँ।", home: "होम", history: "बातचीत", language: "भाषा",
    heroLabel: "बोलकर खेती की मदद", heroLine1: "आपका खेत।", heroLine2: "आपकी आवाज़।",
    heroBody: "अपनी फसल के बारे में बोलें, समस्या दिखाएँ और अपनी भाषा में खेती की सलाह पाएँ।",
    voiceLabel: "आवाज़ सहायक", ready: "आज मैं आपकी क्या मदद करूँ?",
    listening: "सुन रहा हूँ…", startingMic: "माइक्रोफ़ोन चालू हो रहा है…", transcribing: "आपकी बात समझ रहा हूँ…",
    thinking: "आपका सवाल देख रहा हूँ…", uploading: "आपकी फसल देख रहा हूँ…", speaking: "बोल रहा हूँ…",
    cropPhoto: "फसल दिखाएँ", type: "लिखकर पूछें", topics: "मैं क्या पूछ सकता हूँ?",
    topicNote: "एक विषय चुनें या अपने शब्दों में पूछें।",
    topicsList: [
      ["crop", "leaf", "फसल की सेहत", "धब्बे, कीड़े और पौधों के लक्षण"],
      ["weather", "cloud", "मौसम और पानी", "बारिश का अनुमान और सिंचाई"],
      ["market", "chart", "मंडी के भाव", "आधिकारिक मंडी भाव देखें"],
      ["scheme", "book", "किसान योजनाएँ", "पीएम किसान की मदद"],
    ],
    greeting: "नमस्ते। मैं किसान मित्र हूँ। बताइए आप कौन सी फसल उगा रहे हैं और किस बारे में मदद चाहिए।",
    languageTitle: "अपनी भाषा चुनें", languageHint: "हिन्दी, तेलुगु या अंग्रेज़ी बोलें या नीचे भाषा चुनें।",
    moreLanguages: "अन्य भारतीय भाषाएँ", unavailableLang: "इस भाषा में आवाज़ की सुविधा उपलब्ध नहीं है। हिन्दी, तेलुगु या अंग्रेज़ी चुनें।",
    chooseVoice: "भाषा का नाम बोलें", unsupported: "भाषा समझ नहीं आई। ‘मुझे हिन्दी चाहिए’ बोलें या अपनी भाषा चुनें।",
    hello: "नमस्ते।", welcomeIntro: "मैं किसान मित्र हूँ। आज मैं आपकी क्या मदद करूँ?",
    startVoice: "बोलना शुरू करने के लिए दबाएँ", resumeVoice: "बात फिर शुरू करें", pauseVoice: "आवाज़ रोकें", voiceReady: "सुनने के लिए तैयार हूँ",
    lightTheme: "लाइट थीम चुनें", darkTheme: "डार्क थीम चुनें", hearGuidance: "सलाह सुनें",
    newChat: "नई बातचीत", repeat: "जवाब फिर सुनाएँ", stop: "बोलना बंद करो", back: "वापस जाओ",
    another: "दूसरा सवाल पूछें", transcript: "बातचीत", you: "आप", assistant: "किसान मित्र",
    attachTitle: "अपनी फसल दिखाएँ", attachHint: "प्रभावित पत्ती पास से दिखाएँ या अच्छी रोशनी में छोटा वीडियो लें।",
    takePhoto: "फोटो लें", takeVideo: "वीडियो लें", upload: "गैलरी से चुनें",
    cameraPreview: "कैमरे का लाइव दृश्य", cameraOpening: "कैमरा खुल रहा है…", capturePhoto: "अभी फोटो लें",
    devicePhoto: "डिवाइस का कैमरा खोलें", cameraPermission: "ब्राउज़र में कैमरे की अनुमति दें या गैलरी से फोटो चुनें।",
    cameraUnavailable: "यहाँ कैमरे का लाइव दृश्य उपलब्ध नहीं है। डिवाइस का कैमरा खोलें या गैलरी से फोटो चुनें।",
    attachDetails: "फोटो 8 एमबी तक। वीडियो 30 सेकंड और 20 एमबी तक।",
    placeholder: "अपनी खेती की समस्या बताएँ…", placeholderMarket: "फसल और मंडी बताएँ, जैसे: गुंटूर में कपास का भाव", placeholderWeather: "जैसे: क्या कल गुंटूर में बारिश होगी?", send: "भेजें", close: "बंद करें", emptyHistory: "आपकी पिछली बातचीत यहाँ दिखेगी।",
    untitled: "फसल की बातचीत", image: "फसल की फोटो", video: "फसल के वीडियो के फ्रेम", continue: "बातचीत जारी रखें",
    retry: "बातचीत बदली है। फिर कोशिश करें।", error: "कुछ दिक्कत हुई। फिर कोशिश करें।",
    permission: "माइक्रोफोन की अनुमति दें या लिखकर सवाल करें।", noSpeech: "सुनाई नहीं दिया। माइक्रोफोन के पास बोलें।",
    voiceUnavailable: "यहाँ माइक्रोफोन उपलब्ध नहीं है। लिखकर पूछें या समर्थित ब्राउज़र इस्तेमाल करें।",
    playback: "सुनने के लिए जवाब फिर सुनाएँ दबाएँ।", large: "फ़ाइल बड़ी है। छोटी फ़ाइल चुनें।",
    decode: "फ़ाइल खुल नहीं पाई। JPG, PNG, WebP, MP4 या WebM चुनें।",
    video_length: "30 सेकंड से छोटा और 4K या कम रिज़ॉल्यूशन का वीडियो चुनें।",
    unavailable: "यह सुविधा इस सर्वर पर उपलब्ध नहीं है।", busy: "सहायक व्यस्त है। फिर कोशिश करें।",
    saved: "बातचीत इस सर्वर पर सहेजी जाती है।", keyless: "एपीआई कुंजी के बिना चलता है",
    evidence: "फसल की सलाह", help: "बोलकर दिए जाने वाले निर्देश", commandIntro: "किसान मित्र के सुनते समय निर्देश बोलें।",
    auto: "बोली गई भाषा पहचानें", fixed: "आवाज़ की पहचान चुनी गई भाषा में करें",
    mode: "आवाज़ पहचानने की भाषा", localMode: "इसी सर्वर पर", browserMode: "ब्राउज़र की आवाज़ सेवा",
    wisprMode: "Wispr Flow (ऑनलाइन)", wisprNotice: "आपकी रिकॉर्डिंग लिखने के लिए Wispr Flow को भेजी जाती है।",
    wisprUnavailable: "Wispr Flow उपलब्ध नहीं है। भाषा सेटिंग में दूसरी आवाज़ सेवा चुनें या लिखकर पूछें।",
    provider: "आवाज़ सेवा", dictate: "यहाँ डिवाइस की डिक्टेशन या Wispr Flow इस्तेमाल करें।",
  },
};

const commandPhrases = {
  newChat: ["start a new conversation", "new conversation", "new chat", "కొత్త సంభాషణ", "కొత్త చాట్", "नई बातचीत", "नयी बातचीत", "nayi baatcheet"],
  language: ["language", "భాష", "भाषा", "change language", "switch language", "భాష మార్చు", "భాష మార్చండి", "भाषा बदलो", "भाषा बदलें", "bhasha badlo"],
  repeat: ["repeat the answer", "repeat answer", "repeat", "say that again", "మళ్లీ చెప్పు", "మళ్ళీ చెప్పు", "జవాబు మళ్లీ చెప్పండి", "जवाब फिर सुनाएँ", "फिर से बताओ", "दोहराओ", "दोबारा बोलो", "dobara bolo"],
  stop: ["stop speaking", "pause voice", "stop listening", "be quiet", "వాయిస్ ఆపండి", "మాట్లాడటం ఆపు", "మాట్లాడడం ఆపు", "आवाज़ रोकें", "बोलना बंद करो", "चुप हो जाओ"],
  back: ["go back", "back", "వెనక్కి వెళ్ళు", "వెనక్కి వెళ్ళండి", "वापस जाओ", "वापस चलो"],
  camera: ["show your crop", "పంటను చూపించండి", "फसल दिखाएँ", "open camera", "take a photo", "కెమెరా తెరువు", "కెమెరా తెరవండి", "फोटो लो", "कैमरा खोलो", "कैमरा खोलें"],
  history: ["conversations", "సంభాషణలు", "बातचीत", "show previous conversations", "show history", "previous conversations", "పాత సంభాషణలు", "మునుపటి సంభాషణలు", "पिछली बातचीत", "पुरानी बातचीत दिखाओ"],
  another: ["ask another question", "another question", "మరో ప్రశ్న", "ఇంకో ప్రశ్న", "दूसरा सवाल", "एक और सवाल"],
};
const normalize = text => text.normalize("NFC").toLowerCase().replace(/[.?!।,;:]+/g, " ").replace(/\s+/g, " ").trim();
export function voiceCommandPhrase(text) {
  const clean = part => normalize(part).replace(/^[\p{M}\s]+/u, "");
  const sentences = text.split(/[.?!।]+/).map(clean).filter(Boolean);
  return sentences.every(part => part === sentences[0]) ? (sentences[0] || "") : clean(text);
}
const languageChoices = languageConfig.filter(entry => entry[4]);
function mentionedLanguages(text) {
  const words = ` ${text.normalize("NFC").toLowerCase().replace(/[^\p{L}\p{M}]+/gu, " ").trim()} `;
  return languageChoices.filter(entry => entry[5].some(name => words.includes(` ${name} `))).map(([code]) => code);
}

export function spokenLanguage(text, alternatives = []) {
  const primary = mentionedLanguages(text);
  if (primary.length) return primary.length === 1 ? primary[0] : undefined;
  const choices = [...new Set(alternatives.flatMap(mentionedLanguages))];
  if (choices.length === 1) return choices[0];
}
export function command(text) {
  const phrase = voiceCommandPhrase(text).replace(/^please /, "").replace(/ please$/, "");
  if (/^(switch to|change to|change language to|speak in|talk in) /.test(phrase) && spokenLanguage(phrase)) {
    return "language";
  }
  return Object.entries(commandPhrases).find(([, names]) =>
    names.some(name => phrase === name || (/[^\x00-\x7f]/.test(name) && phrase.startsWith(name))))?.[0];
}
