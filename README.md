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

The first speech build downloads about 601 MB of checksum-verified speech models and compiles whisper.cpp. This profile sends recorded audio to your own server for recognition and runs without an external speech API at runtime. For replies, Kisan Mitra prefers the installed Samantha voice for English and Geeta for Telugu when available. If the device lacks a matching local voice, the backend supplies eSpeak NG audio.

### Optional Wispr Flow transcription

The microphone can use Wispr Flow's Voice Interface REST API when your organization has approved API access. Set `SPEECH_PROVIDER=wispr` and `WISPR_API_KEY` in your server environment or a local `.env` file and restart Compose. The key is passed only to the backend. On the app, open **Language → Recognition language → Speech provider** to check or select **Wispr Flow (online)**. The unconfigured Docker demo uses the available browser, Android, or local speech provider. [Wispr API setup](https://api-docs.wisprflow.ai/quickstart) · [Environment settings](.env.example)

The app sends each recording to FastAPI. FFmpeg converts it to 16 kHz mono WAV and `app/wispr.py` sends it to Wispr with server-side authentication. Fixed mode supplies the selected language. Automatic mode supplies English, Hindi, and Telugu as candidates and uses Wispr's returned language alongside the transcript to choose the reply. Try fixed mode if automatic detection is unreliable for your speech. Kisan Mitra generates the farming guidance and reads it aloud. On a Wispr service error the same recording goes to Whisper if the local speech profile is installed. Otherwise the app directs the farmer to another speech provider or text. [Wispr REST contract](https://api-docs.wisprflow.ai/rest_api_transcribe) · [Provider adapter](app/wispr.py) · [Microphone integration](web/speech.js)

### Android APK

Download and install the demo-signed build directly. [Download Kisan Mitra APK](https://raw.githubusercontent.com/nomithareddy/kisan-mitra/main/submission/kisan-mitra.apk)

Build the test-signed APK using JDK 17, Android SDK Platform 36 and Build Tools 36.0.0. Set `ANDROID_SDK_ROOT` to the SDK location if required. The APK declares a minimum Android API level of 23.

```sh
./android/build-apk.sh
adb install -r android/build/kisan-mitra.apk
```

Open the app and enter a reachable **HTTPS origin** for your Kisan Mitra installation. The APK shares the web UI, backend, and available speech providers. Android device speech and WebView microphone access depend on device support and permission. The phone must trust the server's TLS certificate. History follows the APK's own WebView session. The build writes `android/build/kisan-mitra.apk` for sideloading. For production, replace the demo signing procedure with a private release signing key. Keep signing keys outside Git.

### Host a public demo on Render

Create a Blueprint in Render and connect the GitHub branch containing `render.yaml`. The Blueprint provisions one Free Docker web service in Singapore. After a successful deploy, open its HTTPS URL in a supported browser or enter it in the Android APK. [Render Blueprints](https://render.com/docs/infrastructure-as-code) · [Deployment configuration](render.yaml)

For a manual deployment from the public repository URL, create a Docker Web Service with the same Free plan and region. Set the Dockerfile path to `./docker/render.Dockerfile`, the health check to `/api/health`, and the environment variables to the values in the Blueprint. [Render Web Services](https://render.com/docs/web-services)

The hosted build serves the PWA and API from one origin. It uses browser or Android speech recognition and server-side eSpeak for spoken replies. It starts without API keys. Use the local Docker speech profile for keyless Whisper transcription. [Render Dockerfile](docker/render.Dockerfile)

Render Free idles after 15 minutes and can take about a minute to wake up. Its SQLite chats and stored crop previews reset when the instance sleeps, restarts, or redeploys. [Render Free limits](https://render.com/docs/free)

## Demo and feature behavior

See the [two-to-three-minute judge guide](docs/demo-guide.md) for realistic spoken prompts and the camera flow. From any supported conversation, say “start a new conversation,” “change language,” “repeat the answer,” “stop speaking,” “go back,” “open camera,” “show previous conversations,” or “ask another question.” Tap the microphone to interrupt spoken output. The question field supports keyboard and accessibility input, including optional [Wispr Flow dictation](https://wisprflow.ai/android) where the device offers it.

| Feature | Behavior |
| --- | --- |
| Voice and language | Localized UI, errors, replies, spoken follow-ups and audio in English, Telugu and Hindi. The registry includes the other 20 scheduled languages with fallback messaging. The local profile can detect spoken language. Browser and Android recognizers usually use a selected locale. Transcript script helps choose the reply language. |
| Crop, pest and farm guidance | The advisor keeps crop, symptoms, duration, stage, location, condition, rainfall, irrigation, fertilizer, pesticide and media context as farmers supply it. Local records cover ten crops. Guidance also covers seeds, soil, water, harvesting and organic practices. |
| Photo and video | Capture a crop photo, choose an image, or analyze up to three actual sampled video frames. The keyless assessment measures visible colours and combines them with reported symptoms. It provides preliminary observations and low-risk next steps. The optional vision provider can add observations based on the image or sampled frames. |
| Farm weather | Keyless Open-Meteo forecasts, current temperature, humidity and wind, rainfall and farm tips. Say a village or district during the weather conversation. The dashboard can also use device location with permission or a nearby town. |
| Market prices | Dated, attributed AGMARKNET rates when a data.gov.in key and market record are available. Demo prices are labelled samples. Confirm current rates with the official mandi or e-NAM before a sale. |
| Government schemes | Official sources and general application guidance for PM-KISAN, PM Fasal Bima Yojana, Kisan Credit Card and Soil Health Card. Eligibility and application status remain with the relevant authority. |
| History | Reopen or delete browser-scoped SQLite conversations, including context, advice and media previews. Replay previous advice. Original uploads and raw audio are discarded after processing. |

### Keyless demo mode

The default runs crop guidance with local rules and the bundled knowledge base. Live weather still uses Open-Meteo. A supported browser or Android speech service can handle voice input, and the optional local speech profile handles it on your server. Use the [ten demo scenarios](knowledge/scenarios.json) for questions about common crop problems and farm decisions.

## Optional AI

Configure an `OPENAI_API_KEY` or `GEMINI_API_KEY` in the server environment. If both are available, `AI_PROVIDER` selects one. Set `AI_PROVIDER=ollama` and `OLLAMA_BASE_URL` for a reachable Ollama server with a compatible model. `APP_MODE=demo` explicitly keeps all crop guidance local. Use the values and examples in [`.env.example`](.env.example). The frontend indicates available AI mode and labels individual responses that used a model or fell back to local guidance. Model keys stay on the backend.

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
    Tools --> Optional["Optional Gemini, OpenAI or Ollama"]
    Optional --> Answer
    Answer --> SQLite["SQLite conversation and previews"]
    Answer --> Phone
    Phone --> Speech["Device or server text to speech"]
```

The detailed architecture covers the request flow, Android permissions, Docker services, and SQLite storage. [Architecture](docs/architecture.md)

```text
android/              Android activity, resources and reproducible APK build
app/                  FastAPI, SQLAlchemy, speech, advisor and domain providers
docker/               Nginx proxy and React frontend build image
frontend/             React, TypeScript, Vite, Tailwind, Lucide and PWA shell
knowledge/            Crop references, scheme records and ten demo scenarios
web/                  Shared browser voice, camera, locale and chat controller
tests/                Pytest, browser and real-media smoke tests
docs/architecture.md  Deployment, data flows, permissions and API reference
docs/demo-guide.md    Judge walkthrough and language examples
docker-compose.yml    Keyless default with frontend on port 3000
compose.speech.yml    Optional server transcription and language detection
```

The main API routes are documented by [Swagger UI](http://localhost:3000/docs) and work through `/api/`. Chat and history use JSON. Upload and transcription endpoints take raw media bodies with documented query parameters. The browser's session cookie scopes conversation and preview access.

## Verify

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
docker compose config -q
.venv/bin/python tests/pwa_smoke.py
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
- Keyless photo and video analysis uses limited colour and text evidence. A photo alone cannot reliably establish crop type, pathogen or severity. Some formats such as HEIC require conversion. Images are capped at 8 MB. Video is capped at 20 MB and 30 seconds.
- Weather requires network access, and location matching is approximate. The keyless price examples are illustrative. Live market rates require a key. The optional model adapters require valid credentials or a reachable Ollama server for a live test.
- Conversation history is scoped to each browser or WebView session. Offline PWA mode displays the app shell. Guidance, history and media previews require the running backend.

## Future enhancements

- Test speech with more regional accents and real farm recordings, and expand verified language and crop coverage.
- Explore local draft storage for farmers who lose network access during a conversation.

Crop references are listed in [the knowledge base](knowledge/crops.json). Scheme sources are listed in [government scheme records](knowledge/schemes.json). Weather comes from [Open-Meteo](https://open-meteo.com/en/docs), and live commodity records come from [data.gov.in](https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi). The hero image was generated for this project and depicts a fictional person.
