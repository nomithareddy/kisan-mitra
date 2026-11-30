export class SpeechError extends Error {}

const REPLY_VOICES = {en: "Samantha", te: "Geeta"};

class RecordedRecognition {
  constructor(provider) {
    this.provider = provider;
    this.cancelled = false;
  }

  async run(language, update, fallback) {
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
      let blob;
      try {
        blob = await recording;
      } finally {
        clearTimeout(timer);
        release();
        this.finish = null;
      }
      if (this.cancelled) throw new SpeechError("cancelled");
      if (!blob.size) throw new SpeechError("noSpeech");
      update("transcribing");
      this.controller = new AbortController();
      const query = new URLSearchParams({language, fallback, provider: this.provider});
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

  run(locale, update) {
    return new Promise((resolve, reject) => {
      const recognition = new this.Recognition();
      this.recognition = recognition;
      recognition.lang = locale;
      recognition.interimResults = true;
      let finalText = "";
      const settle = (handler, value) => {
        if (this.recognition === recognition) this.recognition = null;
        handler(value);
      };
      recognition.onstart = () => update("listening");
      recognition.onresult = event => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i];
          if (result.isFinal) finalText += `${result[0].transcript} `;
          else interim += result[0].transcript;
        }
        update("listening", (finalText + interim).trim());
      };
      recognition.onerror = event => {
        const reason = {"not-allowed": "permission", "service-not-allowed": "permission",
          "no-speech": "noSpeech", aborted: "cancelled", network: "voiceUnavailable",
          "audio-capture": "voiceUnavailable", "language-not-supported": "voiceUnavailable"}[event.error];
        settle(reject, new SpeechError(reason || "error"));
      };
      recognition.onend = () => settle(resolve, {text: finalText.trim(), language: null, provider: "browser"});
      try {
        recognition.start();
      } catch {
        settle(reject, new SpeechError("voiceUnavailable"));
      }
    });
  }

  stop() { this.recognition?.stop(); }
  cancel() { this.recognition?.abort(); }
}

let androidPort;
let androidReply;

window.addEventListener("message", event => {
  if (event.data !== "kisan-native-v1" || !event.ports[0]) return;
  androidPort?.close();
  androidPort = event.ports[0];
  androidPort.onmessage = ({data}) => {
    if (!androidReply) return;
    try {
      androidReply(JSON.parse(data));
    } catch {
      androidReply({error: "voiceUnavailable"});
    }
  };
  androidPort.postMessage("ready");
});

class AndroidRecognition {
  run(locale, update) {
    return new Promise((resolve, reject) => {
      const finish = result => {
        clearTimeout(timeout);
        if (androidReply === finish) androidReply = null;
        this.finish = null;
        if (result.error) reject(new SpeechError(result.error));
        else resolve({text: String(result.text || ""), language: null, provider: "android"});
      };
      const timeout = setTimeout(() => finish({error: "noSpeech"}), 35_000);
      androidReply = finish;
      this.finish = finish;
      try {
        androidPort.postMessage(locale);
        update("listening");
      } catch {
        finish({error: "voiceUnavailable"});
      }
    });
  }

  stop() { /* The device's voice dialogue owns recording controls. */ }
  cancel() { this.finish?.({error: "cancelled"}); }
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

  async listen(language, locale, provider, update, fallback) {
    const choices = this.choices();
    const selected = choices.includes(provider) ? provider : choices[0];
    if (!selected) throw new SpeechError("voiceUnavailable");
    const active = {
      local: () => new RecordedRecognition("local"),
      android: () => new AndroidRecognition(),
      browser: () => new BrowserRecognition(),
      wispr: () => new RecordedRecognition("wispr"),
    }[selected]();
    this.active = active;
    try {
      return await active.run(active instanceof RecordedRecognition ? language : locale, update, fallback);
    } catch (error) {
      if (error.name === "NotAllowedError") throw new SpeechError("permission");
      if (error.name === "NotFoundError" || error.name === "NotReadableError") throw new SpeechError("voiceUnavailable");
      throw error;
    } finally {
      if (this.active === active) this.active = null;
    }
  }

  finish() { this.active?.stop(); }
  cancel() { this.active?.cancel(); }

  unlock() {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return;
    this.context ??= new Context();
    if (this.context.state === "suspended") this.context.resume().catch(() => {});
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

  async speak(text, language, locale) {
    this.halt();
    const controller = new AbortController();
    this.playback = controller;
    const end = () => {
      if (this.playback !== controller) return;
      this.playback = null;
      this.node = null;
      this.onSpeaking(false);
    };
    const native = this.nativeVoice(language, locale);
    if (native || (!this.capabilities.synthesize && window.SpeechSynthesisUtterance)) {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = native?.lang || locale;
      if (native) utterance.voice = native;
      utterance.rate = 0.91;
      utterance.onstart = () => {
        if (this.playback === controller) this.onSpeaking(true);
      };
      utterance.onend = end;
      utterance.onerror = () => {
        if (!controller.signal.aborted) this.onPlaybackError("playback");
        end();
      };
      window.speechSynthesis.speak(utterance);
      return;
    }
    try {
      if (!this.context || !this.capabilities.synthesize) throw new SpeechError("playback");
      const response = await fetch("/api/speech", {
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
      source.onended = end;
      this.node = source;
      source.start();
      this.onSpeaking(true);
    } catch {
      if (!controller.signal.aborted) this.onPlaybackError("playback");
      end();
    }
  }
}
