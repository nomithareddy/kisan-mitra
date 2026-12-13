import {farmToolCopy} from "./farm-tool-copy.js";
import {voiceCommandPhrase} from "./copy.js";
import {icon} from "./icons.js";

export const farmTools = new Set(["farm", "records"]);
const locales = {en: "en-IN", te: "te-IN", hi: "hi-IN"};
const formatDate = (date, lang, options) =>
  new Intl.DateTimeFormat(locales[lang], {...options, timeZone: "UTC"}).format(new Date(date));
const money = (amount, lang) => new Intl.NumberFormat(locales[lang], {
  style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2,
}).format(amount / 100);
const unique = items => [...new Set(items)];
const phrase = (label, ...parts) => `${[label, ...parts].join(", ")}.`;
const cropList = (items, cropName) => unique(items.map(cropName)).join(", ");
const taskIcons = {prepare: "soil", sow: "farm", scout: "leaf", harvest: "check", market: "wallet"};

function tasksIn(month, result) {
  return month.tasks.filter(task => (!result.action || task.action === result.action)
    && (!result.requested_crops.length || result.requested_crops.includes(task.crop)));
}

export function planReply(result, lang, cropName) {
  const copy = farmToolCopy[lang];
  if (result.missing) return copy[result.missing];
  if (result.requested_crops.length && result.requested_crops.every(crop => result.uncovered.includes(crop))) {
    return phrase(copy.uncovered, cropList(result.requested_crops, cropName));
  }
  if (result.action && result.focus == null) {
    const groups = new Map();
    for (const month of result.months) {
      for (const task of tasksIn(month, result)) {
        const key = `${cropName(task.crop)}, ${copy[task.season]}`;
        const times = groups.get(key) || [];
        times.push(formatDate(month.date, lang, {month: "long"}));
        groups.set(key, times);
      }
    }
    if (groups.size) return `${copy[result.action]}. ${[...groups].slice(0, 4)
      .map(([key, times]) => phrase(key, ...unique(times))).join(" ")} ${copy.calendarNote}`;
  }
  const month = result.months[result.focus ?? 0];
  const tasks = tasksIn(month, result).filter(task => task.action !== "market" || result.action === "market");
  const withheld = cropList(result.withheld.map(task => task.crop), cropName);
  return [!result.action && result.focus === 0 ? copy.planReady : "", formatDate(month.date, lang, {month: "long"}) + ".",
    tasks.length ? tasks.slice(0, 4).map(task => phrase(copy[task.action], cropName(task.crop), copy[task.season])).join(" ") : copy.noTasks,
    withheld ? phrase(copy.withheld, withheld) : ""].filter(Boolean).join(" ");
}

export function planPanel(result, index, lang, cropName, escape) {
  const copy = farmToolCopy[lang];
  if (!result?.months.length) return "";
  const active = result.months[index];
  const localeIndex = ["en", "te", "hi"].indexOf(lang);
  const tags = [
    copy[result.settings.water],
    result.acres == null ? "" : `${new Intl.NumberFormat(locales[lang]).format(result.acres)} ${copy.acres}`,
    result.settings.from_profile ? copy.profileCrops : "",
  ].filter(Boolean);
  return `<section class="farm-calendar card" aria-label="${escape(copy.calendar)}">
    <header class="farm-card-header">
      <div><p>${escape(copy.calendarLabel)}</p><h2>${escape(result.district[localeIndex])}</h2></div>
      <button class="soft" type="button" data-action="plan-weather">${icon("cloud", 17)}<span>${escape(copy.checkWeather)}</span></button>
    </header>
    <p class="farm-context">${escape(tags.join(" · "))}</p>
    <div class="crop-chips">${result.settings.crops.map(crop => `<button class="crop-chip" type="button" data-action="plan-costs"
      data-crop="${escape(crop)}" aria-label="${escape(`${copy.cropCosts} · ${cropName(crop)}`)}">${escape(cropName(crop))}${icon("wallet", 15)}</button>`).join("")}</div>
    <div class="month-grid" role="group" aria-label="${escape(copy.calendar)}">${result.months.map((month, number) =>
      `<button class="month-button" type="button" data-action="plan-month" data-index="${number}"
        aria-pressed="${index === number}" aria-label="${escape(formatDate(month.date, lang, {month: "long", year: "numeric"}))}">
        <span>${escape(formatDate(month.date, lang, {month: "short"}))}</span>
        ${month.tasks.length ? '<i aria-hidden="true"></i>' : ""}
      </button>`).join("")}</div>
    <div class="month-detail">
      <div class="month-detail-heading"><h3>${escape(formatDate(active.date, lang, {month: "long", year: "numeric"}))}</h3>
        <button class="clear" type="button" data-action="plan-read" aria-label="${escape(copy.hear)}">${icon("volume", 20)}</button></div>
      ${active.tasks.length ? `<ul class="farm-tasks">${active.tasks.map(task =>
        `<li><span class="task-icon" data-task="${task.action}">${icon(taskIcons[task.action], 18)}</span>
          <div><strong>${escape(copy[task.action])}</strong>
          <small>${escape(cropName(task.crop))} · ${escape(copy[task.season])}</small></div></li>`).join("")}</ul>`
        : `<p class="farm-context">${escape(copy.noTasks)}</p>`}
    </div>
    ${result.withheld.length ? `<p class="farm-notice">${escape(copy.withheld)} · ${escape(cropList(result.withheld.map(row => row.crop), cropName))}</p>` : ""}
    ${result.uncovered.length ? `<p class="farm-notice">${escape(copy.uncovered)} · ${escape(cropList(result.uncovered, cropName))}
      <br>${escape(copy.knownCrops)} · ${escape(cropList(result.available_crops, cropName))}</p>` : ""}
    <p class="farm-note">${escape(copy.calendarNote)}</p>
    ${result.sources.length ? `<details class="farm-sources"><summary>${escape(copy.sourceDetails)}</summary>
      <ul>${result.sources.map(source => `<li><a href="${escape(source.url)}" target="_blank" rel="noopener noreferrer">${escape(source.label)}</a></li>`).join("")}</ul>
    </details>` : ""}
  </section>`;
}

function scopeName(entry, lang, cropName) {
  return [entry.crop ? cropName(entry.crop) : "", entry.field].filter(Boolean).join(" · ") || farmToolCopy[lang].farmGeneral;
}

function spokenAmount(paise, lang) {
  const copy = farmToolCopy[lang];
  const format = new Intl.NumberFormat(locales[lang], {useGrouping: false});
  const magnitude = Math.abs(paise);
  return [paise < 0 ? copy.minus : "", format.format(Math.floor(magnitude / 100)), copy.rupees,
    magnitude % 100 ? `${format.format(magnitude % 100)} ${copy.paise}` : ""].filter(Boolean).join(" ");
}

export function recordReadback(entry, lang, cropName) {
  const copy = farmToolCopy[lang];
  const when = formatDate(entry.occurred, lang, {dateStyle: "medium"});
  const details = [scopeName(entry, lang, cropName), entry.item ? copy[entry.item] : "", when].filter(Boolean);
  return phrase(copy[entry.kind], spokenAmount(entry.amount_paise, lang), ...details);
}

export function recordDecision(text) {
  const clean = voiceCommandPhrase(text);
  if (/^(?:yes|(?:yes )?save(?: it| (?:the |this )?entry)?|correct|అవును|అవునండి|సరే|సేవ్|(?:అవును )?సేవ్? (?:చేయండి|చెయ్యండి|చేయం డి)|భద్రపరచండి|हाँ|हां|सेव|सेव करो|सेव करें|दर्ज करें)$/.test(clean)) return "save";
  if (/^(?:no|cancel|cancel draft|discard|లేదు|రద్దు|రద్దు చేయండి|नहीं|रद्द करो|रद्द करें)$/.test(clean)) return "cancel";
}

export function recordsReply(result, lang, cropName) {
  const copy = farmToolCopy[lang];
  const {sales, costs, count} = result.totals;
  if (!count) return copy.noRecords;
  const scope = result.scope.crop || result.scope.field ? scopeName(result.scope, lang, cropName) : copy.allRecords;
  return `${scope}. ${phrase(copy.sales, spokenAmount(sales, lang))} ${phrase(copy.costs, spokenAmount(costs, lang))} ${phrase(copy.net, spokenAmount(sales - costs, lang))}`;
}

function reviewPanel(draft, lang, cropName, escape) {
  const copy = farmToolCopy[lang];
  if (!draft?.kind || !draft.amount_paise || !draft.occurred) return "";
  const details = [scopeName(draft, lang, cropName), draft.item ? copy[draft.item] : "",
    formatDate(draft.occurred, lang, {dateStyle: "medium"})].filter(Boolean);
  return `<section class="record-review card" aria-label="${escape(copy.recordPreview)}">
    <div class="record-review-heading"><div><p>${escape(copy.recordPreview)}</p><h2>${escape(copy[draft.kind])}</h2></div>
      <strong>${escape(money(draft.amount_paise, lang))}</strong></div>
    <p>${escape(details.join(" · "))}</p>
    <div class="record-review-buttons">
      <button class="primary" type="button" data-action="record-save" data-farm-mutation>${icon("check", 18)}${escape(copy.saveRecord)}</button>
      <button class="soft" type="button" data-action="record-cancel" data-farm-mutation>${escape(copy.cancelDraft)}</button>
    </div></section>`;
}

export function recordsPanel(result, draft, lang, cropName, escape) {
  const copy = farmToolCopy[lang];
  const confirm = reviewPanel(draft, lang, cropName, escape);
  if (!result) return confirm;
  const {totals, scope, entries, groups} = result;
  const filtered = scope.crop || scope.field;
  const sums = [["sales", totals.sales], ["costs", totals.costs], ["net", totals.sales - totals.costs]];
  return `${confirm}<section class="farm-ledger card" aria-label="${escape(copy.recorded)}">
    <header class="farm-card-header">
      <div><p>${escape(copy.recorded)}</p><h2>${escape(filtered ? scopeName(scope, lang, cropName) : copy.allRecords)}</h2></div>
      <div class="summary-controls">
        ${filtered ? `<button class="soft" type="button" data-action="record-filter">${escape(copy.all)}</button>` : ""}
        <button class="clear" type="button" data-action="records-read" aria-label="${escape(copy.hear)}">${icon("volume", 20)}</button>
      </div>
    </header>
    <dl class="ledger-totals">
      ${sums.map(([key, value]) => `<div data-total="${key}" class="${key === "net" && value < 0 ? "negative" : ""}">
        <dt>${escape(copy[key])}</dt><dd>${escape(money(value, lang))}</dd></div>`).join("")}
    </dl>
    <p class="farm-note">${escape(copy.recordCaveat)}</p>
    ${groups.length && !filtered ? `<details class="farm-sources"><summary>${escape(copy.breakdown)}</summary>
      <div class="ledger-groups">${groups.map(group => {
        const amounts = `<span>${escape(scopeName(group, lang, cropName))}</span><strong>${escape(money(group.sales - group.costs, lang))}</strong>`;
        return group.crop || group.field ? `<button class="soft" type="button" data-action="record-filter"
          data-crop="${escape(group.crop || "")}" data-field="${escape(group.field)}">${amounts}</button>`
          : `<div class="soft">${amounts}</div>`;
      }).join("")}</div></details>` : ""}
    ${entries.length ? `<h3 class="ledger-recent">${escape(copy.recent)}</h3><ul class="ledger-entries">${entries.map(entry =>
      `<li><span class="entry-icon" data-kind="${entry.kind}">${icon(entry.kind === "sale" ? "chart" : "wallet", 18)}</span>
        <div><strong>${escape(copy[entry.kind])}</strong><small>${escape(scopeName(entry, lang, cropName))}
          ${entry.item ? ` · ${escape(copy[entry.item])}` : ""} · ${escape(formatDate(entry.occurred, lang, {dateStyle: "medium"}))}</small></div>
        <strong class="entry-amount" data-kind="${entry.kind}">${entry.kind === "sale" ? "+" : "−"}${escape(money(entry.amount_paise, lang))}</strong>
        <button class="clear delete-entry" type="button" data-action="record-remove" data-id="${escape(entry.id)}" data-farm-mutation
          aria-label="${escape(copy.removeRecord)}">${icon("close", 17)}</button></li>`).join("")}</ul>`
      : `<p class="farm-context ledger-recent">${escape(copy.noRecords)}</p>`}
  </section>`;
}
