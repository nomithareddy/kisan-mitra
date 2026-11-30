import {copy, command, spokenLanguage} from "./copy.js";
import {PhotoCamera} from "./camera.js";
import {icon} from "./icons.js";
import {Speech} from "./speech.js";

const root = document.querySelector("#app");
const camera = new PhotoCamera();

async function api(path, options) {
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "error");
  return result;
}

const json = data => ({
  method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data),
});
const escape = value => String(value ?? "").replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));
const local = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* Storage is optional for preferences. */ } },
};
const uid = () => globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
const supported = new Set(Object.keys(copy));
const state = {
  lang: supported.has(local.get("km-language")) ? local.get("km-language") : "en",
  provider: local.get("km-provider"),
  automatic: local.get("km-auto") !== "false",
  replyLanguage: null,
  view: "home", chat: null, previous: [], modal: null, typing: false, draft: "",
  busy: null, recording: false, preparing: false, speaking: false, interim: "", error: "",
};
let gesture = 0;
let lastSpoken = null;
const t = key => copy[state.lang][key] || key;
const conversationLanguage = () => state.replyLanguage ?? state.lang;
const language = code => languages.find(item => item[0] === code);
let languages = [
  ["en", "English", "en-IN", "en-gb", true],
  ["te", "తెలుగు", "te-IN", "te", true],
  ["hi", "हिन्दी", "hi-IN", "hi", true],
];
let adviceMode = "demo";
let speech = new Speech({}, speaking, showError);
const recognitionProvider = languagePicker => languagePicker && speech.choices().includes("local") ? "local" : state.provider;

function speaking(value) {
  state.speaking = value;
  updateStatus();
}
function showError(key, aloud = false) {
  state.error = copy[state.lang][key] ? key : "error";
  updateStatus();
  if (aloud && state.error !== "playback") speech.speak(t(state.error), state.lang, language(state.lang)[2]);
}
function resetFeedback() {
  state.error = "";
  state.interim = "";
}
function button(label, symbol, action, classes = "soft", other = "") {
  return `<button type="button" class="${classes}" data-action="${action}" ${other}>${icon(symbol)}<span>${escape(label)}</span></button>`;
}

function header() {
  return `<header class="topbar"><div class="wrap topbar-inner">
    <a class="brand" href="/" data-action="home"><img src="/assets/logo.svg" alt=""><span><strong>Kisan Mitra</strong><small>${escape(t("tagline"))}</small></span></a>
    <nav class="nav" aria-label="${escape(t("home"))}">
      ${button(t("home"), "home", "home", state.view === "home" ? "active" : "", state.view === "home" ? 'aria-current="page"' : "")}
      ${button(t("history"), "history", "history", state.view === "history" ? "active" : "", state.view === "history" ? 'aria-current="page"' : "")}
    </nav>
    <button type="button" class="language" data-action="language" aria-label="${escape(t("language"))}: ${escape(language(state.lang)[1])}">${icon("globe",17)}${escape(language(state.lang)[1])}${icon("down",15)}</button>
  </div></header>`;
}

function hero() {
  return `<section class="hero" aria-labelledby="hero-title"><div class="hero-content">
    <span class="eyebrow">${icon("leaf",15)} ${escape(t("heroLabel"))}</span>
    <h1 id="hero-title">${escape(t("heroLine1"))}<span>${escape(t("heroLine2"))}</span></h1>
    <p>${escape(t("heroBody"))}</p>
  </div></section>`;
}

function typing() {
  return `<form id="text-form" class="type-form" ${state.typing ? "" : "hidden"}>
    <label class="sr-only" for="question">${escape(t("type"))}</label>
    <textarea id="question" name="question" maxlength="1600" placeholder="${escape(t("placeholder"))}" aria-describedby="dictate">${escape(state.draft)}</textarea>
    <div class="type-footer"><p id="dictate">${escape(t("dictate"))}</p>
      <button type="submit" class="primary" data-submit>${icon("send",17)} ${escape(t("send"))}</button>
    </div>
  </form>`;
}

function voiceCard() {
  const expanded = state.typing ? 'aria-expanded="true"' : 'aria-expanded="false"';
  return `<section class="card voice-card ${state.chat?.messages.length ? "has-thread" : ""}" aria-labelledby="voice-title">
    <div class="voice-top"><span class="eyebrow">${icon("waves",17)} ${escape(t("voiceLabel"))}</span>
      <button type="button" class="clear" data-action="help" aria-label="${escape(t("help"))}">${icon("help",21)}</button>
    </div>
    <h2 id="voice-title">${escape(t("ready"))}</h2>
    <div class="mic-halo"><div class="mic-middle">
      <button type="button" class="mic" data-action="mic" aria-pressed="false" aria-describedby="voice-status">${icon("mic",38)}</button>
    </div></div>
    <p class="status" id="voice-status" aria-live="polite"></p>
    <p class="interim" id="interim"></p>
    <p class="voice-error" id="voice-error" role="alert" hidden></p>
    <div class="voice-actions">
      ${button(t("cropPhoto"), "camera", "camera")}
      ${button(t("videoQuick"), "video", "video-quick")}
      ${button(t("type"), "keyboard", "type", "soft", `${expanded} aria-controls="text-form"`)}
      ${button(t("stop"), "stop", "stop", "soft", "data-stop hidden")}
    </div>
    ${typing()}
    ${transcript()}
  </section>`;
}

function assessmentPanel(assessment) {
  if (!assessment) return "";
  const rows = [["possibleCauses", assessment.possibilities], ["prevention", assessment.prevention]];
  const data = rows.filter(([, values]) => values?.length);
  if (!data.length) return "";
  return `<details class="assessment"><summary>${escape(t("assessment"))}</summary><dl>
    ${data.map(([label, values]) => `<dt>${escape(t(label))}</dt>
      <dd>${values.map(value => escape(value)).join(" · ")}</dd>`).join("")}</dl></details>`;
}

function transcript() {
  if (!state.chat?.messages.length) return "";
  return `<section class="conversation" aria-labelledby="transcript-title">
    <div class="chat-heading"><h2 id="transcript-title">${escape(t("transcript"))}</h2>
      ${button(t("newChat"), "plus", "newChat")}</div>
    <ol class="messages" aria-label="${escape(t("transcript"))}">${state.chat.messages.map((message, index) => {
      const isUser = message.role === "user";
      const attachments = message.media ? [
        `<img loading="lazy" src="/api/media/${escape(message.media.id)}" alt="${escape(t(message.media.kind))}">`,
      ].join("") : "";
      const links = (message.links || []).map(link =>
        `<a href="${escape(link.url)}" target="_blank" rel="noopener noreferrer">${escape(link.label)}</a>`).join("");
      return `<li class="message ${isUser ? "user-message" : "assistant-message"}">
        <strong>${escape(t(isUser ? "you" : "assistant"))}</strong>
        ${message.text ? `<p lang="${escape(message.language)}">${escape(message.text)}</p>` : ""}
        ${attachments}
        ${assessmentPanel(message.assessment)}
        ${message.mode === "fallback" || message.mode === "ai" ? `<small>${escape(t(message.mode === "ai" ? "aiMode" : "fallbackMode"))}</small>` : ""}
        ${!isUser ? `<div class="message-footer"><button type="button" class="clear" data-action="replay"
          data-index="${index}" aria-label="${escape(t("repeat"))}">${icon("volume",17)}</button>${links}</div>` : ""}
      </li>`;
    }).join("")}</ol>
  </section>`;
}

function topics() {
  return `<aside class="card topics" aria-labelledby="topics-title">
    <h2 id="topics-title">${escape(t("topics"))}</h2>
    <p>${escape(t("topicNote"))}</p>
    <div class="topic-list">${copy[state.lang].topicsList.map(([name, symbol, title, description]) =>
      `<button type="button" class="topic" data-action="topic" data-topic="${name}"><span class="topic-indicator">${icon(symbol,20)}</span>
      <span><strong>${escape(title)}</strong><small>${escape(description)}</small></span>${icon("next",17)}</button>`,
    ).join("")}${button(t("pest"), "leaf", "pest-help")}${button(t("history"), "history", "history")}</div>
  </aside>`;
}

const cropNames = {
  rice: ["Rice", "వరి", "धान"], tomato: ["Tomato", "టమాటా", "टमाटर"],
  cotton: ["Cotton", "పత్తి", "कपास"], chilli: ["Chilli", "మిరప", "मिर्च"],
  maize: ["Maize", "మొక్కజొన్న", "मक्का"], wheat: ["Wheat", "గోధుమ", "गेहूँ"],
  groundnut: ["Groundnut", "వేరుశనగ", "मूंगफली"], banana: ["Banana", "అరటి", "केला"],
  onion: ["Onion", "ఉల్లి", "प्याज"], potato: ["Potato", "బంగాళాదుంప", "आलू"],
};
function cropName(crop) { return cropNames[crop]?.[["en", "te", "hi"].indexOf(state.lang)] || crop; }

function historyPage() {
  return `<section class="card history" aria-labelledby="history-title">
    <div class="history-heading"><h1 id="history-title">${escape(t("history"))}</h1>${button(t("newChat"), "plus", "newChat", "primary")}</div>
    ${state.previous.length ? `<div class="history-list">${state.previous.map(item => {
      const stamp = new Date(item.updated);
      const date = new Intl.DateTimeFormat(language(state.lang)[2], {dateStyle: "medium", timeStyle: "short"}).format(stamp);
      return `<div class="history-entry"><button type="button" class="history-row" data-action="open" data-id="${escape(item.id)}">
        <span class="topic-indicator">${icon("chat")}</span>
        <div><strong>${escape(item.title || t("untitled"))}</strong>
        ${item.crop ? `<small class="history-crop">${escape(cropName(item.crop))}</small>` : ""}
        <p>${escape(item.problem)}</p>${item.recommendation && item.recommendation !== item.problem
          ? `<p>${escape(item.recommendation)}</p>` : ""}<time datetime="${escape(item.updated)}">${escape(date)}</time></div>
        ${icon("next",17)}</button>
        ${button(t("deleteChat"), "close", "delete", "soft", `data-id="${escape(item.id)}"`)}</div>`;
    }).join("")}</div>` : `<p class="empty">${escape(t("emptyHistory"))}</p>`}
    <p id="history-error" class="voice-error" role="alert" hidden></p>
  </section>`;
}

function modalContent() {
  if (state.modal === "language") {
    const choices = speech.choices();
    const rows = languages.filter(item => item[4]).map(([code, name]) =>
      `<button type="button" class="soft" data-action="set-language" data-code="${code}" aria-pressed="${code === state.lang}">
        ${icon("globe",17)} ${escape(name)}${code === state.lang ? `<span class="check">${icon("check",17)}</span>` : ""}
      </button>`).join("");
    return {
      title: t("languageTitle"),
      body: `<p class="dialog-note">${escape(t("languageHint"))}</p>
      <div class="dialog-actions">${button(t("chooseVoice"), "mic", "language-mic", "primary")}${rows}</div>
      <details><summary>${escape(t("mode"))}</summary>
        ${choices.some(provider => provider === "local" || provider === "wispr") ? `<label class="setting">${escape(t("mode"))}
          <select data-setting="automatic"><option value="false" ${!state.automatic ? "selected" : ""}>${escape(t("fixed"))}</option>
          <option value="true" ${state.automatic ? "selected" : ""}>${escape(t("auto"))}</option></select></label>` : ""}
        ${choices.length ? `<label class="setting">${escape(t("provider"))}<select data-setting="provider">
          ${choices.map(provider => `<option value="${provider}" ${state.provider === provider ? "selected" : ""}>${escape(t(`${provider}Mode`))}</option>`).join("")}
          </select></label>` : ""}
      </details>
      <details><summary>${escape(t("moreLanguages"))}</summary>
        <p class="dialog-note">${escape(t("unavailableLang"))}</p>
        <div class="language-grid">${languages.filter(item => !item[4]).map(item =>
          `<button type="button" class="soft" data-action="unsupported-language">${escape(item[1])}</button>`).join("")}</div>
      </details>`,
    };
  }
  if (state.modal === "camera") {
    return {
      title: t("attachTitle"),
      body: `<p class="dialog-note">${escape(t("attachHint"))}</p>
      <div id="photo-preview" class="photo-preview" hidden>
        <video autoplay playsinline muted aria-label="${escape(t("cameraPreview"))}"></video>
        <p class="dialog-note" role="status"></p>
        ${button(t("capturePhoto"), "camera", "snap-photo", "primary", "disabled")}
      </div>
      <div class="dialog-actions">
        ${button(t("takePhoto"), "camera", "open-photo", "primary")}
        ${button(t("devicePhoto"), "camera", "capture-image", "soft", "hidden")}
        ${button(t("takeVideo"), "video", "capture-video")}
        ${button(t("upload"), "image", "pick-file")}
      </div>
      <input type="file" id="capture-image" accept="image/*" capture="environment" hidden>
      <input type="file" id="capture-video" accept="video/*" capture="environment" hidden>
      <input type="file" id="pick-file" accept="image/*,video/*" hidden>
      <p class="dialog-note">${escape(t("attachDetails"))}</p>`,
    };
  }
  return {
    title: t("help"),
    body: `<p class="dialog-note">${escape(t("commandIntro"))}</p>
      <ul>${["newChat", "language", "repeat", "stop", "back", "cropPhoto", "history", "another"].map(key => `<li>${escape(t(key))}</li>`).join("")}</ul>`,
  };
}

function mobileControls() {
  if (state.view === "history" || !state.chat?.messages.length) return "";
  return `<div class="mobile-controls">
    <p id="dock-status" aria-live="polite"></p>
    <div>
      ${button(t("micCaption"), "mic", "mic", "primary dock-mic")}
      ${button(t("cropPhoto"), "camera", "camera", "soft dock-secondary")}
      ${button(t("stop"), "stop", "stop", "soft dock-secondary", "data-stop hidden")}
    </div>
  </div>`;
}

function render() {
  camera.close();
  document.documentElement.lang = state.lang;
  const footer = `<footer><span>${icon("leaf",15)} ${escape(t(adviceMode === "ai" ? "aiMode" : "demoMode"))}</span><span>${escape(t("saved"))}</span></footer>`;
  root.innerHTML = `${header()}<main class="wrap main">
    ${state.view === "history" ? historyPage() : `${state.view === "home" ? hero() : ""}<div class="workspace">${voiceCard()}${topics()}</div>${state.view === "home" ? '<div id="weather-panel"></div>' : ""}`}${footer}</main>${mobileControls()}
    <dialog aria-labelledby="dialog-title"></dialog>
  `;
  if (state.view === "history") {
    document.querySelector("footer").insertAdjacentHTML("afterbegin",
      `${button(t("micCaption"), "mic", "mic")}<span id="history-voice-status" aria-live="polite" hidden></span>`);
  }
  if (state.modal) renderDialog();
  updateStatus();
  window.dispatchEvent(new CustomEvent("kisan:render", {
    detail: {language: state.lang, view: state.modal === "language" ? "settings" : state.view,
      weather: root.querySelector("#weather-panel")},
  }));
}

function renderDialog() {
  const dialog = document.querySelector("dialog");
  const {title, body} = modalContent();
  dialog.innerHTML = `<div class="dialog-heading"><h2 id="dialog-title">${escape(title)}</h2>
    <button type="button" class="clear" data-action="close" aria-label="${escape(t("close"))}" autofocus>${icon("close",22)}</button></div>
    ${body}<p id="dialog-status" role="status"></p><p class="voice-error" id="dialog-error" role="alert" hidden></p>`;
  if (!dialog.open) dialog.showModal();
  dialog.oncancel = event => {
    event.preventDefault();
    closeModal();
  };
}

function updateStatus() {
  const status = state.busy || (state.recording ? "tapDone" : state.preparing ? "transcribing" : state.speaking ? "speaking" : "micCaption");
  for (const element of document.querySelectorAll("#voice-status, #dialog-status, #dock-status, #history-voice-status")) {
    let text = t(status);
    if (status === "micCaption") {
      const selected = element.id === "dialog-status" ? state.modal === "language" && recognitionProvider(true) : state.provider;
      if (selected === "wispr") text = t("wisprNotice");
      else if (element.id !== "voice-status") text = "";
    }
    if (element.id === "dock-status" && state.error) text = t(state.error);
    if (element.id === "history-voice-status") element.hidden = !text;
    if (element.textContent !== text) element.textContent = text;
  }
  for (const element of document.querySelectorAll("#voice-error, #dialog-error, #history-error")) {
    element.hidden = !state.error;
    if (element.textContent !== (state.error ? t(state.error) : "")) element.textContent = state.error ? t(state.error) : "";
  }
  const interim = document.querySelector("#interim");
  if (interim) interim.textContent = state.interim;
  for (const mic of document.querySelectorAll('[data-action="mic"], [data-action="language-mic"]')) {
    const symbol = state.recording ? "stop" : "mic";
    mic.setAttribute("aria-pressed", String(state.recording));
    mic.setAttribute("aria-label", t(state.recording ? "tapDone" : mic.dataset.action === "language-mic" ? "chooseVoice" : "micCaption"));
    if (mic.dataset.symbol !== symbol) {
      mic.dataset.symbol = symbol;
      const oldIcon = mic.querySelector("svg");
      if (oldIcon) oldIcon.outerHTML = icon(symbol, mic.classList.contains("mic") ? 38 : 20);
    }
    if (mic.classList.contains("dock-mic")) {
      mic.querySelector("span").textContent = t(state.recording ? "tapDone" : "micCaption");
    }
    mic.disabled = Boolean(state.busy || state.preparing);
  }
  for (const stop of document.querySelectorAll("[data-stop]")) stop.hidden = !state.speaking;
  for (const element of document.querySelectorAll("[data-submit], [data-topic], [data-action='newChat'], [data-action='open']")) {
    element.disabled = Boolean(state.busy);
  }
}

function cancelListen() {
  gesture++;
  speech.cancel();
  state.recording = false;
  state.preparing = false;
  if (state.busy === "transcribing") state.busy = null;
  state.interim = "";
}

let dialogTrigger;
function openModal(name, trigger) {
  if (state.busy) return;
  camera.close();
  cancelListen();
  speech.halt();
  resetFeedback();
  dialogTrigger = trigger || document.activeElement;
  state.modal = name;
  renderDialog();
  updateStatus();
}
function closeModal() {
  camera.close();
  cancelListen();
  state.modal = null;
  resetFeedback();
  document.querySelector("dialog")?.close();
  dialogTrigger?.focus();
  updateStatus();
}

function resetPhotoPreview() {
  camera.close();
  const preview = document.querySelector("#photo-preview");
  preview.hidden = true;
  preview.querySelector("button").disabled = true;
  const open = document.querySelector('[data-action="open-photo"]');
  open.hidden = false;
  open.disabled = false;
}

function showCameraFallback(error) {
  resetPhotoPreview();
  document.querySelector('[data-action="capture-image"]').hidden = false;
  showError(error?.name === "NotAllowedError" ? "cameraPermission" : "cameraUnavailable");
}

async function openPhotoCamera(button) {
  if (!navigator.mediaDevices?.getUserMedia) {
    showCameraFallback();
    document.getElementById("capture-image").click();
    return;
  }
  resetFeedback();
  updateStatus();
  const preview = document.querySelector("#photo-preview");
  const status = preview.querySelector('[role="status"]');
  preview.hidden = false;
  status.textContent = t("cameraOpening");
  button.disabled = true;
  try {
    if (!(await camera.open(preview.querySelector("video")))) return;
    const shutter = preview.querySelector("button");
    status.textContent = "";
    button.hidden = true;
    shutter.disabled = false;
    shutter.focus();
  } catch (error) {
    showCameraFallback(error);
  }
}

async function capturePhoto(button) {
  button.disabled = true;
  try {
    const photo = await camera.capture();
    if (!button.isConnected || state.modal !== "camera" || button.closest("[hidden]")) return;
    if (photo) upload(photo);
    else showCameraFallback();
  } catch (error) {
    if (button.isConnected && state.modal === "camera") showCameraFallback(error);
  }
}

function say(text, lang = state.lang) {
  if (!text) return;
  lastSpoken = {text, lang};
  speech.speak(text, lang, language(lang)[2]);
}
function selectLanguage(code, greet = true) {
  if (!supported.has(code)) return showError("unavailableLang");
  closeModal();
  state.lang = code;
  state.replyLanguage = code;
  local.set("km-language", code);
  render();
  document.querySelector('[data-action="language"]')?.focus();
  if (greet) say(t("greeting"));
}

async function record(languagePicker = false) {
  if (state.recording) {
    speech.finish();
    return;
  }
  if (state.busy || state.preparing) return;
  resetFeedback();
  speech.halt();
  speech.unlock();
  const entry = language(state.automatic && !languagePicker ? conversationLanguage() : state.lang);
  const chosen = recognitionProvider(languagePicker);
  const mode = state.automatic || languagePicker ? "auto" : state.lang;
  const token = ++gesture;
  state.preparing = true;
  updateStatus();
  try {
    const result = await speech.listen(mode, entry[2], chosen, (phase, interim = "") => {
      if (token !== gesture) return;
      state.preparing = false;
      state.recording = phase === "listening";
      state.busy = phase === "transcribing" ? phase : null;
      state.interim = interim;
      updateStatus();
    }, conversationLanguage());
    if (token !== gesture) return;
    state.busy = null;
    state.recording = false;
    state.preparing = false;
    state.interim = result.text || "";
    updateStatus();
    if (mode === "auto" && result.language && !supported.has(result.language)) {
      return showError("unavailableLang", true);
    }
    if (!result.text) return showError("noSpeech", true);
    if (languagePicker) {
      const code = spokenLanguage(result.text);
      if (code) selectLanguage(code);
      else showError("unsupported", true);
      return;
    }
    if (await runCommand(command(result.text), result.text)) return;
    if (state.view === "history") {
      state.view = "home";
      render();
    }
    await submit(result.text, undefined, supported.has(result.language) ? result.language : undefined);
  } catch (error) {
    if (token !== gesture) return;
    state.busy = null;
    state.recording = false;
    state.preparing = false;
    if (error.name !== "AbortError" && error.message !== "cancelled") showError(error.message, true);
    updateStatus();
  }
}

async function ensureConversation() {
  if (!state.chat) state.chat = await api("/api/conversations", json({language: state.lang}));
  return state.chat.id;
}

async function transact(update, busy) {
  if (state.busy) return;
  cancelListen();
  speech.halt();
  resetFeedback();
  state.busy = busy;
  updateStatus();
  try {
    const id = await ensureConversation();
    state.chat = await update(id);
    if (state.view === "history") state.view = "home";
    state.draft = "";
    const last = state.chat.messages.at(-1);
    if (last) state.replyLanguage = last.language;
    render();
    if (last) say(last.text, last.language);
    document.querySelector(".messages > li:last-child")?.scrollIntoView({block: "nearest"});
  } catch (error) {
    showError(error.message, true);
  } finally {
    state.busy = null;
    updateStatus();
  }
}

function submit(text, topic, speechLanguage) {
  if (!text && !topic) return;
  const turn = uid();
  return transact(id => api(`/api/conversations/${id}/turns`,
    json({text, topic, speechLanguage, language: conversationLanguage(), turn})), "thinking");
}

function upload(file) {
  if (!file) return;
  const kind = file.type.startsWith("video/") || /\.(mp4|mov|webm|avi)$/i.test(file.name) ? "video" : "image";
  const turn = uid();
  closeModal();
  if (file.size > (kind === "video" ? 20_000_000 : 8_000_000)) return showError("large", true);
  speech.unlock();
  const query = new URLSearchParams({language: conversationLanguage(), kind, turn});
  return transact(id => api(`/api/conversations/${id}/media?${query}`, {
    method: "POST", body: file,
  }), "uploading");
}

async function showHistory() {
  if (state.busy) return;
  cancelListen();
  speech.halt();
  resetFeedback();
  try {
    state.previous = await api("/api/conversations");
    state.view = "history";
    render();
    window.scrollTo(0, 0);
  } catch (error) { showError(error.message); }
}

function home({clear = false, view = "home"} = {}) {
  if (state.busy) return;
  cancelListen();
  speech.halt();
  resetFeedback();
  if (clear) {
    state.chat = null;
    state.replyLanguage = null;
    state.draft = "";
    state.typing = false;
    lastSpoken = null;
  }
  state.view = view;
  render();
  window.scrollTo(0, 0);
}

async function openConversation(id) {
  if (state.busy) return;
  speech.halt();
  cancelListen();
  resetFeedback();
  try {
    state.chat = await api(`/api/conversations/${id}`);
    state.replyLanguage = state.chat.language;
    state.view = "home";
    lastSpoken = null;
    state.draft = "";
    state.typing = false;
    render();
    document.querySelector(".conversation")?.scrollIntoView({block: "nearest"});
  } catch (error) { showError(error.message); }
}

async function runCommand(action, text = "") {
  if (!action) return false;
  if (action === "newChat") {
    home({clear: true});
    say(t("greeting"));
  } else if (action === "language") {
    const requested = spokenLanguage(text);
    if (requested) selectLanguage(requested);
    else openModal("language");
  } else if (action === "repeat") {
    const answer = state.chat?.messages.findLast(item => item.role === "assistant");
    if (answer) say(answer.text, answer.language);
    else if (lastSpoken) say(lastSpoken.text, lastSpoken.lang);
    else say(t("greeting"));
  } else if (action === "stop") {
    speech.halt();
  } else if (action === "back") {
    if (state.modal) closeModal();
    else if (state.view === "history") home();
    else if (state.chat) await showHistory();
    else home();
  } else if (action === "camera") {
    openModal("camera");
  } else if (action === "history") {
    await showHistory();
  } else if (action === "another") {
    if (state.view === "history") home();
    await record();
  }
  return true;
}

root.addEventListener("kisan:action", event => {
  speech.unlock();
  if (event.detail === "home") home();
  if (event.detail === "history") void showHistory();
  if (event.detail === "language") openModal("language");
  if (event.detail === "doctor") {
    home({view: "doctor"});
    openModal("camera");
  }
  if (event.detail === "ask") {
    if (state.recording) { speech.finish(); return; }
    if (state.view !== "ask") home({view: "ask"});
    void record();
  }
});

async function deleteConversation(id) {
  if (state.busy || !window.confirm(t("confirmDelete"))) return;
  try {
    const response = await fetch(`/api/conversations/${id}`, {method: "DELETE"});
    if (!response.ok) throw new Error("error");
    if (state.chat?.id === id) {
      state.chat = null;
      state.replyLanguage = null;
      lastSpoken = null;
    }
    await showHistory();
  } catch (error) {
    showError(error.message);
  }
}

root.addEventListener("click", event => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  event.preventDefault();
  const {action, code, index, topic, id} = target.dataset;
  speech.unlock();
  if (action === "home") home();
  else if (action === "open") openConversation(id);
  else if (action === "delete") void deleteConversation(id);
  else if (action === "mic" || action === "language-mic") record(action === "language-mic");
  else if (action === "close") closeModal();
  else if (action === "language" || action === "camera" || action === "help") openModal(action, target);
  else if (action === "set-language") selectLanguage(code);
  else if (action === "unsupported-language") showError("unavailableLang");
  else if (action === "pest-help") submit(t("pest"), "crop");
  else if (action === "video-quick") {
    openModal("camera", target);
    document.getElementById("pick-file")?.setAttribute("accept", "video/*");
    document.getElementById("pick-file")?.click();
  }
  else if (action === "topic") submit(copy[state.lang].topicsList.find(row => row[0] === topic)[2], topic);
  else if (action === "type") {
    state.typing = !state.typing;
    const form = document.querySelector("#text-form");
    form.hidden = !state.typing;
    target.setAttribute("aria-expanded", String(state.typing));
    if (state.typing) form.querySelector("textarea").focus();
  } else if (action === "replay") {
    const message = state.chat.messages[Number(index)];
    say(message.text, message.language);
  } else if (action === "open-photo") openPhotoCamera(target);
  else if (action === "snap-photo") capturePhoto(target);
  else if (["capture-image", "capture-video", "pick-file"].includes(action)) {
    resetPhotoPreview();
    document.getElementById(action).click();
  } else runCommand(action);
});

root.addEventListener("input", event => {
  if (event.target.id === "question") state.draft = event.target.value;
});

root.addEventListener("submit", async event => {
  if (event.target.id !== "text-form") return;
  event.preventDefault();
  speech.unlock();
  const text = state.draft.trim();
  if (!text || state.busy) return;
  if (!(await runCommand(command(text), text))) submit(text);
});

root.addEventListener("change", event => {
  const setting = event.target.dataset.setting;
  if (setting === "automatic") {
    state.automatic = event.target.value === "true";
    local.set("km-auto", event.target.value);
  } else if (setting === "provider") {
    state.provider = event.target.value;
    local.set("km-provider", state.provider);
    resetFeedback();
    updateStatus();
  } else if (event.target.type === "file") {
    const file = event.target.files[0];
    event.target.value = "";
    upload(file);
  }
});

window.addEventListener("pagehide", () => {
  camera.close();
  cancelListen();
  speech.halt();
});

const configResults = await Promise.allSettled([api("/api/languages"), api("/api/config")]);
if (configResults[0].status === "fulfilled") languages = configResults[0].value;
if (configResults[1].status === "fulfilled") {
  adviceMode = configResults[1].value.mode;
  speech = new Speech(configResults[1].value.speech, speaking, showError);
}
const providers = speech.choices();
state.provider = [state.provider, configResults[1].value?.speech_preference, providers[0]]
  .find(provider => providers.includes(provider));
render();
