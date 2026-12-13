# Kisan Mitra

**Speak. Show. Solve.** Kisan Mitra is a voice-first agriculture assistant for small and marginal farmers in India. It was built for a livelihoods and small businesses hackathon. Farmers can describe symptoms, answer a spoken follow-up, optionally show their crop, and hear practical next steps in their language. The main flow works without an account or a form.

Many farmers need timely help identifying crop problems and deciding what to do next. Typing and reading through menus can make mobile tools difficult to use in the field.

## Start the web app

Run this command from the repository root with Docker Compose installed.

```sh
docker compose up --build
```

Open [Kisan Mitra on port 3000](http://localhost:3000). [Interactive API docs](http://localhost:3000/docs) and the [OpenAPI schema](http://localhost:3000/openapi.json) use the same origin. The FastAPI service also listens on port 8000 on the host loopback interface. The default build downloads package dependencies. It starts without an `.env` file or API keys. Conversations live in the named SQLite volume.

### Install the PWA

Open the web app in an install-capable browser and use **Install app** or the browser's **Add to Home Screen** command. Use localhost on the Docker machine or HTTPS on a remote device for installation, microphone, camera, and device location. The service worker caches only public app assets. History, media, and guidance need the running backend. Browser microphone recognition can depend on the browser vendor's online service.

For keyless recognition on the server, start the optional local speech profile.

```sh
docker compose -f docker-compose.yml -f compose.speech.yml up --build
```

The first speech build downloads about 601 MB of checksum-verified speech models and compiles whisper.cpp. This profile sends recorded audio to your own server for recognition and runs without an external speech API at runtime. For keyless replies, Kisan Mitra prefers the installed Samantha voice for English and Geeta for Telugu when available. If the device lacks a matching local voice, the backend supplies eSpeak NG audio.

### Optional Sarvam AI reply voice

Sarvam Bulbul v4 Flash speaks replies in the conversation's language. Kisan Mitra selects Pooja for Telugu and Simran for Hindi and Indian English, using their conversational voices. The PWA and Android WebView use the same playback path. [Hear Sarvam's voice samples](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/voices)

To enable it, set `TTS_PROVIDER=sarvam` and `SARVAM_API_KEY` in the backend environment, or in a local `.env` when using Compose. Apply the settings with `docker compose up -d --build`, including `-f docker-compose.yml -f compose.speech.yml` before `up` if you use local Whisper. On a deployed service, set both values in the hosting environment. The key stays on the backend. [Environment example](.env.example) · [Sarvam REST API](https://docs.sarvam.ai/api-reference/text-to-speech/convert)

With Sarvam enabled, the backend sends the text of the current spoken reply and its language to Sarvam. Playback falls back to an available device voice or eSpeak NG if synthesis fails. Set `TTS_PROVIDER=local` for an entirely keyless playback rehearsal. To check the integration, inspect `/api/config` for `speech.sarvam` and the browser's speech request for `X-Speech-Provider: sarvam` on a successful response. [Sarvam adapter](app/sarvam.py) · [Voice playback](web/speech.js)

### Optional Wispr Flow transcription

The microphone can use Wispr Flow's Voice Interface REST API when your organization has approved API access. Set `SPEECH_PROVIDER=wispr` and `WISPR_API_KEY` in your server environment or a local `.env` file and restart Compose. The key is passed only to the backend. Open a saved **Farm Profile**, then **Recognition language → Speech provider** to check or select **Wispr Flow (online)**. The unconfigured Docker demo uses the available browser, Android, or local speech provider. [Wispr API setup](https://api-docs.wisprflow.ai/quickstart) · [Environment settings](.env.example)

The app sends each recording to FastAPI. FFmpeg converts it to 16 kHz mono WAV and `app/wispr.py` sends it to Wispr with server-side authentication. Fixed mode supplies the selected language. Automatic mode supplies English, Hindi, and Telugu as candidates and uses Wispr's returned language alongside the transcript to choose the reply. Try fixed mode if automatic detection is unreliable for your speech. Kisan Mitra generates the farming guidance and reads it aloud. On a Wispr service error the same recording goes to Whisper if the local speech profile is installed. Otherwise the app directs the farmer to another speech provider or text. [Wispr REST contract](https://api-docs.wisprflow.ai/rest_api_transcribe) · [Provider adapter](app/wispr.py) · [Microphone integration](web/speech.js)

### Android APK

Download and install the demo-signed build directly. [Download Kisan Mitra APK](https://raw.githubusercontent.com/nomithareddy/kisan-mitra/refs/heads/codex/render-demo/submission/kisan-mitra.apk)

Build the test-signed APK using JDK 17, Android SDK Platform 36 and Build Tools 36.0.0. Set `ANDROID_SDK_ROOT` to the SDK location if required. The APK declares a minimum Android API level of 23.

```sh
./android/build-apk.sh
adb install -r android/build/kisan-mitra.apk
```

The app opens the hosted Kisan Mitra demo automatically. Android 1.0.2 uses the device speech recognizer inside the app and asks for microphone access on the first use. Use **Server** inside the APK to switch to another installation with a trusted HTTPS certificate. History follows the APK's own WebView session. [Hosted demo](https://kisan-mitra-928c.onrender.com)

The build writes `android/build/kisan-mitra.apk` for sideloading. For production, replace the demo signing procedure with a private release signing key. Keep signing keys outside Git.

### Host a public demo on Render

Create a Blueprint in Render and connect the GitHub branch containing `render.yaml`. The Blueprint provisions one Free Docker web service in Singapore. After a successful deploy, open its HTTPS URL in a supported browser or use **Server** in the APK to connect to your installation. [Render Blueprints](https://render.com/docs/infrastructure-as-code) · [Deployment configuration](render.yaml)

For a manual deployment from the public repository URL, create a Docker Web Service with the same Free plan and region. Set the Dockerfile path to `./docker/render.Dockerfile`, the health check to `/api/health`, and the environment variables to the values in the Blueprint. [Render Web Services](https://render.com/docs/web-services)

The hosted build serves the PWA and API from one origin. It uses browser or Android speech recognition and device voices or server-side eSpeak for keyless replies. You can enable Sarvam speech output in the hosting environment. Use the local Docker speech profile for keyless Whisper transcription. [Render Dockerfile](docker/render.Dockerfile)

Render Free idles after 15 minutes and can take about a minute to wake up. Farm profiles, chats and crop previews saved to its local SQLite storage reset when the instance sleeps, restarts, or redeploys. [Render Free limits](https://render.com/docs/free)

## Demo and feature behavior

Kisan Mitra greets you aloud in Telugu, Hindi or English using your saved language or a supported device language. It uses your name if you have saved a Farm Profile. If your browser waits for a gesture, tap **Ask Mitra** once or open a tool. Allow microphone access when your device asks. Speak from the home screen or any tool and listen for the reply. The microphone opens again automatically after each spoken response. Tap the top-bar voice control to pause, or say “stop listening” while the app is listening.

**My Farm** builds a rolling 12-month calendar from your district, water source, and crops. It uses saved planting blocks when you ask to use your Farm Profile crops. Ask “When can I harvest mango?” or “What should I check this month?” Each calendar links to its source references, weather, and the records for each crop. The pilot covers selected crops in Guntur, Krishna, and Warangal.

**Money & Records** reads back the kind, total, crop or saved field, and date before recording a transaction. Say “I paid twelve hundred rupees in wages for rice,” then “save.” You can change the amount before saving or ask “How much did I earn from rice?” Recorded sales and costs are calculated from confirmed entries in SQLite.

Open **Farm Profile** to set up the farm by voice. Choose Telugu, Hindi or English, then answer one question at a time. Kisan Mitra reads back the details and saves them after you confirm. The profile keeps total acres, field names, crops in blocks and boundary trees separately. Crop Doctor can use the saved crops to ask which plant is affected. You can edit one detail at a time. The profile uses the same browser or APK session scope and SQLite storage as conversation history.

Say the language name, for example “తెలుగు”, or say “I want Telugu”. The next profile question is spoken in the chosen language. You can tap a language at any time during this step, including while a recording is processing.

From any supported conversation, say “start a new conversation,” “change language,” “repeat the answer,” “stop speaking,” “go back,” “open camera,” “show previous conversations,” or “ask another question.” You can also say a tool name from the home screen. Tap the voice control to interrupt spoken output. The question field supports keyboard and accessibility input, including optional Wispr Flow dictation where the device offers it. [Judge demo guide](docs/demo-guide.md) · [Wispr Flow for Android](https://wisprflow.ai/android)

| Feature | Behavior |
| --- | --- |
| Voice and language | Localized UI, errors, replies, spoken follow-ups and audio in English, Telugu and Hindi. The registry includes the other 20 scheduled languages with fallback messaging. The local profile can detect spoken language. Browser and Android recognizers usually use a selected locale. Transcript script helps choose the reply language. |
| Crop, pest and farm guidance | The advisor keeps crop, symptoms, duration, stage, location, condition, rainfall, irrigation, fertilizer, pesticide and media context as farmers supply it. Local records cover ten crops. Guidance also covers seeds, soil, water, harvesting and organic practices. |
| Seasonal planning | Source-linked planting, observation, harvest and market preparation windows. The plan leaves out windows that require assured irrigation when the farmer has only rain or an uncertain supply. |
| Farm records | Spoken drafting, amount and date readback, confirmation, retry-safe saves and totals grouped by crop and named field. All calculations use integer paise. |
| Photo and video | Capture a crop photo, choose an image, or analyze up to three actual sampled video frames. The keyless assessment measures visible colours and combines them with reported symptoms. It provides preliminary observations and low-risk next steps. The optional vision provider can add observations based on the image or sampled frames. |
| Farm weather | Keyless Open-Meteo forecasts, current temperature, humidity and wind, rainfall and farm tips. Say a village or district during the weather conversation. The dashboard can also use device location with permission or a nearby town. |
| Market prices | Dated, attributed AGMARKNET rates when a data.gov.in key and market record are available. Demo prices are labelled samples. Confirm current rates with the official mandi or e-NAM before a sale. |
| Government schemes | Official sources and general application guidance for PM-KISAN, PM Fasal Bima Yojana, Kisan Credit Card and Soil Health Card. Eligibility and application status remain with the relevant authority. |
| History | Reopen or delete browser-scoped SQLite conversations, including context, advice and media previews. Replay previous advice. Original uploads and raw audio are discarded after processing. |

### Keyless demo mode

The default runs crop guidance with local rules and the bundled knowledge base. Live weather still uses Open-Meteo. A supported browser or Android speech service can handle voice input, and the optional local speech profile handles it on your server. Use the [ten demo scenarios](knowledge/scenarios.json) for questions about common crop problems and farm decisions.

## Optional AI

### OpenRouter with an Ollama fallback

Add these settings to your local `.env`, then restart Compose with `docker compose up -d --build`. Use your existing Compose overrides when restarting, including `compose.speech.yml` if you run local Whisper. Compose keeps the key in the backend environment. [Environment example](.env.example) · [OpenRouter chat API](https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion)

```dotenv
APP_MODE=auto
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=your_optional_openrouter_api_key
```

OpenRouter uses `openai/gpt-4.1-mini` by default. Set `OPENROUTER_MODEL` to use a different model that supports image inputs and JSON output. With `AI_PROVIDER=openrouter`, a missing key, request failure, or invalid reply sends the crop assessment to Ollama. If Ollama is unavailable or its reply fails validation, Kisan Mitra uses the built-in guidance. [Default OpenRouter model](https://openrouter.ai/openai/gpt-4.1-mini)

Run Ollama on a machine the backend can reach and download the default model with `ollama pull gemma3:4b`. Docker Desktop uses `http://host.docker.internal:11434` by default. Set `OLLAMA_BASE_URL` for a different reachable address, or `OLLAMA_MODEL` to use an installed vision-capable model. Setting `AI_PROVIDER=ollama` uses Ollama directly. [Ollama model](https://ollama.com/library/gemma3:4b) · [Ollama chat API](https://docs.ollama.com/api/chat)

With no explicit `AI_PROVIDER`, an OpenRouter key takes precedence over Gemini and OpenAI keys. You can select `gemini` or `openai` explicitly. `APP_MODE=demo` keeps crop advice on the built-in rules. `/api/config` identifies the configured primary provider, and a model-assisted reply records the provider that answered in `assessment.provider`.

When selected, a provider can receive the current crop report, selected context, and up to three reduced JPEG frames from an attached photo or video. The application keeps deterministic scheme, weather, price and storage operations outside model reasoning.

## Responsible use

Crop observations are preliminary. Consult a qualified local agriculture expert for serious symptoms or chemical treatment decisions. Sample mandi prices are labelled, and the official scheme authorities determine eligibility.

## Architecture

```mermaid
flowchart TD
    Phone["Browser PWA or Android APK"] --> Intake["Speech provider and camera"]
    Intake --> Gateway["FastAPI gateway"]
    Gateway --> State["Conversation rules and language"]
    State --> Tools["Crop knowledge, media, weather, schemes and markets"]
    Tools --> Answer["Localized guidance and safety"]
    Tools --> Optional["Optional OpenRouter, Ollama, Gemini or OpenAI"]
    Optional --> Answer
    Answer --> SQLite["SQLite conversation and previews"]
    Answer --> Phone
    Phone --> Speech["Device or server text to speech"]
```

The detailed architecture covers the request flow, Android permissions, Docker services, and SQLite storage. [Architecture](docs/architecture.md)

```text
android/              Android activity, resources and reproducible APK build
app/                  FastAPI, SQLite, speech, advisor, planner and farm records
docker/               Nginx proxy and React frontend build image
frontend/             React, TypeScript, Vite, Tailwind, Lucide and PWA shell
knowledge/            Crop references, district calendars, schemes and demo scenarios
web/                  Shared browser voice, camera, locale and chat controller
tests/                Pytest, browser and real-media smoke tests
docs/architecture.md  Deployment, data flows, permissions and API reference
docs/demo-guide.md    Judge walkthrough and language examples
docker-compose.yml    Keyless default with frontend on port 3000
compose.speech.yml    Optional server transcription and language detection
```

The main API routes are documented by [Swagger UI](http://localhost:3000/docs) and work through `/api/`. Chat and history use JSON. Upload and transcription endpoints take raw media bodies with documented query parameters. The browser's session cookie scopes conversation and preview access.

## Verify

See the [finale readiness audit](docs/hackathon-readiness.md), [judge rehearsal](docs/demo-guide.md), [clickable C1–C4 architecture](docs/architecture-c4.html), and [project next steps](docs/next-steps.md). The pitch is available as [PowerPoint](submission/kisan-mitra-finale-pitch.pptx) and [PDF](submission/kisan-mitra-finale-pitch.pdf).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
docker compose config -q
.venv/bin/python tests/pwa_smoke.py
.venv/bin/python tests/farm_profile_smoke.py
.venv/bin/python tests/hands_free_smoke.py
.venv/bin/python tests/farm_tools_smoke.py
.venv/bin/python tests/browser_smoke.py --camera
```

After starting Compose with the optional speech profile, run the tests below. Record the paired prompts from the judge guide as `en-0.wav`, `en-1.wav`, `hi-0.wav`, `hi-1.wav`, `te-0.wav` and `te-1.wav`. Set `KISAN_URL` to override localhost and `COMPOSE_PROJECT_NAME` if you used a named project. Use desktop Chrome for the Playwright checks.

```sh
KISAN_TEST_WAV_DIR=/path/to/fixtures .venv/bin/python tests/runtime_smoke.py
.venv/bin/python tests/browser_smoke.py /path/to/fixtures
```

Clean audio fixtures verify actual recognition and playback through the optional profile in English, Telugu and Hindi. Default browser recognition is exercised with a test stub. Photo preview, capture, permissions and fallback use controlled browser camera sources. The packaged Android app installed and launched on a Pixel emulator. An emulator-only HTTPS build also exercised native camera permission, capture and upload, and the approximate location permission prompt.

The Wispr regression tests exercise opt-in, actual FFmpeg conversion, the outbound request schema, application reply language, and failure handling with a mocked Wispr response. Install FFmpeg on the test host to run the conversion cases. Verifying live API transcription and language accuracy requires an approved Wispr account and real speech in each language.

## Known limitations

- Browser and Android speech availability varies by provider, installed voices, device locale and network. Physical-phone camera and microphone verification is still needed.
- Browser autoplay rules can require one tap. Listening pauses while picking media, while typing, or when the app is hidden. After repeated silence, tap a tool or use the voice control to resume listening.
- The district calendar uses month-level estimates for selected crops. Farm variety, local advice, water and weather determine field timing. Recorded balance reflects entered transactions and depends on their completeness.
- Keyless photo and video analysis uses limited colour and text evidence. A photo alone cannot reliably establish crop type, pathogen or severity. Some formats such as HEIC require conversion. Images are capped at 8 MB. Video is capped at 20 MB and 30 seconds.
- Weather requires network access, and location matching is approximate. The keyless price examples are illustrative. Live market rates require a key. The optional model adapters require valid credentials or a reachable Ollama server for a live test.
- Conversation history is scoped to each browser or WebView session. Offline PWA mode displays the app shell. Guidance, history and media previews require the running backend.

## Future enhancements

- Test speech with more regional accents and real farm recordings, and expand verified language and crop coverage.
- Explore local draft storage for farmers who lose network access during a conversation.

Crop references are listed in [the knowledge base](knowledge/crops.json). Scheme sources are listed in [government scheme records](knowledge/schemes.json). Weather comes from [Open-Meteo](https://open-meteo.com/en/docs), and live commodity records come from [data.gov.in](https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi). The theme illustrations are bundled with the app. [Theme and asset details](docs/architecture.md#mobile-theme)
