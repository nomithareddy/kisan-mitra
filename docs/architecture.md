# Kisan Mitra architecture

Open the [interactive C1–C4 architecture](architecture-c4.html) in a browser. Select a C1 node, a container, and then a component to see its code-level flow, including speech, retrieval, and optional AI.

Kisan Mitra uses one web application and one API. The browser can install the web app as a PWA. The Android APK opens the hosted demo in a Java WebView by default and adds access to supported Android speech, camera, file picker, and location features. Users can choose another HTTPS installation with the **Server** button. Startup and test instructions are in the [README](../README.md).

## Deployment topology

```mermaid
flowchart LR
    Browser["Browser or installed PWA"]
    APK["Android APK"]
    TLS["Hosting HTTPS reverse proxy"]
    Web["Nginx and built PWA"]
    API["FastAPI"]
    Store[("SQLite conversations volume")]
    Media["Speech and media processing"]
    Wispr["Optional Wispr Flow STT"]
    Advisor["Advisor and crop knowledge"]
    Services["Weather and market services"]
    Model["Optional vision and text provider"]

    Browser -->|Localhost| Web
    Browser -->|Hosted HTTPS| TLS
    APK -->|HTTPS| TLS
    TLS --> Web
    Web -->|Same-origin API requests| API
    API --> Store
    API --> Media
    Media -->|Configured Wispr transcription| Wispr
    API --> Advisor
    Advisor --> Services
    Advisor -->|Optional crop assessment| Model
```

- The `kisan-mitra` Compose service builds the React and TypeScript shell with Vite, serves it with Nginx, and proxies the API and OpenAPI documentation to the `backend` service. The browser uses one origin on port 3000 by default. [Compose configuration](../docker-compose.yml) · [Nginx configuration](../docker/nginx.conf)
- FastAPI listens on port 8000 inside Docker. Compose also publishes that port on the host's loopback interface. The health check uses `/api/health`, and conversation data persists in the named `conversations` volume. [Compose configuration](../docker-compose.yml)
- The default image includes FFmpeg and eSpeak NG. The optional speech override builds a server with whisper.cpp and a spoken-language detection model. The initial model downloads happen at build time. [Backend Dockerfile](../Dockerfile) · [Speech override](../compose.speech.yml)
- Hosted mobile access requires a reachable HTTPS origin with a trusted certificate. Configure TLS at the hosting reverse proxy and forward the original scheme to Nginx so FastAPI can set the Secure cookie flag for HTTPS requests. [Nginx configuration](../docker/nginx.conf) · [Android activity](../android/src/in/kisanmitra/app/MainActivity.java)

## From speech to a reply

1. The web client reads the language registry and speech capabilities from `/api/languages` and `/api/config`. A supported device preference takes priority, followed by the server setting. The default order is local Whisper, Android's speech activity, then browser speech recognition where available. The server offers Wispr when `SPEECH_PROVIDER=wispr`, `WISPR_API_KEY`, and FFmpeg are configured. Wispr authenticates the key on each transcription.
2. The client records a short clip for either server-side provider and sends it to `/api/speech/transcribe` on the same origin. FFmpeg normalizes the clip to 16 kHz mono PCM WAV. Whisper can use the optional local language detector. Wispr receives the clip and language candidates over HTTPS. If the Wispr request fails, the backend reuses the WAV with Whisper when installed. The response includes the provider that handled the clip and any reported language. Browser and Android recognizers supply transcripts from their own services. [Server processing](../app/media.py) · [Wispr REST adapter](../app/wispr.py)
3. The client handles navigation commands such as reopening history. It sends farming questions to the conversation API. FastAPI checks the request and chooses the reply language using transcript script, recognition metadata, and the conversation's language preference. English, Telugu, and Hindi have end-to-end guidance. The remaining scheduled languages display fallback messaging.
4. The advisor reads previous conversation state, classifies the request, and extracts farm context. It asks for missing information or returns guidance from the local knowledge base, scheme records, or a weather or market service. For supported crop assessments, an optional model can add preliminary observations and select actions from a predefined list. Invalid model responses and provider errors fall back to local guidance.
5. FastAPI saves the turn and returns the new conversation state. The client displays the response and uses the reply's language for playback. When `TTS_PROVIDER=sarvam` and `SARVAM_API_KEY` are configured, `/api/speech?provider=sarvam` uses Bulbul to synthesize an MP3. Playback falls back to a matching device voice or to `/api/speech`, which uses eSpeak NG and FFmpeg. The cloud request carries the text to be spoken, the locale and the voice settings. The client opens the microphone again after playback ends. [Sarvam adapter](../app/sarvam.py) · [Playback controller](../web/speech.js)

The spoken language picker matches the requested language name, including regional spellings and transcription variants from the shared registry. Browser and Android recognizers can supply alternative transcripts. On the local speech server, `purpose=language-choice` lets Whisper retry the same recording under the enabled locales when the first transcript misses the name. An ambiguous request prompts the farmer to try again or tap a language. [Language registry](../web/languages.json)

The React shell provides navigation, the weather panel, and install controls. The shared web modules handle chat, recognition, speech playback, and the camera. [React shell](../frontend/src/main.tsx) · [Web controller](../web/main.js) · [Speech providers](../web/speech.js) · [API](../app/server.py) · [Advisor](../app/advisor.py)

### Hands-free conversation

The web controller starts a foreground voice session and greets the farmer in the saved or device language. A browser can require one gesture to unlock playback. The session follows the farmer from home to each tool. The server recorder uses silence to end a turn, the browser follows the recognizer’s end event, and the APK uses Android’s inline `SpeechRecognizer` behind an origin-scoped message channel. Playback completes before the microphone reopens. Media selection, text entry and hidden pages suspend recording. Repeated silence stops idle recording, and the voice control or a spoken stop command ends the session. [Voice controller](../web/main.js) · [Speech providers](../web/speech.js) · [Android bridge](../android/src/in/kisanmitra/app/MainActivity.java)

### My Farm and Money & Records

My Farm resolves district, crop names, and water source from successive answers. It combines explicit planning preferences with planting blocks from Farm Profile and computes 12 rolling months from cited extension references. The rainfed path skips windows that need dependable irrigation. Month views and spoken replies distinguish sowing, scouting, harvest checks, and market preparation. [Calendar rules](../app/farm_plan.py) · [District references](../knowledge/crop_calendar.json)

Money & Records interprets a voice transcript into a draft. It rejects multiple amounts, per-unit prices, and ambiguous dates. The interface reads the amount, date, kind, and scope before confirmation. SQLite stores integer paise, isolates the ledger by browser, and accepts retries with the same entry ID and contents without duplicating the transaction. The API totals recorded sales and costs and groups them by crop and field. [Record parser](../app/farm_records.py) · [Storage](../app/store.py)

### Mobile theme

The theme follows the user-provided light and dark Stitch layouts. One local preference controls both palettes and falls back to the system setting. The PWA caches the locally bundled Afacad Flux and Instrument Sans fonts, tool illustrations, and app shell. The nearby illustration comes from the supplied archive. The other card images were generated as a single sprite with built-in ImageGen. [Theme styles](../web/theme.css) · [Illustration sprite](../frontend/public/assets/farm-card-illustrations.webp) · [Font licenses](../frontend/public/assets/licenses)

<details>
<summary>Illustration prompt</summary>

Use case: product-mockup. Generate one square 3 by 3 image sprite sheet for Kisan Mitra, a voice-first farming app. Nine equal edge-to-edge square cells, exactly three columns and three rows, no gaps, no outer margins. In each cell place a single recognizable object at the center with generous whitespace on a solid softly lit pastel studio backdrop. Realistic tactile miniature product photography, slightly elevated front angle, soft shadows. The cells in reading order are (1) two green crop leaves and a small magnifying lens on sage, (2) miniature rows of green paddy fields on soft mint, (3) rain cloud, sun and raindrops miniature on pastel blue, (4) a wicker produce basket holding tomatoes, peppers and grain on cream, (5) an Indian farmer's khaki account notebook and a couple of unmarked brass coins on terracotta blush, (6) stacked official-looking paper sheets and a simple green stamped circle with no legible writing on pale eucalyptus, (7) closed brown farm journal with a small clock on lavender grey, (8) a small watering can and sprouting leaves on pale jade, (9) a small soil cross-section with a sprout on warm sand. Keep tint edges cleanly aligned with exact grid boundaries for CSS background positioning. No text, letters, numbers, labels, logos, border strokes, icons floating outside their cell, or UI chrome. Square canvas.

</details>

## Photo, video, and external data

| Input or lookup | Processing |
| --- | --- |
| Crop photo or short video | Pillow decodes images. FFmpeg extracts up to three frames from a short video. The local assessment combines colour measurements with the farmer's reported symptoms. Results are preliminary. A conversation attachment stores one JPEG preview and derived evidence. |
| Optional AI crop assessment | The configured OpenRouter, Ollama, Gemini, or OpenAI endpoint can receive the current report text, selected crop context, a crop reference, and up to three reduced JPEGs. OpenRouter failure or invalid output falls through to Ollama, with built-in guidance as the final fallback. The adapter validates both replies against the same action and uncertainty rules. |
| Farm weather | The backend calls Open-Meteo using a place name or rounded coordinates. The weather panel asks permission before using device location. |
| Mandi rates | The backend fetches attributed AGMARKNET records when it has a market API key and a matching result. Sample prices are explicitly labelled. |
| Government schemes | Responses use local scheme records and link to official sources. |

Default crop guidance runs with local rules and knowledge. Set `APP_MODE=demo` to keep AI providers disabled when the environment has credentials. When OpenRouter is selected, Ollama receives the same bounded request if the key is absent or OpenRouter fails. A successful model reply identifies the answering provider in `assessment.provider`. Live weather and browser or device speech can still depend on their own services. [Media processing](../app/media.py) · [AI adapter](../app/intelligence.py) · [Weather and markets](../app/services.py) · [Knowledge base](../knowledge)

## Storage, permissions, and offline behavior

- SQLAlchemy uses SQLite at `/data/conversations.sqlite3` in the default Docker deployment. An HTTP-only, SameSite Strict cookie scopes each browser's conversations and previews. Android has a separate WebView cookie store. Deleting a conversation removes its SQLite records and previews together. A per-conversation revision prevents concurrent updates from silently overwriting each other. [Storage](../app/store.py) · [Session middleware](../app/server.py)
- Farm Profile uses the same browser scope and a separate SQLite record. The interview parses individual answers into a draft. Confirmation checks the profile revision and saves the agreed details. A selected language supplies the recognition locale by default. Automatic recognition remains a selectable provider setting. Crop Doctor reads saved crops when it needs to ask which crop is affected. [Farm Profile](../app/farm_profile.py)
- The server persists transcripts, advice, extracted context, and reduced attachment previews. Original audio and media are discarded after server processing. Android can temporarily stage camera captures in its app cache. [Media processing](../app/media.py) · [Android capture provider](../android/src/in/kisanmitra/app/CaptureProvider.java)
- When Wispr is selected, the UI identifies online transcription before recording. The backend sends audio, language settings, and a static app identifier to Wispr. The operator supplies the API key to the backend environment. [Wispr request schema](https://api-docs.wisprflow.ai/request_schema) · [Environment settings](../.env.example)
- The Android WebView restricts in-app navigation and its speech bridge to the configured HTTPS origin. Camera, microphone, and approximate location access are checked against Android permissions. [Android activity](../android/src/in/kisanmitra/app/MainActivity.java)
- The service worker caches public build assets for the offline shell. History, advice, and media previews come from the running API. [Service worker](../frontend/src/sw.template.js)

## API entry points

Use [Swagger UI](http://localhost:3000/docs) or the [OpenAPI schema](http://localhost:3000/openapi.json) on a running instance for request bodies and response details.

| Operation | Endpoint |
| --- | --- |
| Health, capabilities, and language registry | `GET /api/health`, `GET /api/config`, `GET /api/languages` |
| Create, list, reopen, and delete conversations | `POST /api/conversations`, `GET /api/conversations`, `GET /api/conversations/{identifier}`, `DELETE /api/conversations/{identifier}` |
| Submit a question | `POST /api/conversations/{identifier}/turns` or `POST /api/chat` |
| Attach or display media | `POST /api/conversations/{identifier}/media` or `POST /api/media/upload`, `GET /api/media/{identifier}` |
| Read, prepare or save a farm profile | `GET /api/farm-profile`, `POST /api/farm-profile/answer`, `POST /api/farm-profile` |
| Read or refine the farm calendar | `GET /api/farm-plan`, `POST /api/farm-plan` |
| Interpret a record, save it, see totals, or delete it | `POST /api/farm-records/interpret`, `POST /api/farm-records`, `GET /api/farm-records`, `DELETE /api/farm-records/{identifier}` |
| Analyze media directly | `POST /api/analyze/image`, `POST /api/analyze/video` |
| Transcription and speech playback | `POST /api/speech/transcribe`, `POST /api/speech` |
| Agriculture data and demo scenarios | `GET /api/weather`, `GET /api/market-prices`, `GET /api/schemes`, `GET /api/demo-scenarios` |
