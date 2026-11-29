// @ts-check
/**
 * Saans frontend ES module: plain DOM, no libraries, strict textContent DOM updates.
 */

import { formatCigs, formatShare, formatUgm3 } from "./format.js";

const STORAGE_KEY = "saans_profile_v1";

/** @type {Record<string, string>} */
const CAT_MARKERS = {
  good: "G",
  satisfactory: "S",
  moderate: "M",
  poor: "P",
  very_poor: "VP",
  severe: "SV",
};

const WHATIF_OPTIONS = [
  "wear_n95_outdoors",
  "close_windows_peak",
  "run_purifier_continuous",
  "build_diy_filter_box",
  "move_exercise_best_window",
  "move_exercise_indoors",
  "swap_to_metro",
];

/** @type {{ lang: "en" | "hi", strings: Record<string, string>, selectedLocation: any, lastPlan: any }} */
const state = {
  lang: "en",
  strings: {},
  selectedLocation: null,
  lastPlan: null,
};

/** @param {string} id @returns {HTMLElement} */
function el(id) {
  const node = document.getElementById(id);
  if (!node) {
    throw new Error(`Missing DOM element: ${id}`);
  }
  return node;
}

/** @param {string} key @param {Record<string, string | number>=} vars @returns {string} */
function t(key, vars = {}) {
  let msg = state.strings[key] || key;
  for (const [k, v] of Object.entries(vars)) {
    msg = msg.replace(`{${k}}`, String(v));
  }
  return msg;
}

/** @param {string} msg */
function announce(msg) {
  el("status-live").textContent = msg;
}

/** @param {string} msg */
function showError(msg) {
  el("error-text").textContent = msg;
  el("error-banner").classList.remove("hidden");
}

function clearError() {
  el("error-banner").classList.add("hidden");
  el("error-text").textContent = "";
}

/** @param {"en" | "hi"} lang */
async function loadTranslations(lang) {
  const res = await fetch(`/static/i18n/${lang}.json`);
  if (!res.ok) {
    throw new Error("Could not load language strings");
  }
  state.strings = await res.json();
  state.lang = lang;
  document.documentElement.lang = lang;
  if (state.strings.page_title) {
    document.title = state.strings.page_title;
  }
  el("lang-en-btn").setAttribute("aria-pressed", String(lang === "en"));
  el("lang-hi-btn").setAttribute("aria-pressed", String(lang === "hi"));
  applyStaticLabels();
}

function applyStaticLabels() {
  const map = {
    "skip-link": "skip_to_main", "brand-name": "app_name", "change-location-btn": "change_location",
    "onboarding-intro": "onboarding_intro", "legend-location": "location_legend", "label-city": "city_label",
    "search-btn": "search_button", "pick-place-prompt": "pick_place_prompt", "legend-household": "household_legend",
    "label-child-u5": "child_under_5", "label-child-5-17": "child_5_17", "label-adult": "adults",
    "label-elder": "elders_65_plus", "label-asthma": "asthma_or_lung", "label-heart": "heart_condition",
    "label-pregnancy": "pregnancy", "legend-home": "home_legend", "label-ventilation": "ventilation_label",
    "label-cooling": "cooling_label", "label-purifier": "purifier_label", "label-purifier-hours": "purifier_hours",
    "label-cooking": "cooking_label", "label-indoor-smoke": "indoor_smoke", "legend-mobility": "mobility_legend",
    "label-commute-mode": "commute_mode_label", "label-commute-minutes": "commute_minutes_label", "label-exercise": "exercise_label",
    "label-exercise-minutes": "exercise_minutes_label", "label-exercise-time": "exercise_time_label", "label-mask": "mask_label",
    "get-plan-btn": "submit_plan", "loading-text": "loading_readings", "ribbon-heading": "ribbon_heading",
    "ribbon-table-caption": "ribbon_table_caption", "th-hour": "table_col_hour", "th-category": "table_col_category",
    "th-pm25": "table_col_pm25", "th-aqi": "table_col_aqi", "th-window": "table_col_window",
    "actions-heading": "actions_heading", "whatif-heading": "whatif_heading", "whatif-clear-btn": "whatif_clear",
    "whatif-retry-btn": "whatif_retry", "community-heading": "community_heading", "community-copy-btn": "copy_message",
    "health-heading": "health_heading",
    "grap-heading": "grap_heading",
    "print-btn": "print_plan",
    "forget-btn": "forget_details",
    "footer-data-label": "footer_data",
    "method-toggle-btn": "footer_method",
    "privacy-toggle-btn": "footer_privacy",
    "footer-ai-note": "footer_ai_note",
    "method-box": "method_details",
    "privacy-box": "privacy_details",
  };
  for (const [domId, key] of Object.entries(map)) {
    const node = document.getElementById(domId);
    if (node) {
      node.textContent = t(key);
    }
  }
  const cityInput = /** @type {HTMLInputElement} */ (el("city-input"));
  cityInput.placeholder = t("city_placeholder");

  for (const [sel, opts] of Object.entries({
    ventilation: { open: "ventilation_open", closed: "ventilation_closed" },
    cooling: { none: "cooling_none", fan: "cooling_fan", ac: "cooling_ac" },
    purifier: { none: "purifier_none", hepa: "purifier_hepa", diy_box: "purifier_diy_box" },
    "cooking-fuel": { lpg: "cooking_lpg", induction: "cooking_induction", biomass: "cooking_biomass" },
    "commute-mode": { walk_cycle: "mode_walk_cycle", two_wheeler: "mode_two_wheeler", car: "mode_car", bus: "mode_bus", metro: "mode_metro", work_from_home: "mode_work_from_home" },
    "exercise-intensity": { none: "exercise_none", walk: "exercise_walk", run_or_sport: "exercise_run_or_sport" },
    "exercise-time": { early_morning: "time_early_morning", morning: "time_morning", afternoon: "time_afternoon", evening: "time_evening" },
    "mask-type": { none: "mask_none", cloth: "mask_cloth", n95: "mask_n95" },
  })) {
    applySelectLabels(sel, /** @type {Record<string, string>} */ (opts));
  }

  const tableExpanded = el("toggle-table-btn").getAttribute("aria-expanded") === "true";
  el("toggle-table-btn").textContent = tableExpanded ? t("view_as_ribbon") : t("view_as_table");
  if (!state.lastPlan || el("plan-section").classList.contains("hidden")) {
    el("page-heading").textContent = t("onboarding_heading");
  }
}

/** @param {string} selectId @param {Record<string, string>} optMap */
function applySelectLabels(selectId, optMap) {
  const select = /** @type {HTMLSelectElement} */ (el(selectId));
  for (const opt of select.options) {
    if (optMap[opt.value]) {
      opt.textContent = t(optMap[opt.value]);
    }
  }
}

/** @param {string} id @returns {HTMLInputElement} */
const inp = (id) => /** @type {any} */ (el(id));

function readProfileFromForm() {
  /** @param {string} id */
  const intVal = (id) => Math.max(0, Number.parseInt(inp(id).value, 10) || 0);
  /** @param {string} id */
  const strVal = (id) => inp(id).value;
  /** @param {string} id */
  const boolVal = (id) => inp(id).checked;

  return {
    household: {
      child_under_5: intVal("child-under-5"),
      child_5_17: intVal("child-5-17"),
      adult: intVal("adult-count"),
      elder_65_plus: intVal("elder-count"),
    },
    conditions: {
      asthma_or_lung: boolVal("cond-asthma"),
      heart: boolVal("cond-heart"),
      pregnancy: boolVal("cond-pregnancy"),
    },
    home: {
      ventilation: strVal("ventilation"),
      cooling: strVal("cooling"),
      purifier: strVal("purifier"),
      purifier_hours: Math.min(24, intVal("purifier-hours")),
      cooking_fuel: strVal("cooking-fuel"),
      indoor_smoke: boolVal("indoor-smoke"),
    },
    mobility: {
      commute_mode: strVal("commute-mode"),
      commute_minutes: Math.min(240, intVal("commute-minutes")),
      exercise: strVal("exercise-intensity"),
      exercise_minutes: Math.min(180, intVal("exercise-minutes")),
      exercise_time: strVal("exercise-time"),
    },
    mask: strVal("mask-type"),
  };
}

/** @param {Record<string, any>} profile */
function writeProfileToForm(profile) {
  /** @param {string} id @param {unknown} val */
  const setVal = (id, val) => {
    inp(id).value = String(val);
  };
  /** @param {string} id @param {unknown} val */
  const setCheck = (id, val) => {
    inp(id).checked = Boolean(val);
  };
  if (profile.household) {
    setVal("child-under-5", profile.household.child_under_5 ?? 0);
    setVal("child-5-17", profile.household.child_5_17 ?? 0);
    setVal("adult-count", profile.household.adult ?? 2);
    setVal("elder-count", profile.household.elder_65_plus ?? 0);
  }
  if (profile.conditions) {
    setCheck("cond-asthma", profile.conditions.asthma_or_lung);
    setCheck("cond-heart", profile.conditions.heart);
    setCheck("cond-pregnancy", profile.conditions.pregnancy);
  }
  if (profile.home) {
    setVal("ventilation", profile.home.ventilation ?? "open");
    setVal("cooling", profile.home.cooling ?? "fan");
    setVal("purifier", profile.home.purifier ?? "none");
    setVal("purifier-hours", profile.home.purifier_hours ?? 0);
    setVal("cooking-fuel", profile.home.cooking_fuel ?? "lpg");
    setCheck("indoor-smoke", profile.home.indoor_smoke);
  }
  if (profile.mobility) {
    setVal("commute-mode", profile.mobility.commute_mode ?? "two_wheeler");
    setVal("commute-minutes", profile.mobility.commute_minutes ?? 45);
    setVal("exercise-intensity", profile.mobility.exercise ?? "walk");
    setVal("exercise-minutes", profile.mobility.exercise_minutes ?? 30);
    setVal("exercise-time", profile.mobility.exercise_time ?? "morning");
  }
  if (profile.mask) {
    setVal("mask-type", profile.mask);
  }
}

function saveLocalState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ lang: state.lang, location: state.selectedLocation, profile: readProfileFromForm() }));
}

function restoreLocalState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

/** @param {number} hour @returns {string} */
function formatHour12(hour) {
  const mod = hour % 24;
  return `${mod % 12 === 0 ? 12 : mod % 12} ${mod < 12 ? "am" : "pm"}`;
}

/** @param {number} startHour @param {number} endHour @returns {string} */
function formatHourRange12(startHour, endHour) {
  return `${formatHour12(startHour)} to ${formatHour12(endHour)}`;
}

/** @param {number} hour @returns {string} */
const formatHourRange = (hour) => formatHourRange12(hour, hour + 1);

function renderLoadingSkeleton() {
  const strip = el("loading-ribbon");
  strip.textContent = "";
  for (let i = 0; i < 24; i += 1) {
    const cell = document.createElement("div");
    cell.className = "ribbon-cell is-loading";
    cell.textContent = String(i).padStart(2, "0");
    strip.appendChild(cell);
  }
}

/** @param {any} loc */
function selectLocation(loc) {
  state.selectedLocation = loc;
  const label = [loc.name, loc.admin1, loc.country].filter(Boolean).join(", ");
  const placeLabel = el("selected-place-label");
  placeLabel.textContent = label;
  placeLabel.setAttribute("aria-label", label);
  placeLabel.title = label;
  el("location-bar").classList.remove("hidden");
  for (const btn of el("candidate-list").querySelectorAll("button")) {
    btn.setAttribute("aria-pressed", String(btn.dataset.locId === String(loc.id)));
  }
}

/** @param {string} query */
async function handleGeocodeSearch(query) {
  clearError();
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    showError(t("error_search_short"));
    return;
  }
  const list = el("candidate-list");
  list.textContent = "";
  el("pick-place-prompt").classList.add("hidden");

  try {
    const res = await fetch(`/api/v1/geocode?q=${encodeURIComponent(trimmed)}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showError(`${t("error_prefix")} ${err.detail || t("error_retry")}`);
      return;
    }
    const data = await res.json();
    const candidates = data.candidates || [];
    if (candidates.length === 0) {
      showError(t("no_places_found"));
      return;
    }
    el("pick-place-prompt").classList.remove("hidden");
    candidates.forEach((/** @type {any} */ cand, /** @type {number} */ idx) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn candidate-btn";
      btn.dataset.locId = String(cand.id);
      btn.textContent = [cand.name, cand.admin1, cand.country].filter(Boolean).join(", ");
      btn.setAttribute("aria-pressed", idx === 0 ? "true" : "false");
      btn.addEventListener("click", () => selectLocation(cand));
      li.appendChild(btn);
      list.appendChild(li);
    });
    selectLocation(candidates[0]);
  } catch {
    showError(`${t("error_prefix")} ${t("error_retry")}`);
  }
}

/** @type {number | null} */
let statusTimerId = null;

/** @param {any} plan */
function updateStatusLine(plan) {
  const minsAgo = Math.max(0, Math.round((Date.now() - Date.parse(plan.updated_at)) / 60000));
  const updatedText =
    minsAgo <= 1 ? t("updated_just_now") : t("updated_mins_ago", { mins: minsAgo });
  const badge = el("aqi-badge");
  if (plan.aqi !== null && plan.category) {
    const catName = t(`cat_${plan.category}`);
    badge.textContent = `${catName} (${CAT_MARKERS[plan.category] || ""})`;
    badge.className = `cat-badge cat-${plan.category}`;
    el("aqi-status-text").textContent = t("aqi_status_line", {
      aqi: plan.aqi,
      category: catName,
      updated: updatedText,
    });
  } else {
    badge.className = "cat-badge hidden";
    el("aqi-status-text").textContent = `${t("aqi_unavailable")} ${updatedText}`;
  }
  if (plan.stale) {
    el("stale-banner").textContent = t("stale_notice", { mins: minsAgo || 30 });
    el("stale-banner").classList.remove("hidden");
  } else {
    el("stale-banner").classList.add("hidden");
  }
}

/** @param {any} plan */
function renderPlan(plan) {
  state.lastPlan = plan;
  el("page-heading").textContent = plan.headline;
  el("plan-summary").textContent = plan.summary;

  updateStatusLine(plan);
  if (statusTimerId !== null) {
    window.clearInterval(statusTimerId);
  }
  statusTimerId = window.setInterval(() => {
    if (state.lastPlan) {
      updateStatusLine(state.lastPlan);
    }
  }, 60000);

  if (plan.narration_mode === "basic") {
    el("basic-mode-note").textContent = t("basic_mode_notice");
    el("basic-mode-note").classList.remove("hidden");
  } else {
    el("basic-mode-note").classList.add("hidden");
  }

  renderRibbonAndTable(plan);
  renderActions(plan);
  renderGrapAndCommunity(plan);
  renderWhatIfPanel(plan);

  el("loading-section").classList.add("hidden");
  el("onboarding-section").classList.add("hidden");
  el("plan-section").classList.remove("hidden");
  announce(plan.headline);
}

/** @param {any} plan @returns {number | null} */
function getLocationNowHour(plan) {
  const firstTs = plan.hourly_ribbon?.[0]?.timestamp;
  const updatedMs = Date.parse(plan.updated_at);
  if (!firstTs || Number.isNaN(updatedMs)) {
    return null;
  }
  const match = String(firstTs).match(/([+-])(\d{2}):(\d{2})$/);
  if (!match) {
    return new Date(updatedMs).getUTCHours();
  }
  const sign = match[1] === "-" ? -1 : 1;
  const offsetMins = sign * (Number(match[2]) * 60 + Number(match[3]));
  return new Date(updatedMs + offsetMins * 60000).getUTCHours();
}

/** @param {any} plan */
function renderRibbonAndTable(plan) {
  const strip = el("day-ribbon");
  const axis = el("ribbon-axis");
  const tbody = el("ribbon-table-body");
  strip.textContent = "";
  axis.textContent = "";
  tbody.textContent = "";

  const nowHour = getLocationNowHour(plan);
  /** @type {Record<number, string>} */
  const periodKeys = { 0: "period_night", 6: "period_morning", 12: "period_afternoon", 18: "period_evening" };
  /** @type {HTMLButtonElement[]} */
  const cells = [];
  (plan.hourly_ribbon || []).forEach((/** @type {any} */ item, /** @type {number} */ idx) => {
    if (periodKeys[item.hour_local]) {
      const pLabel = document.createElement("div");
      pLabel.className = "ribbon-period-label";
      pLabel.setAttribute("aria-hidden", "true");
      pLabel.textContent = t(periodKeys[item.hour_local]);
      strip.appendChild(pLabel);
    }

    const catKey = item.category || "unknown";
    const catText = t(`cat_${catKey}`);
    const marker = CAT_MARKERS[catKey] || "-";
    const pmRounded = item.pm2_5_ugm3 !== null ? String(Math.round(item.pm2_5_ugm3)) : "-";
    const rangeLabel = formatHourRange(item.hour_local);
    const timeState =
      nowHour === null
        ? "hour_upcoming"
        : item.hour_local === nowHour
          ? "hour_now"
          : item.hour_local < nowHour
            ? "hour_past"
            : "hour_upcoming";
    const fullAria = `${rangeLabel}, ${catText}, PM2.5 ${pmRounded} ${t("micrograms_full")}, ${t(timeState)}${
      item.is_best_window ? `, ${t("best_window_badge")}` : ""
    }`;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `ribbon-cell ${item.category ? `cat-${item.category}` : ""}${
      item.is_best_window ? " is-best" : ""
    }${timeState === "hour_now" ? " is-now" : ""}${timeState === "hour_past" ? " is-past" : ""}`;
    btn.setAttribute("aria-label", fullAria);
    btn.tabIndex = idx === 0 ? 0 : -1;

    const mkSpan = document.createElement("span");
    mkSpan.textContent = marker;
    btn.appendChild(mkSpan);
    if (timeState === "hour_now") {
      const nowSpan = document.createElement("span");
      nowSpan.className = "now-tag";
      nowSpan.textContent = t("now_badge");
      btn.appendChild(nowSpan);
    }

    btn.addEventListener("click", () => {
      el("ribbon-cell-detail").textContent = fullAria;
    });
    btn.addEventListener("focus", () => {
      el("ribbon-cell-detail").textContent = fullAria;
    });
    btn.addEventListener("keydown", (ev) => handleRibbonKey(ev, idx, cells));
    cells.push(btn);
    strip.appendChild(btn);

    const tr = document.createElement("tr");
    const cols = [
      rangeLabel,
      `${catText} (${marker})`,
      pmRounded,
      item.aqi !== null ? String(item.aqi) : "-",
      item.is_best_window ? t("best_window_badge") : "",
    ];
    for (const val of cols) {
      const td = document.createElement("td");
      td.textContent = val;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  });

  for (const tickKey of ["tick_12am", "tick_6am", "tick_12pm", "tick_6pm"]) {
    const tick = document.createElement("span");
    tick.className = "ribbon-axis-tick";
    tick.textContent = t(tickKey);
    axis.appendChild(tick);
  }

  const bestWin = plan.windows?.exercise?.[0] || plan.windows?.ventilate?.[0];
  const bestBar = el("best-window-bar");
  if (bestWin) {
    bestBar.textContent = `${t("best_bar_prefix")} ${formatHourRange12(bestWin.start_hour, bestWin.end_hour)}`;
    bestBar.classList.remove("hidden");
  } else {
    bestBar.classList.add("hidden");
  }

  if (plan.windows?.worst && !["good", "satisfactory"].includes(plan.windows.worst.category)) {
    const w = plan.windows.worst;
    el("worst-window-line").textContent = `${t("worst_window_prefix")} ${formatHourRange12(w.start_hour, w.end_hour)} (${t(`cat_${w.category}`)})`;
  } else {
    el("worst-window-line").textContent = "";
  }

  const legend = el("ribbon-legend");
  legend.textContent = "";
  for (const cat of ["good", "satisfactory", "moderate", "poor", "very_poor", "severe"]) {
    const span = document.createElement("span");
    span.className = `cat-badge cat-${cat}`;
    span.textContent = `${CAT_MARKERS[cat]}: ${t(`cat_${cat}`)}`;
    legend.appendChild(span);
  }
}

/** @param {KeyboardEvent} ev @param {number} idx @param {HTMLButtonElement[]} cells */
function handleRibbonKey(ev, idx, cells) {
  let nextIdx = idx;
  if (ev.key === "ArrowRight") {
    nextIdx = (idx + 1) % cells.length;
  } else if (ev.key === "ArrowLeft") {
    nextIdx = (idx - 1 + cells.length) % cells.length;
  } else if (ev.key === "Home") {
    nextIdx = 0;
  } else if (ev.key === "End") {
    nextIdx = cells.length - 1;
  } else {
    return;
  }
  ev.preventDefault();
  cells[idx].tabIndex = -1;
  cells[nextIdx].tabIndex = 0;
  cells[nextIdx].focus();
}

/** @param {any} impact @returns {string} */
function buildEffectText(impact) {
  if (!impact) {
    return "";
  }
  const est = impact.confidence === "low" ? ` (${t("estimate_label")})` : "";
  const co2 =
    impact.co2e_kg_per_day_delta > 0
      ? ` ${formatOneDecimalOrWhole(impact.co2e_kg_per_day_delta)}`
      : "";
  if (impact.delta_ugm3 > 0) {
    const main = t("effect_line", {
      delta: formatUgm3(impact.delta_ugm3, state.lang),
      share: formatShare(impact.delta_pct, state.lang),
      cig_before: formatCigs(impact.cigarette_equiv_before, state.lang),
      cig_after: formatCigs(impact.cigarette_equiv_after, state.lang),
    });
    const co2Part =
      impact.co2e_kg_per_day_delta > 0
        ? t("effect_co2_suffix", { co2: co2.trim() })
        : "";
    return `${main}${est}.${co2Part}`;
  }
  if (impact.co2e_kg_per_day_delta > 0) {
    return `${t("effect_co2_only", { co2: co2.trim() })}${est}`;
  }
  return "";
}

/** @param {any} plan */
function renderActions(plan) {
  const list = el("actions-list");
  list.textContent = "";
  for (const act of plan.actions || []) {
    const li = document.createElement("li");
    li.className = "action-item";
    const title = document.createElement("div");
    title.className = "action-title";
    title.textContent = act.title;
    const body = document.createElement("p");
    body.textContent = act.body;
    li.append(title, body);
    const effectText = buildEffectText(act.impact);
    if (effectText) {
      const effect = document.createElement("p");
      effect.className = "action-effect";
      effect.textContent = effectText;
      li.appendChild(effect);
    }
    list.appendChild(li);
  }
}

/** @param {any} plan */
function renderGrapAndCommunity(plan) {
  if (plan.grap) {
    el("grap-message").textContent = plan.grap.message;
    const link = /** @type {HTMLAnchorElement} */ (el("grap-link"));
    link.href = plan.grap.source_url;
    link.textContent = `CAQM (${plan.grap.version})`;
    el("grap-section").classList.remove("hidden");
  } else {
    el("grap-section").classList.add("hidden");
  }

  el("community-message-box").textContent = plan.community_message || "";
  el("copy-status").textContent = "";

  if (plan.health_note) {
    el("health-body").textContent = plan.health_note.evidence_note;
    el("health-section").classList.remove("hidden");
  } else {
    el("health-section").classList.add("hidden");
  }
}

/** @param {number} val @returns {string} */
function formatOneDecimalOrWhole(val) {
  const r = Math.round(val * 10) / 10;
  return Number.isInteger(r) ? String(r) : r.toFixed(1);
}

/** @type {number | null} */
let whatifDebounceId = null;
/** @type {AbortController | null} */
let whatifAbortCtrl = null;

/** @param {any} plan */
function renderWhatIfPanel(plan) {
  const box = el("whatif-options");
  box.textContent = "";
  for (const optId of WHATIF_OPTIONS) {
    const label = document.createElement("label");
    label.className = "check-row";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.value = optId;
    cb.addEventListener("change", () => scheduleWhatIf());
    const text = document.createElement("span");
    text.textContent = t(`whatif_opt_${optId}`);
    label.append(cb, text);
    box.appendChild(label);
  }
  el("whatif-clear-btn").classList.add("hidden");
  el("whatif-retry-btn").classList.add("hidden");
  el("whatif-breathe-text").textContent = t("whatif_none_selected");
  el("whatif-cig-text").textContent = "";
  el("whatif-co2-text").textContent = "";
}

function scheduleWhatIf() {
  if (whatifDebounceId !== null) {
    window.clearTimeout(whatifDebounceId);
  }
  const checkedCount = el("whatif-options").querySelectorAll("input:checked").length;
  el("whatif-clear-btn").classList.toggle("hidden", checkedCount === 0);
  if (checkedCount === 0) {
    if (whatifAbortCtrl) {
      whatifAbortCtrl.abort();
      whatifAbortCtrl = null;
    }
    el("whatif-retry-btn").classList.add("hidden");
    el("whatif-breathe-text").textContent = t("whatif_none_selected");
    el("whatif-cig-text").textContent = "";
    el("whatif-co2-text").textContent = "";
    return;
  }
  el("whatif-breathe-text").textContent = t("whatif_loading");
  whatifDebounceId = window.setTimeout(() => {
    void runWhatIf();
  }, 300);
}

async function runWhatIf() {
  if (!state.selectedLocation || !state.lastPlan) {
    return;
  }
  const checked = Array.from(el("whatif-options").querySelectorAll("input:checked")).map(
    (node) => /** @type {HTMLInputElement} */ (node).value,
  );
  if (checked.length === 0) {
    return;
  }
  if (whatifAbortCtrl) {
    whatifAbortCtrl.abort();
  }
  whatifAbortCtrl = new AbortController();
  el("whatif-retry-btn").classList.add("hidden");
  el("whatif-breathe-text").textContent = t("whatif_loading");
  try {
    const res = await fetch("/api/v1/whatif", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: whatifAbortCtrl.signal,
      body: JSON.stringify({
        lat: state.selectedLocation.lat,
        lon: state.selectedLocation.lon,
        profile: readProfileFromForm(),
        changes: checked,
      }),
    });
    if (!res.ok) {
      el("whatif-breathe-text").textContent = t("error_retry");
      el("whatif-retry-btn").classList.remove("hidden");
      return;
    }
    const { impact } = await res.json();
    const estSuffix = impact.confidence === "low" ? ` (${t("estimate_label")})` : "";
    el("whatif-breathe-text").textContent =
      t("whatif_breathe_line", {
        before: formatUgm3(impact.baseline_ugm3, state.lang),
        after: formatUgm3(impact.after_ugm3, state.lang),
      }) + estSuffix;
    el("whatif-cig-text").textContent = t("whatif_cig_line", {
      before: formatCigs(impact.cigarette_equiv_before, state.lang),
      after: formatCigs(impact.cigarette_equiv_after, state.lang),
    });
    el("whatif-co2-text").textContent =
      impact.co2e_kg_per_day_delta > 0
        ? t("whatif_co2_line", { co2: formatOneDecimalOrWhole(impact.co2e_kg_per_day_delta) })
        : "";
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      return;
    }
    el("whatif-breathe-text").textContent = t("error_retry");
    el("whatif-retry-btn").classList.remove("hidden");
  }
}

async function fetchPlan() {
  clearError();
  if (!state.selectedLocation) {
    showError(t("error_no_location"));
    el("city-input").focus();
    return;
  }
  saveLocalState();
  renderLoadingSkeleton();
  el("loading-section").classList.remove("hidden");
  el("plan-section").classList.add("hidden");

  try {
    const res = await fetch("/api/v1/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        lat: state.selectedLocation.lat,
        lon: state.selectedLocation.lon,
        place_name: state.selectedLocation.name,
        lang: state.lang,
        profile: readProfileFromForm(),
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      el("loading-section").classList.add("hidden");
      showError(`${t("error_prefix")} ${err.detail || t("error_retry")}`);
      return;
    }
    const plan = await res.json();
    renderPlan(plan);
  } catch {
    el("loading-section").classList.add("hidden");
    showError(`${t("error_prefix")} ${t("error_retry")}`);
  }
}

/** @param {string} btnId @param {string} boxId */
function wireDisclosure(btnId, boxId) {
  el(btnId).addEventListener("click", () => {
    const btn = el(btnId);
    const box = el(boxId);
    const expanded = btn.getAttribute("aria-expanded") === "true";
    btn.setAttribute("aria-expanded", String(!expanded));
    box.classList.toggle("hidden", expanded);
  });
}

async function init() {
  const saved = restoreLocalState();
  const initialLang = saved?.lang === "hi" ? "hi" : "en";
  await loadTranslations(initialLang);

  if (saved?.profile) {
    writeProfileToForm(saved.profile);
  }
  if (saved?.location) {
    selectLocation(saved.location);
    await fetchPlan();
  }

  el("location-search-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const q = /** @type {HTMLInputElement} */ (el("city-input")).value;
    handleGeocodeSearch(q);
  });

  el("profile-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    fetchPlan();
  });

  el("change-location-btn").addEventListener("click", () => {
    el("plan-section").classList.add("hidden");
    el("onboarding-section").classList.remove("hidden");
    el("page-heading").textContent = t("onboarding_heading");
    el("city-input").focus();
  });

  el("toggle-table-btn").addEventListener("click", () => {
    const btn = el("toggle-table-btn");
    const expanded = btn.getAttribute("aria-expanded") === "true";
    btn.setAttribute("aria-expanded", String(!expanded));
    btn.textContent = expanded ? t("view_as_table") : t("view_as_ribbon");
    el("ribbon-table-wrap").classList.toggle("hidden", expanded);
  });

  el("community-copy-btn").addEventListener("click", async () => {
    const text = el("community-message-box").textContent || "";
    if (navigator.clipboard && text) {
      await navigator.clipboard.writeText(text);
      el("copy-status").textContent = t("copied_status");
    }
  });

  el("whatif-clear-btn").addEventListener("click", () => {
    for (const node of el("whatif-options").querySelectorAll("input:checked")) {
      /** @type {HTMLInputElement} */ (node).checked = false;
    }
    scheduleWhatIf();
  });

  el("whatif-retry-btn").addEventListener("click", () => {
    void runWhatIf();
  });

  el("print-btn").addEventListener("click", () => window.print());

  el("forget-btn").addEventListener("click", () => {
    localStorage.removeItem(STORAGE_KEY);
    state.selectedLocation = null;
    state.lastPlan = null;
    el("location-bar").classList.add("hidden");
    el("plan-section").classList.add("hidden");
    el("onboarding-section").classList.remove("hidden");
    el("page-heading").textContent = t("onboarding_heading");
    el("candidate-list").textContent = "";
    el("pick-place-prompt").classList.add("hidden");
    announce(t("details_forgotten"));
    el("city-input").focus();
  });

  const switchLang = async (/** @type {"en" | "hi"} */ nextLang) => {
    if (state.lang === nextLang) {
      return;
    }
    await loadTranslations(nextLang);
    saveLocalState();
    if (state.selectedLocation && !el("plan-section").classList.contains("hidden")) {
      await fetchPlan();
    }
  };
  el("lang-en-btn").addEventListener("click", () => switchLang("en"));
  el("lang-hi-btn").addEventListener("click", () => switchLang("hi"));

  wireDisclosure("method-toggle-btn", "method-box");
  wireDisclosure("privacy-toggle-btn", "privacy-box");
}

init();
