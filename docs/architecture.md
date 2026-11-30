# Kisan Mitra architecture

Kisan Mitra uses one web application and one API. The browser can install the web app as a PWA. The Android APK opens the same app in a Java WebView and adds access to supported Android speech, camera, file picker, and location features. Startup and test instructions are in the [README](../README.md).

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
5. FastAPI saves the turn and returns the new conversation state. The client displays the response and speaks it using a matching device voice when available or the `/api/speech` endpoint, which synthesizes MP3 audio with eSpeak NG and FFmpeg.

The React shell provides navigation, the weather panel, and install controls. The shared web modules handle chat, recognition, speech playback, and the camera. [React shell](../frontend/src/main.tsx) · [Web controller](../web/main.js) · [Speech providers](../web/speech.js) · [API](../app/server.py) · [Advisor](../app/advisor.py)

## Photo, video, and external data

| Input or lookup | Processing |
| --- | --- |
| Crop photo or short video | Pillow decodes images. FFmpeg extracts up to three frames from a short video. The local assessment combines colour measurements with the farmer's reported symptoms. Results are preliminary. A conversation attachment stores one JPEG preview and derived evidence. |
| Optional AI crop assessment | The selected Gemini, OpenAI, or Ollama endpoint can receive the current report text, selected crop context, a crop reference, and up to three reduced JPEGs. The adapter validates the response and uses predefined actions for recommendations. |
| Farm weather | The backend calls Open-Meteo using a place name or rounded coordinates. The weather panel asks permission before using device location. |
| Mandi rates | The backend fetches attributed AGMARKNET records when it has a market API key and a matching result. Sample prices are explicitly labelled. |
| Government schemes | Responses use local scheme records and link to official sources. |

Default crop guidance runs with local rules and knowledge. Set `APP_MODE=demo` to keep AI providers disabled when the environment has credentials. Live weather and browser or device speech can still depend on their own services. [Media processing](../app/media.py) · [AI adapter](../app/intelligence.py) · [Weather and markets](../app/services.py) · [Knowledge base](../knowledge)

## Storage, permissions, and offline behavior

- SQLAlchemy uses SQLite at `/data/conversations.sqlite3` in the default Docker deployment. An HTTP-only, SameSite Strict cookie scopes each browser's conversations and previews. Android has a separate WebView cookie store. Deleting a conversation removes its SQLite records and previews together. A per-conversation revision prevents concurrent updates from silently overwriting each other. [Storage](../app/store.py) · [Session middleware](../app/server.py)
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
| Analyze media directly | `POST /api/analyze/image`, `POST /api/analyze/video` |
| Transcription and speech playback | `POST /api/speech/transcribe`, `POST /api/speech` |
| Agriculture data and demo scenarios | `GET /api/weather`, `GET /api/market-prices`, `GET /api/schemes`, `GET /api/demo-scenarios` |
