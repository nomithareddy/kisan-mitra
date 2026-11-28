# Kisan Mitra

**Speak, Show, Unsolve.** Kisan Mitra is a voice-first farm assistant for Indian smallholders. The hackathon prototype helps farmers describe a problem, show their crop, and hear practical next steps in their preferred language.

## Run the app

Install Docker with Compose, then run this from the repository root:

```sh
docker compose up --build
```

Open **[http://localhost:3000](http://localhost:3000)**. The first build downloads public packages and checksum-verified models for transcription (about 574 MB) and spoken-language detection (about 27 MB). Runtime crop guidance, local speech, and history work without an account, API key, or `.env` file. Compose keeps history in a SQLite-backed Docker volume.

On a separate phone, open the installation over HTTPS through a trusted reverse proxy. Browsers usually reserve microphone access for HTTPS and the device’s own localhost. For a fast local run with reduced capabilities, install the Python requirements and start the same server:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.server
```

The reduced local run uses browser speech where available. The Docker startup includes all voice and video dependencies.

## Try the judge demo

1. Open the language menu and select English, తెలుగు, or हिन्दी. Listen to the greeting.
2. Tap the microphone, speak, and tap it again to finish. Try “My rice leaves have brown spots,” “వరి ఆకులపై గోధుమ రంగు మచ్చలు ఉన్నాయి,” or “मेरे खेत में धान की फसल है। पत्तियों पर काले धब्बे हैं।”
3. Answer the spoken follow-up. Try “It started three days ago,” “మూడు రోజులుగా ఈ సమస్య ఉంది,” or “यह समस्या तीन दिन पहले शुरू हुई।”
4. Tap **Show your crop**, then **Take a photo**. Allow camera access and tap **Capture photo** in the live preview. You can also use the device camera, record a short video, or select a file. The app reports a limited observation from the media and keeps the preview with the conversation.
5. Ask about irrigation for the same crop or reopen the conversation from **Conversations**. Use the speaker control to replay a response.

Say “start a new conversation,” “change language,” “repeat the answer,” “stop speaking,” “go back,” “open camera,” “show previous conversations,” or “ask another question” after tapping the microphone. The help button shows the commands in the selected language. Tapping the microphone interrupts playback before recording.

### Wispr Flow

With Wispr Flow installed and enabled on the device, open **Use text**, focus the question field, and dictate with Wispr Flow’s normal device or keyboard controls. Send the text to receive the same contextual and spoken response. Wispr Flow describes this as [dictation into apps and websites](https://wisprflow.ai/android). The in-app microphone uses the configured local or browser provider. Device dictation compatibility uses the app’s standard editable field and does not require a Wispr account for other features.

## Features and limits

| Area | Behavior |
| --- | --- |
| Language | Localized interface and guidance in Telugu, Hindi, and English. The central registry includes all 22 Eighth Schedule languages and English. The remaining 20 languages show a fallback. The local microphone uses a bundled VoxLingua107 classifier to detect the spoken language by default. Replies follow each turn in Telugu, Hindi, or English without changing the interface language or losing context. The transcript’s script also guides replies from typed and dictated text. Short, ambiguous replies use the last conversation language or the selected language. The language menu can lock recognition to the selected language. Browser recognition uses a single locale per recording. Accuracy depends on dialect, background noise, and the recording. |
| Speech | Browser microphone captures a short clip. Whisper.cpp transcribes it on the app server. Device-local voices are preferred for audio output when available. eSpeak NG supplies an offline synthesized fallback in Compose. On CPU, longer or ambiguous recordings can take tens of seconds. Browser recognition is an optional provider and may send audio to the browser’s service. |
| Guidance | Explicit rules keep a crop, recognized symptoms, reported duration, location, soil, crop stage, water and fertilizer details, and recent media observations as the conversation progresses. Guidance covers common concerns and accepts crop names beyond the bundled list through follow-up. Unknown phrasing may require rewording. Crop diagnosis needs field verification. |
| Photo and video | The app decodes images and samples up to three video frames, measuring colour only within the central crop. Lighting, soil, and framing affect results. The visual analysis is unvalidated for identifying a disease or pest. Images are limited to 8 MB and video to 20 MB, 30 seconds, and about 4K. JPEG, PNG, WebP, and many browser-compatible video files are supported. HEIC may require conversion. |
| Weather | Live Open-Meteo forecasts for geocodable Indian towns. Town/district lookups and forecasts use network access. A district, state, or nearby larger town can resolve an ambiguous name. Missing upstream data produces an explicit unavailable response. |
| Mandi rates | Keyless mode takes the farmer to the official e-NAM rates dashboard after collecting crop and location. A configured data.gov.in key enables dated AGMARKNET prices when the upstream returns a matching record. The app reports no example price as live data. |
| Schemes | The PM-KISAN workflow points to official registration, status, and eligibility information. Broader schemes require their relevant government portal or service centre. |
| History | SQLite stores transcripts, timestamps, advice, extracted context and sanitized previews on the running installation. A browser cookie scopes access. Clearing cookies or switching devices can make prior conversations inaccessible. Full-size originals and raw audio are discarded after processing. |

Configuration is optional. See [`.env.example`](.env.example) for port, weather and price-provider settings. If hosting for real users, use HTTPS and an application server or reverse proxy configured for upload limits, load control, and backups. This prototype is designed for local judging and a single installation.

## Verify

```sh
.venv/bin/python -m unittest discover -s tests -v
docker compose config -q
python3 tests/runtime_smoke.py
```

The runtime smoke test requires a running Compose instance. It generates speech through the real synthesis endpoint, sends it through the real transcription endpoint, checks both turns and stored memory, and processes a generated video. Generated fixture results measure behavior under clean input conditions. To exercise the actual browser recording and playback path on a 390-pixel viewport, install Playwright for Python and use Chrome with clean WAV clips named `en-0.wav`, `en-1.wav`, `hi-0.wav`, `hi-1.wav`, `te-0.wav`, and `te-1.wav`. Record the first and second lines from the judge demo in each language.

```sh
.venv/bin/pip install playwright
.venv/bin/python tests/browser_smoke.py /path/to/wav-fixtures
```

Set `KISAN_TEST_WAV_DIR=/path/to/wav-fixtures` when running the API smoke test to use the same audio samples.

## Project structure

```text
app/
  server.py        HTTP routes, request handling and browser scoping
  store.py         Transactional SQLite conversation and image-preview storage
  advisor.py       Intent, memory, and follow-up rules
  content.py       Localized agriculture guidance and source links
  media.py         Bounded photo, video and speech processing
  services.py      Forecast and optional market providers
web/
  index.html       Single-page browser entry
  main.js          Voice-first interface and state
  speech.js        Local and browser speech providers
  languages.json   Language registry and voice preferences
  copy.js          Localized UI and command phrases
  styles.css       Responsive styling
  icons.js         Interface icons
  assets/          Logo and optimized generated photo
tests/             Application and Docker-runtime checks
Dockerfile
docker-compose.yml
requirements.txt
.env.example
IMPLEMENTATION.md
```

## Sources

- Crop guidance references [TNAU’s paddy disease guide](https://agritech.tnau.ac.in/org_farm/orgfarm_prac_agri_paddy_diseases.html) and the [NIPHM tomato IPM package](https://niphm.gov.in/IPMPackages/Tomato-R.pdf).
- Services link to [PM-KISAN](https://pmkisan.gov.in/), [e-NAM](https://www.enam.gov.in/web/dashboard/live_price) and [Open-Meteo](https://open-meteo.com/en/docs).
- Spoken-language detection uses the [VoxLingua107 ONNX export](https://huggingface.co/krut42/voice-lid-ecapa-voxlingua107). Speech uses [whisper.cpp](https://github.com/ggml-org/whisper.cpp) and [eSpeak NG](https://github.com/espeak-ng/espeak-ng). The built-in language registry follows the [Eighth Schedule](https://www.mha.gov.in/sites/default/files/2022-09/Eighth_Schedule%5B1%5D.pdf).
- The hero photograph was generated for this project. It depicts a fictional person.
