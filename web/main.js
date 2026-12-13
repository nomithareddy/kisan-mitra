import {copy, command, spokenLanguage, voiceCommandPhrase} from "./copy.js";
import {PhotoCamera} from "./camera.js";
import {icon} from "./icons.js";
import {launcher, tools, upcomingTool, voiceTools, voiceTopics} from "./launcher.js";
import {emptyProfile, profileCommand, profileCopy, profileGreeting, profileSteps, profileValue, spokenProfileText} from "./farm-profile.js";
import {farmToolCopy} from "./farm-tool-copy.js";
import {farmTools, planPanel, planReply, recordsPanel, recordsReply, recordDecision, recordReadback} from "./farm-tools.js";
import {Speech} from "./speech.js";

const root = document.querySelector("#app");
const camera = new PhotoCamera();

async function api(path, options) {
  const response = await fetch(path, options);
  if (response.status === 204) return null;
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
const rememberedLanguage = local.get("km-language");
const browserLanguage = (navigator.languages || [navigator.language]).map(locale => locale?.toLowerCase().split("-")[0])
  .find(code => supported.has(code));
const state = {
  lang: supported.has(rememberedLanguage) ? rememberedLanguage : browserLanguage ?? "en",
  provider: local.get("km-provider"),
  automatic: (local.get("km-auto") ?? (supported.has(rememberedLanguage) ? "false" : "true")) === "true",
  replyLanguage: null,
  view: "home", chat: null, previous: [], modal: null, typing: false, draft: "",
  busy: null, recording: false, preparing: false, speaking: false, interim: "", error: "",
};
let gesture = 0;
let lastSpoken = null;
let savedProfile = null;
let profileFlow;
let activeVoiceTool = "ask";
let handsFree = {};
let voiceIdle = false;
let voiceReady = false;
let audioReady = false;
let welcomePending = true;
let voiceTimer;
let quietTurns = 0;
// Hands-free: after a spoken reply, wait briefly before reopening the microphone, and retry
// transient recognizer failures (Android reports "busy" or "client" errors on a quick restart).
const LISTEN_AFTER_SPEECH_MS = 350;
const MAX_VOICE_RETRIES = 3;
let voiceRetries = 0;
let voiceCooldownUntil = 0;
let farmTool = null;
let homePlan = null;
const t = key => copy[state.lang][key] || profileCopy[state.lang][key] || farmToolCopy[state.lang][key] || key;
const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");
let theme = local.get("km-theme") || (systemTheme.matches ? "dark" : "light");
const themeLabel = () => t(theme === "dark" ? "lightTheme" : "darkTheme");

function applyTheme(next, remember = false) {
  theme = next === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#0F1510" : "#F5FBF2");
  if (remember) local.set("km-theme", theme);
  const button = root.querySelector('[data-action="theme"]');
  if (button) {
    button.setAttribute("aria-label", themeLabel());
    button.setAttribute("aria-pressed", String(theme === "dark"));
    button.innerHTML = icon(theme === "dark" ? "sun" : "moon", 20);
  }
}

applyTheme(theme);
systemTheme.addEventListener("change", event => {
  if (!local.get("km-theme")) applyTheme(event.matches ? "dark" : "light");
});
const conversationLanguage = () => state.replyLanguage ?? state.lang;
const language = code => languages.find(item => item[0] === code);
let languages = [
  ["en", "English", "en-IN", "en-gb", true],
  ["te", "తెలుగు", "te-IN", "te", true],
  ["hi", "हिन्दी", "hi-IN", "hi", true],
];
let adviceMode = "demo";
let speechPreference = null;
let speech = new Speech({}, speaking, playbackFailed);
function recognitionProvider(languagePicker = false) {
  const choices = speech.choices();
  return [languagePicker ? "local" : null, state.provider, speechPreference, choices[0]]
    .find(provider => choices.includes(provider));
}

function speaking(value) {
  const finished = state.speaking && !value;
  state.speaking = value;
  if (finished) holdVoice(LISTEN_AFTER_SPEECH_MS);
  updateStatus();
}
function holdVoice(ms) {
  voiceCooldownUntil = Math.max(voiceCooldownUntil, performance.now() + ms);
  setTimeout(() => scheduleVoice(), ms + 20);
}
function showError(key, aloud = false) {
  state.error = t(key) === key ? "error" : key;
  updateStatus();
  if (aloud) say(t(state.error));
}
function playbackFailed() {
  if (lastSpoken?.opening) welcomePending = true;
  if (speech.context && speech.context.state !== "running") audioReady = false;
  pauseVoice();
  showError("playback");
}
function resetFeedback() {
  state.error = "";
  state.interim = "";
}
function button(label, symbol, action, classes = "soft", other = "") {
  return `<button type="button" class="${classes}" data-action="${action}" ${other}>${icon(symbol)}<span>${escape(label)}</span></button>`;
}

function voiceControl() {
  return `<button type="button" class="header-icon voice-control" data-action="voice-toggle"
    aria-label="${escape(t("startVoice"))}">${icon("mic",20)}</button>`;
}

function header() {
  const labels = tools(state.lang);
  const heading = state.view === "home"
    ? `<a class="brand" href="/" data-action="home"><img src="/assets/logo.svg" alt=""><strong>Kisan Mitra</strong></a>`
    : `<div class="tool-heading"><button type="button" class="header-icon" data-action="home" aria-label="${escape(t("home"))}">${icon("back", 22)}</button><h1>${escape(labels[state.view])}</h1></div>`;
  return `<header class="topbar"><div class="wrap topbar-inner">
    ${heading}
    <div class="header-actions">
      ${voiceControl()}
      <button type="button" class="header-icon theme-toggle" data-action="theme" aria-pressed="${theme === "dark"}"
        aria-label="${escape(themeLabel())}">${icon(theme === "dark" ? "sun" : "moon", 20)}</button>
      <button type="button" class="header-icon header-profile" data-action="profile"
        aria-label="${escape(labels.profile)}">${icon("profile", 20)}<span>${escape(labels.profile)}</span></button>
    </div>
  </div></header>`;
}

function typing() {
  return `<form id="text-form" class="type-form" ${state.typing ? "" : "hidden"}>
    <label class="sr-only" for="question">${escape(t("type"))}</label>
    <textarea id="question" name="question" maxlength="1600" placeholder="${escape(t({market: "placeholderMarket", weather: "placeholderWeather"}[state.view] || "placeholder"))}" aria-describedby="dictate">${escape(state.draft)}</textarea>
    <div class="type-footer"><p id="dictate">${escape(t("dictate"))}</p>
      <button type="submit" class="primary" data-submit>${icon("send",17)} ${escape(t("send"))}</button>
    </div>
  </form>`;
}

function voiceCard() {
  const expanded = state.typing ? 'aria-expanded="true"' : 'aria-expanded="false"';
  const cropTools = state.view === "doctor" || state.view === "ask";
  const title = farmTool ? t(`${state.view}Hint`) : tools(state.lang)[`${state.view}Hint`] || t("ready");
  const hasThread = !farmTool && state.chat?.messages.length;
  return `<section class="card voice-card ${hasThread ? "has-thread" : ""}" aria-labelledby="voice-title">
    <div class="voice-top">
      <button type="button" class="clear" data-action="help" aria-label="${escape(t("help"))}">${icon("help",21)}</button>
    </div>
    <h2 id="voice-title">${escape(title)}</h2>
    <p class="status" id="voice-status" aria-live="polite"></p>
    <p class="interim" id="interim"></p>
    <p class="voice-error" id="voice-error" role="alert" hidden></p>
    ${farmTool ? farmToolPrompt() : ""}
    <div class="voice-actions">
      ${cropTools ? button(t("cropPhoto"), "camera", "camera") + button(t("videoQuick"), "video", "video-quick") : ""}
      ${button(t("type"), "keyboard", "type", "soft", `${expanded} aria-controls="text-form"`)}
    </div>
    ${typing()}
    ${farmTool ? "" : transcript()}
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
        ${!isUser ? `<div class="message-footer"><button type="button" class="${state.view === "doctor" && message.kind === "guidance" ? "primary" : "clear"}" data-action="replay"
          data-index="${index}" aria-label="${escape(t("repeat"))}">${icon("volume",17)}
          ${state.view === "doctor" && message.kind === "guidance" ? escape(t("hearGuidance")) : ""}</button>${links}</div>` : ""}
      </li>`;
    }).join("")}</ol>
  </section>`;
}

const cropNames = {
  rice: ["Rice", "వరి", "धान"], tomato: ["Tomato", "టమాటా", "टमाटर"],
  cotton: ["Cotton", "పత్తి", "कपास"], chilli: ["Chilli", "మిరప", "मिर्च"],
  maize: ["Maize", "మొక్కజొన్న", "मक्का"], wheat: ["Wheat", "గోధుమ", "गेहूँ"],
  groundnut: ["Groundnut", "వేరుశనగ", "मूंगफली"], banana: ["Banana", "అరటి", "केला"],
  onion: ["Onion", "ఉల్లి", "प्याज"], potato: ["Potato", "బంగాళాదుంప", "आलू"],
  sugarcane: ["Sugarcane", "చెరకు", "गन्ना"], millet: ["Millet", "చిరుధాన్యాలు", "मोटा अनाज"],
  chickpea: ["Chickpea", "శనగ", "चना"], soybean: ["Soybean", "సోయాబీన్", "सोयाबीन"],
  mustard: ["Mustard", "ఆవాలు", "सरसों"], mango: ["Mango", "మామిడి", "आम"],
  coconut: ["Coconut", "కొబ్బరి", "नारियल"], guava: ["Guava", "జామ", "अमरूद"],
};
function cropName(crop) { return cropNames[crop]?.[["en", "te", "hi"].indexOf(state.lang)] || crop; }

function historyPage() {
  return `<section class="card history" aria-labelledby="history-title">
    <div class="history-heading"><h1 id="history-title">${escape(t("history"))}</h1>${button(t("newChat"), "plus", "newChat", "primary")}</div>
    <p id="history-voice-status" class="voice-notice" role="status"></p>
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
  if (state.modal === "profile") return profileDialog();
  if (state.modal === "language") {
    const rows = languages.filter(item => item[4]).map(([code, name]) =>
      `<button type="button" class="soft" data-action="set-language" data-code="${code}" aria-pressed="${code === state.lang}">
        ${icon("globe",17)} ${escape(name)}${code === state.lang ? `<span class="check">${icon("check",17)}</span>` : ""}
      </button>`).join("");
    return {
      title: t("languageTitle"),
      body: `<p class="dialog-note">${escape(t("languageHint"))}</p>
      <div class="dialog-actions">${rows}</div>
      ${recognitionSettings()}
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

function recognitionSettings() {
  const choices = speech.choices();
  if (!choices.length) return "";
  const selected = recognitionProvider();
  return `<details><summary>${escape(t("mode"))}</summary>
    ${choices.some(provider => provider === "local" || provider === "wispr") ? `<label class="setting">${escape(t("mode"))}
      <select data-setting="automatic"><option value="false" ${!state.automatic ? "selected" : ""}>${escape(t("fixed"))}</option>
      <option value="true" ${state.automatic ? "selected" : ""}>${escape(t("auto"))}</option></select></label>` : ""}
    <label class="setting">${escape(t("provider"))}<select data-setting="provider">
      ${choices.map(provider => `<option value="${provider}" ${selected === provider ? "selected" : ""}>${escape(t(`${provider}Mode`))}</option>`).join("")}
    </select></label></details>`;
}

function profileDialog() {
  const words = profileCopy[state.lang];
  const title = tools(state.lang).profile;
  const {step, draft, notice} = profileFlow;
  if (step === "loading") return {title, body: `<p role="status">${escape(t("profileLoading"))}</p>`};
  if (step === "unavailable") return {title, body: button(t("profileContinue"), "next", "profile", "primary")};
  if (step === "language") {
    return {title, body: `<p class="profile-question">${escape(t("profileOpening"))}</p>
      <div class="dialog-actions">${languages.filter(item => item[4]).map(([code, name]) =>
        button(name, "globe", "profile-language", "soft", `data-code="${code}" lang="${code}"`)).join("")}</div>
      <p id="profile-interim" class="interim" aria-live="polite"></p>`};
  }
  if (["review", "correction", "saved"].includes(step)) {
    const prompt = step === "saved" ? profileGreeting(draft, state.lang) : t(
      step === "review" ? "profileReview" : "profileCorrection",
    );
    const summary = profileSteps.map(field => {
      const label = words.fields[field][0];
      const value = profileValue(draft, field, state.lang, language(draft.language)[1]) || t("profileUnset");
      return `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd>
        <button type="button" class="clear" data-action="profile-edit" data-field="${field}"
          aria-label="${escape(`${t("profileEdit")} ${label}`)}">${escape(t("profileEdit"))}</button></div>`;
    }).join("");
    return {title, body: `<p class="profile-question">${escape(prompt)}</p>
      ${notice ? `<p class="profile-notice" role="status">${escape(t(notice))}</p>` : ""}
      <dl class="profile-summary">${summary}</dl>
      <div class="profile-actions">${step === "saved"
        ? button(t("profileRead"), "volume", "profile-read")
        : step === "review" ? button(t("profileSave"), "check", "profile-save", "soft", "data-submit") : ""}</div>
      ${step === "saved" ? recognitionSettings() : ""}
      <p id="profile-interim" class="interim" aria-live="polite"></p>`};
  }
  return {title, body: `<p class="profile-question" aria-live="polite">${escape(words.fields[step][1])}</p>
    <div class="profile-actions">${button(t("profileSkip"), "next", "profile-skip")}</div>
    <p id="profile-interim" class="interim" aria-live="polite"></p>
    <details id="profile-typing"><summary>${escape(t("type"))}</summary>
      <form id="profile-answer-form" class="profile-answer-form">
        <input name="answer" aria-label="${escape(words.fields[step][0])}" maxlength="360" required>
        <button type="submit" class="soft" data-submit>${escape(t("profileContinue"))}</button>
      </form>
    </details>`};
}

function pageContent() {
  if (state.view === "home") {
    const task = homePlan?.months[0]?.tasks[0];
    return launcher(state.lang, task ? escape(`${cropName(task.crop)} · ${t(task.action)}`) : "");
  }
  if (state.view === "history") return historyPage();
  if (farmTool) {
    const panel = state.view === "farm" ? planPanel(farmTool.result, farmTool.month, state.lang, cropName, escape)
      : recordsPanel(farmTool.result, farmTool.record, state.lang, cropName, escape);
    return `<div class="tool-content farm-workbench">${voiceCard()}${panel}</div>`;
  }
  if (!voiceTools.has(state.view)) return upcomingTool(state.lang, state.view);
  return `<div class="tool-content">${state.view === "weather" ? '<div id="weather-panel"></div>' : ""}${voiceCard()}</div>`;
}

function render() {
  camera.close();
  document.documentElement.lang = state.lang;
  const footer = voiceTools.has(state.view) ? `<footer class="mode-note"><span>${escape(t(adviceMode === "ai" ? "aiMode" : "demoMode"))}</span></footer>` : "";
  root.innerHTML = `${header()}<main class="wrap main">
    ${pageContent()}${footer}</main>
    <dialog aria-labelledby="dialog-title"></dialog>
  `;
  if (!voiceTools.has(state.view) && !farmTool) root.querySelector("main").insertAdjacentHTML("beforeend",
    '<p class="voice-error" id="page-error" role="alert" hidden></p>');
  if (state.modal) renderDialog();
  updateStatus();
  window.dispatchEvent(new CustomEvent("kisan:render", {
    detail: {language: state.lang, weather: root.querySelector("#weather-panel"),
      install: root.querySelector("#launcher-install")},
  }));
}

function renderDialog() {
  const dialog = document.querySelector("dialog");
  const {title, body} = modalContent();
  dialog.innerHTML = `<div class="dialog-heading"><h2 id="dialog-title">${escape(title)}</h2>
    <div class="dialog-controls">${["profile", "language"].includes(state.modal) ? voiceControl() : ""}
    <button type="button" class="clear" data-action="close" aria-label="${escape(t("close"))}" autofocus>${icon("close",22)}</button></div></div>
    ${body}<p id="dialog-status" role="status"></p><p class="voice-error" id="dialog-error" role="alert" hidden></p>`;
  if (!dialog.open) dialog.showModal();
  dialog.oncancel = event => {
    event.preventDefault();
    closeModal();
  };
}

function updateStatus() {
  const enabled = Boolean(audioReady && handsFree && !voiceIdle);
  const status = state.busy || (state.recording ? "listening" : state.preparing ? "startingMic" :
    state.speaking ? "speaking" : !audioReady ? "startVoice" : enabled ? "voiceReady" : "resumeVoice");
  for (const element of document.querySelectorAll("#home-voice-status, #voice-status, #dialog-status, #history-voice-status")) {
    let text = t(status);
    if (element.id === "dialog-status" && !["profile", "language"].includes(state.modal)) text = "";
    if (status === "listening" && recognitionProvider() === "wispr") text += ` ${t("wisprNotice")}`;
    if (element.textContent !== text) element.textContent = text;
  }
  for (const element of document.querySelectorAll("#voice-error, #dialog-error, #history-error, #page-error")) {
    element.hidden = !state.error;
    if (element.textContent !== (state.error ? t(state.error) : "")) element.textContent = state.error ? t(state.error) : "";
  }
  const interim = document.querySelector(state.modal === "profile" ? "#profile-interim" : "#interim");
  if (interim) interim.textContent = state.interim;
  const label = t(enabled ? "pauseVoice" : audioReady ? "resumeVoice" : "startVoice");
  for (const control of document.querySelectorAll('[data-action="voice-toggle"]')) {
    control.setAttribute("aria-label", label);
    control.title = label;
    control.setAttribute("aria-pressed", String(enabled));
    control.dataset.listening = String(state.recording);
    const symbol = enabled ? "stop" : "mic";
    if (control.dataset.symbol !== symbol) {
      control.dataset.symbol = symbol;
      control.innerHTML = icon(symbol, 20);
    }
  }
  for (const element of document.querySelectorAll("[data-submit], [data-topic], [data-farm-mutation], [data-action='newChat'], [data-action='open']")) {
    element.disabled = Boolean(state.busy);
  }
  scheduleVoice();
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
  if (name === "language" && audioReady) say(t("languageHint"));
}
function closeModal() {
  camera.close();
  cancelListen();
  if (state.modal === "profile" || state.modal === "language") speech.halt();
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

function say(text, lang = state.lang, opening = false) {
  if (!text || document.hidden || !audioReady) return;
  if (state.recording || state.preparing) cancelListen();
  lastSpoken = {text, lang, opening};
  void speech.speak(text, lang, language(lang)[2]);
}

function editingText() {
  return state.typing || document.activeElement?.matches('textarea, input:not([type="file"]), select') ||
    Boolean(document.querySelector("#profile-typing[open]"));
}

function voiceTarget() {
  if (!voiceReady || !audioReady || !handsFree || voiceIdle || document.hidden || state.busy || state.recording ||
      state.preparing || speech.playing || editingText() || performance.now() < voiceCooldownUntil) return null;
  if (state.modal === "language") return "language";
  if (state.modal === "profile" && profileFlow && !["loading", "unavailable"].includes(profileFlow.step)) {
    return "profile";
  }
  if (state.modal || (farmTool && !farmTool.result && !farmTool.loadError)) return null;
  return "conversation";
}

function scheduleVoice(delay = 90) {
  if (voiceTimer || !voiceTarget()) return;
  voiceTimer = setTimeout(() => {
    voiceTimer = null;
    const target = voiceTarget();
    if (!target) return;
    if (welcomePending && target === "conversation") {
      welcomePending = false;
      const greeting = savedProfile?.name ? profileGreeting(savedProfile, state.lang) : t("hello");
      say(`${greeting} ${t("welcomeIntro")}`, state.lang, true);
      return;
    }
    if (!speech.choices().length) {
      pauseVoice();
      showError("voiceUnavailable");
      return;
    }
    if (farmTool?.result && !farmTool.announced && !state.modal) {
      farmTool.announced = true;
      say(t(farmTool.result.missing || (farmTool.view === "farm" ? "farmHint" : "recordsHint")));
      return;
    }
    void record(target === "language" || (target === "profile" && profileFlow.step === "language"));
  }, delay);
}

function unlockVoice() {
  speech.unlock();
  audioReady = true;
  if (voiceIdle) {
    voiceIdle = false;
    quietTurns = 0;
  }
  updateStatus();
}

function pauseVoice() {
  handsFree = null;
  voiceIdle = false;
  clearTimeout(voiceTimer);
  voiceTimer = null;
  cancelListen();
  speech.halt();
  updateStatus();
}

function resumeVoice() {
  handsFree ??= {};
  quietTurns = 0;
  voiceRetries = 0;
  voiceCooldownUntil = 0;
  resetFeedback();
  unlockVoice();
}

function retryQuietTurn() {
  clearTimeout(voiceTimer);
  voiceTimer = null;
  if (++quietTurns >= 3) voiceIdle = true;
  else scheduleVoice(400);
  updateStatus();
}

function applyLanguage(code) {
  state.lang = code;
  state.replyLanguage = code;
  if (farmTool) farmTool.reply = "";
  if (local.get("km-auto") == null) state.automatic = false;
  local.set("km-language", code);
}

function selectLanguage(code, greet = true) {
  if (!supported.has(code)) return showError("unavailableLang");
  closeModal();
  applyLanguage(code);
  render();
  document.querySelector('[data-action="profile"]')?.focus();
  if (greet && audioReady) {
    welcomePending = false;
    say(t("greeting"));
  }
}

const profileIsOpen = flow => state.modal === "profile" && profileFlow === flow;

function speakProfile() {
  const flow = profileFlow;
  const {step, draft, editing, notice} = flow;
  const words = profileCopy[state.lang];
  let prompt;
  if (step === "language") prompt = words.profileOpening;
  else if (step === "saved") prompt = [profileGreeting(draft, state.lang), words[notice]].filter(Boolean).join(" ");
  else if (step === "review") prompt = [
    spokenProfileText(draft, state.lang, language(draft.language)[1]).slice(0, 1650), words.profileReview,
  ].join(" ");
  else if (step === "correction") prompt = words.profileCorrection;
  else prompt = `${step === "acres" && draft.name && !editing ? profileGreeting(draft, state.lang) + " " : ""}${words.fields[step][1]}`;
  if (audioReady && (step === "language" || (step === "saved" && draft.name))) welcomePending = false;
  say(prompt);
}

function showProfileStep(step) {
  profileFlow.step = step;
  profileFlow.retries = 0;
  resetFeedback();
  renderDialog();
  updateStatus();
  speakProfile();
}

function retryProfile(key) {
  const flow = profileFlow;
  flow.retries = (flow.retries || 0) + 1;
  if (flow.retries >= 3) pauseVoice();
  showError(key, true);
}

async function openFarmProfile(trigger) {
  if (state.busy) return;
  const flow = {step: "loading", draft: emptyProfile(state.lang), revision: 0, editing: false};
  profileFlow = flow;
  openModal("profile", trigger);
  try {
    const current = await api("/api/farm-profile");
    if (!profileIsOpen(flow)) return;
    savedProfile = current.profile;
    flow.revision = current.revision;
    if (savedProfile) {
      flow.draft = {...savedProfile, language: state.lang};
      showProfileStep("saved");
    } else showProfileStep("language");
  } catch (error) {
    if (!profileIsOpen(flow)) return;
    flow.step = "unavailable";
    renderDialog();
    showError(error.message);
  }
}

function chooseProfileLanguage(code) {
  if (!supported.has(code) || profileFlow.step !== "language") return;
  cancelListen();
  speech.halt();
  profileFlow.draft.language = code;
  applyLanguage(code);
  profileFlow.step = profileFlow.editing ? "review" : "name";
  profileFlow.editing = false;
  profileFlow.retries = 0;
  resetFeedback();
  render();
  speakProfile();
}

function nextProfileField(patch) {
  const flow = profileFlow;
  Object.assign(flow.draft, patch);
  let next = flow.editing ? "review" : profileSteps[profileSteps.indexOf(flow.step) + 1] || "review";
  if (next === "boundaries" && flow.draft.boundaries.length) next = "review";
  flow.editing = false;
  showProfileStep(next);
}

function editProfileField(field) {
  if (state.busy || !profileSteps.includes(field)) return;
  cancelListen();
  speech.halt();
  profileFlow.editing = true;
  profileFlow.notice = null;
  showProfileStep(field);
}

function skipProfileField() {
  if (state.busy || !profileSteps.slice(1).includes(profileFlow.step)) return;
  cancelListen();
  speech.halt();
  const field = profileFlow.step;
  nextProfileField({[field]: emptyProfile(state.lang)[field]});
}

async function saveProfile() {
  if (state.busy || profileFlow.step !== "review") return;
  const flow = profileFlow;
  cancelListen();
  speech.halt();
  state.busy = "profileSaving";
  resetFeedback();
  updateStatus();
  try {
    const result = await api("/api/farm-profile", json({profile: flow.draft, revision: flow.revision}));
    savedProfile = result.profile;
    if (!profileIsOpen(flow)) return;
    flow.draft = {...result.profile};
    flow.revision = result.revision;
    flow.notice = "profileSaved";
    showProfileStep("saved");
  } catch (error) {
    if (profileIsOpen(flow)) showError(error.message, true);
  } finally {
    state.busy = null;
    updateStatus();
  }
}

async function profileAnswer(text, alternatives) {
  const flow = profileFlow;
  if (state.busy) return;
  const voiceCommand = command(text);
  if (voiceCommand === "back") return closeModal();
  if (voiceCommand === "stop") return pauseVoice();
  if (voiceCommand === "repeat") return speakProfile();
  const step = flow.step;
  if (step === "saved") {
    if (voiceCommand === "language") return editProfileField("language");
    closeModal();
    return handleVoice(text);
  }
  if (step === "language") {
    const code = spokenLanguage(text, alternatives);
    if (code) chooseProfileLanguage(code);
    else retryProfile("unsupported");
    return;
  }
  if (!text.trim()) return retryProfile("noSpeech");
  const reviewing = ["review", "correction"].includes(step);
  const action = profileCommand(text, state.lang, reviewing);
  if (reviewing) {
    if (action === "save") return step === "review" ? saveProfile() : showProfileStep("review");
    if (profileSteps.includes(action)) return editProfileField(action);
    if (action === "change") return showProfileStep("correction");
    return retryProfile(step === "review" ? "profileConfirmError" : "profileCorrection");
  }
  if (action === "skip") return skipProfileField();
  state.busy = "thinking";
  updateStatus();
  try {
    const patch = await api("/api/farm-profile/answer", json({field: step, text: text.slice(0, 360)}));
    if (profileIsOpen(flow)) nextProfileField(patch);
  } catch (error) {
    if (profileIsOpen(flow)) retryProfile(error.message);
  } finally {
    state.busy = null;
    updateStatus();
  }
}

async function record(languagePicker = false) {
  if (!voiceTarget()) return;
  const farm = state.modal === "profile";
  const automatic = !farm && !farmTool && state.automatic;
  resetFeedback();
  const entry = language(automatic && !languagePicker ? conversationLanguage() : state.lang);
  const chosen = recognitionProvider(languagePicker);
  const mode = automatic || languagePicker ? "auto" : state.lang;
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
    }, {fallback: farm || farmTool || languagePicker ? state.lang : conversationLanguage(), pauseDetection: true,
      languageChoice: languagePicker});
    if (token !== gesture) return;
    state.busy = null;
    state.recording = false;
    state.preparing = false;
    state.interim = result.text || "";
    updateStatus();
    voiceRetries = 0;
    if (!result.text) return retryQuietTurn();
    quietTurns = 0;
    if (farm) {
      await profileAnswer(state.interim, result.alternatives);
      return;
    }
    if (languagePicker) {
      const code = spokenLanguage(state.interim, result.alternatives);
      if (code) selectLanguage(code);
      else showError("unsupported", true);
      return;
    }
    if (mode === "auto" && result.language && !supported.has(result.language)) {
      return showError("unavailableLang", true);
    }
    await handleVoice(result.text, supported.has(result.language) ? result.language : undefined);
  } catch (error) {
    if (token !== gesture) return;
    state.busy = null;
    state.recording = false;
    state.preparing = false;
    if (error.message === "noSpeech") return retryQuietTurn();
    if (handsFree && !["permission", "cancelled"].includes(error.message) && error.name !== "AbortError"
        && voiceRetries < MAX_VOICE_RETRIES) {
      // A busy or briefly unavailable recognizer usually works a moment later: keep hands-free on.
      voiceRetries++;
      updateStatus();
      holdVoice(600 * voiceRetries);
      return;
    }
    voiceRetries = 0;
    pauseVoice();
    if (error.name !== "AbortError" && error.message !== "cancelled") showError(error.message, true);
  }
}

function spokenTool(text) {
  const key = value => voiceCommandPhrase(value.replaceAll("&", " and "));
  const name = key(text).replace(/^(open|go to|show)\s+/u, "").replace(/\s+(తెరవండి|తెరువు|खोलिए|खोलें|खोलो)$/u, "");
  const views = [...voiceTools, ...farmTools, "home", "profile", "history", "care", "soil", "nearby"];
  return views.find(view => Object.keys(copy).some(lang => {
    const label = view === "home" ? copy[lang].home : tools(lang)[view];
    return label && key(label) === name;
  }));
}

async function handleVoice(text, speechLanguage) {
  if (await runCommand(command(text), text)) return;
  const view = spokenTool(text);
  if (view) return openTool(view);
  if (farmTool) return farmToolTurn(text);
  if (!voiceTools.has(state.view)) home({view: "ask"});
  await submit(text, voiceTopics[state.view], speechLanguage);
}

async function ensureConversation() {
  if (!state.chat) state.chat = await api("/api/conversations", json({language: state.lang}));
  return state.chat.id;
}

async function transact(update, busy) {
  if (state.busy) return;
  const session = handsFree;
  cancelListen();
  speech.halt();
  resetFeedback();
  state.busy = busy;
  updateStatus();
  try {
    const id = await ensureConversation();
    state.chat = await update(id);
    if (!voiceTools.has(state.view)) {
      state.view = "ask";
      activeVoiceTool = "ask";
      farmTool = null;
    }
    state.draft = "";
    const last = state.chat.messages.at(-1);
    if (last) state.replyLanguage = last.language;
    render();
    if (last && (!session || session === handsFree)) say(last.text, last.language);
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

function farmToolPrompt() {
  if (farmTool.reply) return `<p class="workbench-prompt" aria-live="polite">${escape(farmTool.reply)}</p>`;
  if (farmTool.loadError) return button(t("retryTool"), "history", "tool-retry");
  if (!farmTool.result) return `<p class="workbench-prompt" role="status">${escape(t("loadingTool"))}</p>`;
  const question = farmTool.view === "farm" && farmTool.result.missing ? t(farmTool.result.missing) : "";
  const example = farmTool.view === "farm" ? t(question ? "planExample" : "planNextExample")
    : t(farmTool.result.totals.count ? "recordsNextExample" : "recordExample");
  const prompt = question && farmTool.result.missing !== "planDistrict" ? question
    : [question, `${t("available")} “${example}”`].filter(Boolean).join(" ");
  return `<p class="workbench-prompt" aria-live="polite">${escape(prompt)}</p>`;
}

function recordsRequest(scope = {}) {
  const params = new URLSearchParams();
  if (scope.crop) params.set("crop", scope.crop);
  if (scope.field) params.set("field", scope.field);
  return api(`/api/farm-records?${params}`);
}

async function loadFarmTool(tool, scope) {
  const revision = tool.revision;
  try {
    const result = tool.view === "farm" ? await api("/api/farm-plan") : await recordsRequest(scope);
    if (farmTool !== tool || revision !== tool.revision) return;
    tool.result = result;
    if (tool.view === "farm") homePlan = result;
    tool.loadError = false;
    render();
  } catch (error) {
    if (farmTool !== tool || revision !== tool.revision) return;
    tool.loadError = true;
    render();
    showError(error.message);
  }
}

async function farmToolJob(operation) {
  if (!farmTool || state.busy) return;
  const tool = farmTool, session = handsFree;
  tool.revision++;
  cancelListen();
  speech.halt();
  resetFeedback();
  state.busy = "thinking";
  updateStatus();
  let reply;
  try {
    reply = await operation(tool);
    tool.loadError = false;
    if (reply) tool.reply = reply;
    state.draft = "";
  } catch (error) {
    if (["planDistrict", "planWater", "recordAmount", "recordKind", "recordDate", "recordScope"].includes(error.message)) {
      tool.reply = reply = t(error.message);
    } else showError(error.message, true);
  } finally {
    state.busy = null;
    if (farmTool === tool) {
      render();
      if (reply && (!session || handsFree === session)) say(reply);
    }
  }
}

function farmToolTurn(text) {
  const input = text.slice(0, 360);
  if (farmTool.view === "farm") {
    return farmToolJob(async tool => {
      tool.result = await api("/api/farm-plan", json({text: input}));
      homePlan = tool.result;
      tool.month = tool.result.focus ?? 0;
      return planReply(tool.result, state.lang, cropName);
    });
  }
  const action = recordDecision(input);
  if (farmTool.record && action === "cancel") return cancelRecord();
  if (farmTool.record?.kind && farmTool.record.amount_paise && action === "save") return saveRecord();
  return farmToolJob(async tool => {
    const outcome = await api("/api/farm-records/interpret", json({text: input, draft: tool.record || {}}));
    if (outcome.intent === "summary") {
      tool.result = outcome.records;
      return recordsReply(tool.result, state.lang, cropName);
    }
    if (outcome.intent === "help") return t("recordExample");
    tool.record = outcome.draft;
    tool.recordId = uid();
    return outcome.missing ? t(outcome.missing)
      : `${recordReadback(tool.record, state.lang, cropName)} ${t("confirmRecord")}`;
  });
}

function cancelRecord() {
  return farmToolJob(tool => {
    tool.record = null;
    tool.recordId = null;
    return t("cancelRecord");
  });
}

function saveRecord() {
  if (!farmTool?.record?.kind || !farmTool.record.amount_paise) return;
  return farmToolJob(async tool => {
    const entry = await api("/api/farm-records", json({...tool.record, id: tool.recordId}));
    tool.result = await recordsRequest(tool.result?.scope);
    tool.record = null;
    tool.recordId = null;
    return `${t("savedRecord")} ${recordReadback(entry, state.lang, cropName)}`;
  });
}

function selectPlanMonth(index, aloud = false) {
  if (state.busy || !farmTool?.result?.months[index]) return;
  farmTool.month = index;
  if (aloud) {
    const model = {...farmTool.result, focus: index, action: null, requested_crops: []};
    return say(planReply(model, state.lang, cropName));
  }
  root.querySelector(".farm-calendar").outerHTML = planPanel(farmTool.result, index, state.lang, cropName, escape);
  root.querySelector(`[data-action="plan-month"][data-index="${index}"]`)?.focus();
}

function upload(file) {
  if (!file) return;
  const kind = file.type.startsWith("video/") || /\.(mp4|mov|webm|avi)$/i.test(file.name) ? "video" : "image";
  const turn = uid();
  closeModal();
  if (file.size > (kind === "video" ? 20_000_000 : 8_000_000)) return showError("large", true);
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
  state.busy = "thinking";
  updateStatus();
  try {
    state.previous = await api("/api/conversations");
    farmTool = null;
    state.typing = false;
    state.view = "history";
    render();
    window.scrollTo(0, 0);
  } catch (error) {
    showError(error.message);
  } finally {
    state.busy = null;
    updateStatus();
  }
}

function home({clear = false, view = "home", scope} = {}) {
  if (state.busy) return;
  cancelListen();
  speech.halt();
  resetFeedback();
  quietTurns = 0;
  state.typing = false;
  if (clear) {
    state.chat = null;
    state.replyLanguage = null;
    state.draft = "";
    lastSpoken = null;
  }
  state.view = view;
  farmTool = farmTools.has(view) ? {view, result: null, record: null, month: 0, revision: 0} : null;
  if (voiceTools.has(view)) activeVoiceTool = view;
  render();
  if (farmTool) void loadFarmTool(farmTool, scope);
  window.scrollTo(0, 0);
}

function openTool(view, trigger) {
  if (view === "profile") return openFarmProfile(trigger);
  if (view === "history") return showHistory();
  home({view, clear: farmTools.has(view) || (view !== activeVoiceTool && voiceTools.has(view))});
}

async function openConversation(id) {
  if (state.busy) return;
  speech.halt();
  cancelListen();
  resetFeedback();
  state.busy = "thinking";
  updateStatus();
  try {
    state.chat = await api(`/api/conversations/${id}`);
    farmTool = null;
    state.replyLanguage = state.chat.language;
    state.view = "ask";
    activeVoiceTool = "ask";
    lastSpoken = null;
    state.draft = "";
    state.typing = false;
    render();
    document.querySelector(".conversation")?.scrollIntoView({block: "nearest"});
  } catch (error) {
    showError(error.message);
  } finally {
    state.busy = null;
    updateStatus();
  }
}

async function runCommand(action, text = "") {
  if (!action) return false;
  if (action === "newChat") {
    home({clear: true, view: voiceTools.has(state.view) || farmTool ? state.view : "ask"});
    if (audioReady) welcomePending = false;
    say(t("greeting"));
  } else if (action === "language") {
    const requested = spokenLanguage(text);
    if (requested) selectLanguage(requested);
    else openModal("language");
  } else if (action === "repeat") {
    const answer = state.chat?.messages.findLast(item => item.role === "assistant");
    if (farmTool?.reply) say(farmTool.reply);
    else if (answer && !farmTool) say(answer.text, answer.language);
    else if (lastSpoken) say(lastSpoken.text, lastSpoken.lang);
    else say(t("greeting"));
  } else if (action === "stop") {
    pauseVoice();
  } else if (action === "back") {
    if (state.modal) closeModal();
    else if (state.view === "history" || farmTool) home();
    else if (state.chat) await showHistory();
    else home();
  } else if (action === "camera") {
    openModal("camera");
  } else if (action === "history") {
    await showHistory();
  } else if (action === "another") {
    if (!voiceTools.has(state.view) && !farmTool) home({view: "ask"});
    scheduleVoice();
  }
  return true;
}

async function deleteConversation(id) {
  if (state.busy) return;
  cancelListen();
  speech.halt();
  if (!window.confirm(t("confirmDelete"))) return;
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
  const {action, code, index, id, field} = target.dataset;
  if (action === "voice-toggle") return handsFree && audioReady && !voiceIdle ? pauseVoice() : resumeVoice();
  if (action === "quick-ask" && !audioReady) return resumeVoice();
  unlockVoice();
  if (action === "theme") return applyTheme(theme === "dark" ? "light" : "dark", true);
  if (action === "home") home();
  else if (action === "quick-ask") openTool("ask");
  else if (action === "home-plan-read" && homePlan) say(planReply(homePlan, state.lang, cropName));
  else if (action === "tool") void openTool(target.dataset.view);
  else if (action === "profile") void openFarmProfile(target);
  else if (action === "profile-language") chooseProfileLanguage(code);
  else if (action === "profile-skip") skipProfileField();
  else if (action === "profile-edit") editProfileField(field);
  else if (action === "profile-save") void saveProfile();
  else if (action === "profile-read") say(spokenProfileText(profileFlow.draft, state.lang, language(profileFlow.draft.language)[1]));
  else if (action === "open") openConversation(id);
  else if (action === "delete") void deleteConversation(id);
  else if (action === "tool-retry") void loadFarmTool(farmTool, farmTool.result?.scope);
  else if (action === "plan-month") selectPlanMonth(Number(index));
  else if (action === "plan-read") selectPlanMonth(farmTool.month, true);
  else if (action === "plan-costs") home({view: "records", clear: true, scope: {crop: target.dataset.crop}});
  else if (action === "plan-weather") {
    if (state.busy) return;
    const district = farmTool.result.district[0];
    home({view: "weather", clear: true});
    void submit(district, "weather", state.lang);
  }
  else if (action === "records-read") say(recordsReply(farmTool.result, state.lang, cropName));
  else if (action === "record-filter") void farmToolJob(async tool => {
    tool.result = await recordsRequest({crop: target.dataset.crop, field: target.dataset.field});
    return recordsReply(tool.result, state.lang, cropName);
  });
  else if (action === "record-save") void saveRecord();
  else if (action === "record-cancel") void cancelRecord();
  else if (action === "record-remove" && !state.busy) {
    cancelListen();
    speech.halt();
    if (window.confirm(t("removeRecord"))) void farmToolJob(async tool => {
      await api(`/api/farm-records/${encodeURIComponent(id)}`, {method: "DELETE"});
      tool.result = await recordsRequest(tool.result?.scope);
      return t("deletedRecord");
    });
  }
  else if (action === "close") closeModal();
  else if (action === "language" || action === "camera" || action === "help") openModal(action, target);
  else if (action === "set-language") selectLanguage(code);
  else if (action === "unsupported-language") showError("unavailableLang");
  else if (action === "video-quick") {
    openModal("camera", target);
    document.getElementById("pick-file")?.setAttribute("accept", "video/*");
    document.getElementById("pick-file")?.click();
  }
  else if (action === "type") {
    state.typing = !state.typing;
    if (state.typing) cancelListen();
    const form = document.querySelector("#text-form");
    form.hidden = !state.typing;
    target.setAttribute("aria-expanded", String(state.typing));
    if (state.typing) form.querySelector("textarea").focus();
    updateStatus();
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
  if (event.target.id === "profile-answer-form") {
    event.preventDefault();
    if (state.busy) return;
    const text = event.target.elements.answer.value.trim();
    cancelListen();
    speech.halt();
    await profileAnswer(text);
    return;
  }
  if (event.target.id !== "text-form") return;
  event.preventDefault();
  unlockVoice();
  const text = state.draft.trim();
  if (!text || state.busy) return;
  if (await runCommand(command(text), text)) return;
  if (farmTool) await farmToolTurn(text);
  else await submit(text, voiceTopics[state.view]);
  // Keep the keyboard on the question box so a typed demo can continue.
  if (state.typing) document.querySelector("#question")?.focus({preventScroll: true});
});

root.addEventListener("keydown", event => {
  // Enter sends; Shift+Enter adds a line. Skip while an IME is composing Telugu or Hindi text.
  if (event.target.id !== "question" || event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  event.target.form?.requestSubmit();
});

root.addEventListener("toggle", event => {
  if (event.target.id !== "profile-typing" || !event.target.isConnected) return;
  if (event.target.open) cancelListen();
  updateStatus();
}, true);

root.addEventListener("focusin", () => {
  if (editingText() && (state.recording || state.preparing)) {
    cancelListen();
    updateStatus();
  }
});
root.addEventListener("focusout", () => setTimeout(scheduleVoice, 0));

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

function suspendVoice() {
  camera.close();
  clearTimeout(voiceTimer);
  voiceTimer = null;
  cancelListen();
  speech.halt();
  updateStatus();
}

window.addEventListener("pagehide", suspendVoice);
window.addEventListener("pageshow", () => updateStatus());

window.addEventListener("kisan:speech-ready", () => {
  if (audioReady && state.error === "voiceUnavailable") {
    handsFree ??= {};
    resetFeedback();
  }
  updateStatus();
});

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    if (!speech.nativeDialog) suspendVoice();
  } else updateStatus();
});

const configResults = await Promise.allSettled([api("/api/languages"), api("/api/config")]);
if (configResults[0].status === "fulfilled") languages = configResults[0].value;
if (configResults[1].status === "fulfilled") {
  adviceMode = configResults[1].value.mode;
  speechPreference = configResults[1].value.speech_preference;
  speech = new Speech(configResults[1].value.speech, speaking, playbackFailed);
}
render();
if (configResults[1].status === "fulfilled") {
  const profileRequest = new AbortController();
  const profileTimeout = setTimeout(() => profileRequest.abort(), 2500);
  try {
    const {profile} = await api("/api/farm-profile", {signal: profileRequest.signal});
    savedProfile = profile;
    if (profile && !local.get("km-language") && !state.modal && !editingText()) {
      applyLanguage(profile.language);
      render();
    }
  } catch { /* Start with the last language stored on this device. */ }
  finally { clearTimeout(profileTimeout); }
  if (state.view === "home") void api("/api/farm-plan").then(plan => {
      if (state.view !== "home" || homePlan) return;
      homePlan = plan;
      if (plan.months[0]?.tasks.length && !state.modal && !state.speaking) render();
  }).catch(() => {});
}
voiceReady = true;
audioReady = speech.prepare() || audioReady;
updateStatus();
