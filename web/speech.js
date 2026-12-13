export class SpeechError extends Error {}

const REPLY_VOICES = {en: "Samantha", te: "Geeta"};

function finishOnPause(context, stream, finish) {
  if (context?.state !== "running") return null;
  const input = context.createMediaStreamSource(stream);
  const analyser = context.createAnalyser();
  input.connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  const started = performance.now();
  let lastSpeech = null;
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const level = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
    const now = performance.now();
    if (level > 0.016) lastSpeech = now;
    const silent = lastSpeech === null ? now - started > 12_000 : now - lastSpeech > 1_350;
    if (silent) finish(lastSpeech !== null);
  }, 100);
  return () => {
    clearInterval(timer);
    input.disconnect();
    analyser.disconnect();
  };
}

class RecordedRecognition {
  constructor(provider, context) {
    this.provider = provider;
    this.context = context;
    this.cancelled = false;
  }

  async run(language, update, {fallback, languageChoice}) {
    this.cancelled = false;
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    const release = () => stream.getTracks().forEach(track => track.stop());
    if (this.cancelled) {
      release();
      throw new SpeechError("cancelled");
    }
    try {
      const recorder = new MediaRecorder(stream);
      const chunks = [];
      const recording = new Promise((resolve, reject) => {
        recorder.ondataavailable = event => {
          if (event.data.size) chunks.push(event.data);
        };
        recorder.onerror = () => reject(new SpeechError("decode"));
        recorder.onstop = () => resolve(new Blob(chunks, {type: recorder.mimeType}));
      });
      this.finish = () => {
        if (recorder.state !== "inactive") recorder.stop();
      };
      recorder.start();
      update("listening");
      const timer = setTimeout(this.finish, 28_000);
      let stopPauseTimer;
      let blob;
      let quiet = false;
      try {
        stopPauseTimer = finishOnPause(this.context, stream, heard => {
          quiet = !heard;
          this.finish();
        });
        blob = await recording;
      } finally {
        stopPauseTimer?.();
        clearTimeout(timer);
        release();
        this.finish = null;
      }
      if (this.cancelled) throw new SpeechError("cancelled");
      if (quiet || !blob.size) throw new SpeechError("noSpeech");
      update("transcribing");
      this.controller = new AbortController();
      const query = new URLSearchParams({language, fallback, provider: this.provider});
      if (languageChoice) query.set("purpose", "language-choice");
      const response = await fetch(`/api/speech/transcribe?${query}`, {
        method: "POST", body: blob, signal: this.controller.signal,
      });
      const data = await response.json();
      if (!response.ok) throw new SpeechError(data.error);
      return data;
    } finally {
      release();
      this.controller = null;
    }
  }

  stop() { this.finish?.(); }
  cancel() {
    this.cancelled = true;
    this.stop();
    this.controller?.abort();
  }
}

class BrowserRecognition {
  constructor() {
    this.Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    this.supported = Boolean(this.Recognition);
  }

  run(locale, update, {languageChoice}) {
    return new Promise((resolve, reject) => {
      const recognition = new this.Recognition();
      this.recognition = recognition;
      recognition.lang = locale;
      recognition.interimResults = true;
      if (languageChoice) recognition.maxAlternatives = 4;
      const finals = [];
      const settle = (handler, value) => {
        if (this.recognition === recognition) this.recognition = null;
        handler(value);
      };
      recognition.onstart = () => update("listening");
      recognition.onresult = event => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i];
          if (result.isFinal) finals[i] = Array.from(result, option => option.transcript);
          else interim += result[0].transcript;
        }
        update("listening", [...finals.map(options => options[0]), interim].join(" ").trim());
      };
      recognition.onerror = event => {
        const reason = {"not-allowed": "permission", "service-not-allowed": "permission",
          "no-speech": "noSpeech", aborted: "cancelled", network: "voiceUnavailable",
          "audio-capture": "voiceUnavailable", "language-not-supported": "voiceUnavailable"}[event.error];
        settle(reject, new SpeechError(reason || "error"));
      };
      recognition.onend = () => settle(resolve, {
        text: finals.map(options => options[0]).join(" ").trim(),
        alternatives: languageChoice && finals.length === 1 ? finals[0].slice(1) : [],
        language: null, provider: "browser",
      });
      try {
        recognition.start();
      } catch {
        settle(reject, new SpeechError("voiceUnavailable"));
      }
    });
  }

  cancel() { this.recognition?.abort(); }
}

let androidPort;
let androidReply;
let androidInline = false;

window.addEventListener("message", event => {
  if (event.data !== "kisan-native-v1" || !event.ports[0]) return;
  androidPort?.close();
  androidReply?.({error: "cancelled"});
  androidPort = event.ports[0];
  androidInline = false;
  androidPort.onmessage = ({data}) => {
    try {
      const message = JSON.parse(data);
      if (message.inline) androidInline = true;
      else androidReply?.(message);
    } catch {
      androidReply?.({error: "voiceUnavailable"});
    }
  };
  androidPort.postMessage("ready");
  androidPort.postMessage("capabilities");
  window.dispatchEvent(new Event("kisan:speech-ready"));
});

class AndroidRecognition {
  run(locale, update, {languageChoice}) {
    return new Promise((resolve, reject) => {
      this.port = androidPort;
      const finish = result => {
        if (result.listening === true) return update("listening");
        clearTimeout(timeout);
        if (androidReply === finish) androidReply = null;
        this.finish = null;
        if (result.error) reject(new SpeechError(result.error));
        else resolve({
          text: String(result.text || ""),
          alternatives: languageChoice && Array.isArray(result.alternatives)
            ? result.alternatives.filter(value => typeof value === "string") : [],
          language: null, provider: "android",
        });
      };
      const timeout = setTimeout(() => {
        this.send("cancel");
        finish({error: "noSpeech"});
      }, 35_000);
      androidReply = finish;
      this.finish = finish;
      try {
        this.port.postMessage(locale);
        if (!androidInline) update("listening");
      } catch {
        finish({error: "voiceUnavailable"});
      }
    });
  }

  send(message) {
    if (!androidInline || this.port !== androidPort || !this.finish) return;
    try { this.port.postMessage(message); }
    catch { /* The activity can close the channel before the page gets notified. */ }
  }

  cancel() {
    this.send("cancel");
    this.finish?.({error: "cancelled"});
  }
}

export class Speech {
  constructor(capabilities, onSpeaking, onPlaybackError) {
    this.capabilities = capabilities;
    this.canRecord = Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
    this.browser = new BrowserRecognition();
    this.onSpeaking = onSpeaking;
    this.onPlaybackError = onPlaybackError;
  }

  choices() {
    return [
      ...(this.canRecord && this.capabilities.transcribe ? ["local"] : []),
      ...(androidPort ? ["android"] : []),
      ...(this.browser.supported ? ["browser"] : []),
      ...(this.canRecord && this.capabilities.wispr ? ["wispr"] : []),
    ];
  }

  async listen(language, locale, provider, update, {fallback, pauseDetection = false, languageChoice = false}) {
    const choices = this.choices();
    const selected = choices.includes(provider) ? provider : choices[0];
    if (!selected) throw new SpeechError("voiceUnavailable");
    const active = {
      local: () => new RecordedRecognition("local", pauseDetection ? this.context : null),
      android: () => new AndroidRecognition(),
      browser: () => new BrowserRecognition(),
      wispr: () => new RecordedRecognition("wispr", pauseDetection ? this.context : null),
    }[selected]();
    this.active = active;
    try {
      return await active.run(active instanceof RecordedRecognition ? language : locale, update, {fallback, languageChoice});
    } catch (error) {
      if (error.name === "NotAllowedError") throw new SpeechError("permission");
      if (error.name === "NotFoundError" || error.name === "NotReadableError") throw new SpeechError("voiceUnavailable");
      throw error;
    } finally {
      if (this.active === active) this.active = null;
    }
  }

  cancel() { this.active?.cancel(); }
  get playing() { return Boolean(this.playback); }
  get nativeDialog() { return this.active instanceof AndroidRecognition && !androidInline; }

  prepare() {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (Context) this.context ??= new Context();
    return this.context?.state === "running";
  }

  unlock() {
    if (!this.prepare() && this.context) void this.context.resume().catch(() => {});
  }

  halt() {
    this.playback?.abort();
    this.playback = null;
    this.node?.stop();
    this.node = null;
    if (window.speechSynthesis?.speaking || window.speechSynthesis?.pending) window.speechSynthesis.cancel();
    this.onSpeaking(false);
  }

  nativeVoice(language, locale) {
    const voices = window.speechSynthesis?.getVoices() || [];
    const matching = voices.filter(voice => voice.lang.toLowerCase().split(/[-_]/)[0] === language);
    const local = matching.filter(voice => voice.localService);
    const preferred = REPLY_VOICES[language];
    return local.find(voice => voice.name === preferred)
      || local.find(voice => voice.lang.toLowerCase() === locale.toLowerCase())
      || local[0] || (!this.capabilities.synthesize && matching[0]);
  }

  async playServerAudio(path, text, language, controller, end) {
    if (!this.context) throw new SpeechError("playback");
    const response = await fetch(path, {
      method: "POST", signal: controller.signal, headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text, language}),
    });
    if (!response.ok) throw new SpeechError("playback");
    const audio = await this.context.decodeAudioData(await response.arrayBuffer());
    if (controller.signal.aborted) return;
    if (this.context.state !== "running") throw new SpeechError("playback");
    const source = this.context.createBufferSource();
    source.buffer = audio;
    source.connect(this.context.destination);
    source.onended = () => end(true);
    source.start();
    this.node = source;
    this.onSpeaking(true);
  }

  async speak(text, language, locale, afterPlayback) {
    this.halt();
    const controller = new AbortController();
    this.playback = controller;
    const end = completed => {
      if (this.playback !== controller) return;
      this.playback = null;
      this.node = null;
      this.onSpeaking(false);
      if (completed) afterPlayback?.();
    };
    const playLocal = async () => {
      if (controller.signal.aborted) return;
      try {
        if (!this.capabilities.synthesize) throw new SpeechError("playback");
        await this.playServerAudio("/api/speech", text, language, controller, end);
      } catch {
        if (!controller.signal.aborted) this.onPlaybackError("playback");
        end(false);
      }
    };

    if (this.capabilities.sarvam && this.context) {
      try {
        await this.playServerAudio("/api/speech?provider=sarvam", text, language, controller, end);
        return;
      } catch {
        if (controller.signal.aborted) return;
      }
    }

    const native = this.nativeVoice(language, locale);
    if (window.SpeechSynthesisUtterance && (native || !this.capabilities.synthesize)) {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = native?.lang || locale;
      if (native) utterance.voice = native;
      utterance.rate = 0.91;
      utterance.onstart = () => {
        if (this.playback === controller) this.onSpeaking(true);
      };
      utterance.onend = () => end(true);
      utterance.onerror = () => void playLocal();
      try {
        window.speechSynthesis.speak(utterance);
        return;
      } catch {
        // Some WebViews expose speech synthesis without a working engine.
      }
    }
    await playLocal();
  }
}
