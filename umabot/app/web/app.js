/* Umabot app front end, in the style of the owner's reference app "Real" (docs/research/real-app-style.md).
   Talks to Python only through window.pywebview.api (AppApi / DesktopApi). Sends no input to the game. */
"use strict";
window.__errs = [];
window.addEventListener("error", (e) => window.__errs.push(String(e.message)));
window.addEventListener("unhandledrejection", (e) => window.__errs.push("promise: " + String(e.reason && (e.reason.message || e.reason))));

const $ = (sel) => document.querySelector(sel);
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = String(text);
  return e;
}
function clear(node) { node.textContent = ""; return node; }

/* ---------- design tokens ---------- */
// one palette per line: bg, surface, surface2, border, text, muted, accent, glow, danger, warning, success
const PALETTES = {
  Midnight: { bg: "#0b0b0c", surface: "#141416", surface2: "#1b1b1e", border: "#26262a", text: "#f2f2f3", muted: "#8b8b92", accent: "#4ade80", glow: "rgba(74,222,128,0.35)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  Graphite: { bg: "#18181b", surface: "#202024", surface2: "#28282d", border: "#34343a", text: "#f4f4f5", muted: "#a1a1aa", accent: "#e4e4e7", glow: "rgba(228,228,231,0.25)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  Navy: { bg: "#0e1428", surface: "#141c36", surface2: "#1b2544", border: "#28345a", text: "#eef2ff", muted: "#94a3b8", accent: "#60a5fa", glow: "rgba(96,165,250,0.35)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  Forest: { bg: "#0c1a14", surface: "#12241c", surface2: "#183026", border: "#22402f", text: "#ecfdf5", muted: "#86a397", accent: "#4ade80", glow: "rgba(74,222,128,0.35)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  Turf: { bg: "#06210f", surface: "#0b2b16", surface2: "#0f3d1e", border: "#185228", text: "#dcfce7", muted: "#86b597", accent: "#22c55e", glow: "rgba(34,197,94,0.4)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  Dirt: { bg: "#1c1206", surface: "#261a0b", surface2: "#3d2a12", border: "#4d3718", text: "#fdf2e3", muted: "#b39a7c", accent: "#d6a35c", glow: "rgba(214,163,92,0.35)", danger: "#f87171", warning: "#facc15", success: "#86efac" },
  Sakura: { bg: "#1f0a14", surface: "#2b0f1c", surface2: "#4a1530", border: "#5c1d3d", text: "#fde7f3", muted: "#c08aa5", accent: "#f472b6", glow: "rgba(244,114,182,0.35)", danger: "#fb7185", warning: "#facc15", success: "#4ade80" },
  "Trophy Blue": { bg: "#0b1530", surface: "#111e40", surface2: "#1d3366", border: "#284178", text: "#dbeafe", muted: "#8ea6cf", accent: "#60a5fa", glow: "rgba(96,165,250,0.4)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  "Gold Ship": { bg: "#1f1806", surface: "#2a210a", surface2: "#4a3a0e", border: "#5a4813", text: "#fef9c3", muted: "#bfae7a", accent: "#facc15", glow: "rgba(250,204,21,0.35)", danger: "#f87171", warning: "#fb923c", success: "#4ade80" },
  "Grand Live": { bg: "#170b26", surface: "#211035", surface2: "#33195a", border: "#40206e", text: "#ede9fe", muted: "#a596c4", accent: "#a78bfa", glow: "rgba(167,139,250,0.4)", danger: "#f87171", warning: "#facc15", success: "#4ade80" },
  Light: { bg: "#f4f4f5", surface: "#ffffff", surface2: "#e4e4e7", border: "#d4d4d8", text: "#09090b", muted: "#71717a", accent: "#16a34a", glow: "rgba(22,163,74,0.25)", danger: "#dc2626", warning: "#ca8a04", success: "#16a34a" },
};
const TOKENS = ["bg", "surface", "surface2", "border", "text", "muted", "accent", "glow", "danger", "warning", "success"];
const THEME_ORDER = ["Midnight", "Turf", "Dirt", "Sakura", "Trophy Blue", "Gold Ship", "Grand Live", "Light", "Graphite", "Navy", "Forest"];
const ACCENTS = [["Mint", "#4ade80"], ["Sky", "#60a5fa"], ["Pink", "#f472b6"], ["Gold", "#facc15"], ["Violet", "#a78bfa"], ["Coral", "#f87171"]];
const FONTS = ["Segoe UI", "Bahnschrift", "Georgia", "Consolas", "Trebuchet MS", "Verdana"];
const STAT_COLORS = { speed: "#60a5fa", stamina: "#f472b6", power: "#fb923c", guts: "#f87171", wit: "#4ade80" };
const STAT_NAMES = { speed: "Speed", stamina: "Stamina", power: "Power", guts: "Guts", wit: "Wit" };
const MOODS = { 1: ["Awful", "danger"], 2: ["Bad", "warning"], 3: ["Normal", "muted"], 4: ["Good", "success"], 5: ["Great", "success"] };
const TURNS = 78;

/* ---------- icons (outline shapes after Lucide, ISC licence) ---------- */
const ICONS = {
  home: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  play: "M7 4l13 8-13 8z",
  trophy: "M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M16 3.5a4 4 0 0 1 0 7.5M22 21c0-3-2-5-4.5-5.7",
  gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
  palette: "M12 22a10 10 0 1 1 10-10c0 2.8-2.2 4-4 4h-2a2 2 0 0 0-1.5 3.3A1.6 1.6 0 0 1 12 22zM7.5 10.5h.01M10.5 7h.01M15 7.5h.01M17 11h.01",
  monitor: "M3 4h18v12H3zM8 20h8M12 16v4",
  bot: "M12 8V4M9 4h6M5 8h14v11H5zM9 13h.01M15 13h.01M2 13h3M19 13h3",
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z",
  keyboard: "M2 6h20v12H2zM6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10",
  bell: "M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.9 1.9 0 0 0 3.4 0",
  database: "M12 8c4.4 0 8-1.3 8-3s-3.6-3-8-3-8 1.3-8 3 3.6 3 8 3zM4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  train: "M6 7v10M18 7v10M3 10v4M21 10v4M6 12h12",
  race: "M4 22V4M4 4h13l-2 4 2 4H4",
  rest: "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z",
  lesson: "M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z",
  skill: "M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z",
  event: "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z",
  concert: "M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM19 10v2a7 7 0 0 1-14 0v-2M12 19v3",
  pause: "M8 5v14M16 5v14",
  image: "M3 3h18v18H3zM8.5 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM21 15l-5-5L5 21",
  lock: "M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4",
  refresh: "M3 12a9 9 0 0 1 15-6.7L21 8M21 3v5h-5M21 12a9 9 0 0 1-15 6.7L3 16M3 21v-5h5",
  folder: "M3 6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
  sparkle: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 6v6l4 2",
  wave: "M2 12c2-4 4-4 6 0s4 4 6 0 4-4 6 0",
  volume: "M11 5L6 9H2v6h4l5 4zM15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14",
  hash: "M4 9h16M4 15h16M10 3L8 21M16 3l-2 18",
  arrows: "M9 18l-6-6 6-6M15 6l6 6-6 6",
  contrast: "M12 22a10 10 0 1 0 0-20zM12 2a10 10 0 0 1 0 20",
  radius: "M8 4h8a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4z",
  minus: "M5 12h14",
  circle: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z",
  eyeoff: "M3 3l18 18M10.6 10.6a3 3 0 0 0 4.2 4.2M9.9 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3 3.7M6.6 6.6A17 17 0 0 0 2 12s3.5 7 10 7a9.7 9.7 0 0 0 5.4-1.6",
  layers: "M12 2l10 5-10 5L2 7zM2 17l10 5 10-5M2 12l10 5 10-5",
  plus: "M12 5v14M5 12h14",
  window: "M3 4h18v16H3zM3 9h18",
  pin: "M12 17v5M9 3h6l-1 7 4 3H6l4-3z",
  power: "M12 2v10M18.4 6.6a9 9 0 1 1-12.8 0",
  link: "M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7",
  chev: "M9 18l6-6-6-6",
  alert: "M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  trash: "M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14",
  grid2: "M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18",
  type: "M4 7V4h16v3M9 20h6M12 4v16",
  bolt: "M13 2L3 14h9l-1 8 10-12h-9z",
  coins: "M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  flag: "M4 22V4M4 4h13l-2 4 2 4H4",
};
function icon(name, cls) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("fill", "none");
  s.setAttribute("stroke", "currentColor");
  s.setAttribute("stroke-width", "1.8");
  s.setAttribute("stroke-linecap", "round");
  s.setAttribute("stroke-linejoin", "round");
  s.setAttribute("aria-hidden", "true");
  s.setAttribute("class", cls || "ico");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", ICONS[name] || ICONS.circle);
  s.appendChild(p);
  return s;
}

/* ---------- sections and navigation ---------- */
const SECTIONS = [
  { id: "home", icon: "home", title: "Home", subtitle: "The live career and what's new",
    items: [["overview", "grid", "Overview", "#4ade80"], ["updates", "list", "Update log", "#60a5fa"]] },
  { id: "run", icon: "play", title: "Run", subtitle: "Start, stop and the bot's output",
    items: [["live", "play", "Live run", "#4ade80"]] },
  { id: "careers", icon: "trophy", title: "Careers", subtitle: "Every finished career and the rating trend",
    items: [["all", "trophy", "All careers", "#facc15"]] },
  { id: "roster", icon: "users", title: "Roster", subtitle: "Your trainees and how they did",
    items: [["all", "users", "Trainees", "#f472b6"], ["builds", "layers", "Set up build", "#4ade80"]] },
  { id: "settings", icon: "gear", title: "Settings", subtitle: "Customise Umabot",
    items: [["appearance", "palette", "Appearance", "#f472b6"], ["window", "monitor", "Window", "#60a5fa"], ["bot", "bot", "Bot", "#4ade80"],
      ["safety", "shield", "Safety", "#facc15"], ["hotkeys", "keyboard", "Hotkeys", "#a78bfa"], ["notifications", "bell", "Notifications", "#fb923c"],
      ["data", "database", "Data", "#94a3b8"]] },
];
const STATUS = {
  playing: { tone: "playing", label: "Playing" },
  watching: { tone: "watching", label: "Watching" },
  paused: { tone: "paused", label: "Paused" },
  idle: { tone: "idle", label: "Idle" },
  stopped: { tone: "stopped", label: "Stopped" },
};

let api = null;
let state = null;
let live = null;
let nav = { screen: "home", page: "overview" };
const navHist = [];
let histPos = -1;
let pending = null;
let panelTab = "activity";
let search = "";
let rosterRows = [];
const rosterByCard = {};
let histRows = [];
let botCache = null;
let botPaused = false;
let stoppedAt = 0;
let stoppedBad = false;
let lastCareerEnded = undefined;
let liveKey = "";
let expanded = { colors: false, layout: false };
const logLines = [];

function go(screen, page, push = true) {
  const sec = SECTIONS.find((s) => s.id === screen) || SECTIONS[0];
  nav = { screen: sec.id, page: page || sec.items[0][0] };
  if (push) {
    navHist.splice(histPos + 1);
    const last = navHist[navHist.length - 1];
    if (!last || last.screen !== nav.screen || last.page !== nav.page) navHist.push({ ...nav });
    histPos = navHist.length - 1;
  }
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("on", s.id === `screen-${nav.screen}`));
  closeSwitcher();
  renderSide();
  renderPage();
  renderNavArrows();
}
function renderNavArrows() {
  $("#navBack").disabled = histPos <= 0;
  $("#navFwd").disabled = histPos >= navHist.length - 1;
}
function back() { if (histPos > 0) { histPos--; const h = navHist[histPos]; go(h.screen, h.page, false); } }
function fwd() { if (histPos < navHist.length - 1) { histPos++; const h = navHist[histPos]; go(h.screen, h.page, false); } }

function renderSwitcher() {
  const m = clear($("#switcherMenu"));
  for (const s of SECTIONS) {
    const b = el("button");
    b.setAttribute("role", "menuitem");
    const ic = el("span", "mi"); ic.appendChild(icon(s.icon));
    const t = el("span"); t.append(el("b", "", s.title), el("small", "", s.subtitle));
    const tick = el("span", "tick", s.id === nav.screen ? "✓" : "");
    b.append(ic, t, tick);
    b.addEventListener("click", () => go(s.id));
    m.appendChild(b);
  }
}
function openSwitcher() { renderSwitcher(); $("#switcherMenu").hidden = false; $("#switcher").setAttribute("aria-expanded", "true"); }
function closeSwitcher() { $("#switcherMenu").hidden = true; $("#switcher").setAttribute("aria-expanded", "false"); }

function renderSide() {
  const sec = SECTIONS.find((s) => s.id === nav.screen);
  $("#sideTitle").textContent = sec.title;
  $("#sideSearchWrap").hidden = nav.screen !== "settings";
  const n = clear($("#sideNav"));
  for (const [id, ic, label, color] of sec.items) {
    const b = el("button");
    b.style.setProperty("--ic", color);
    b.setAttribute("aria-current", String(id === nav.page && !(nav.screen === "settings" && search)));
    b.title = label;
    b.append(icon(ic), el("span", "label", label));
    b.addEventListener("click", () => { if (nav.screen === "settings") { search = ""; $("#sideSearch").value = ""; } go(nav.screen, id); });
    n.appendChild(b);
  }
  const k = keys();
  $("#sideFooter").textContent = nav.screen === "run" ? `${k.pause} pause · ${k.stop} stop · mouse to a screen corner = emergency stop` : `Umabot ${state ? state.version : ""}`;
}

function renderPage() {
  if (!state) return;
  const p = nav.page;
  if (nav.screen === "home") {
    $("#dash").hidden = p !== "overview";
    $("#updates").hidden = p !== "updates";
    if (p === "overview") renderOverview(); else renderUpdates();
  } else if (nav.screen === "run") renderRun();
  else if (nav.screen === "careers") loadHistory();
  else if (nav.screen === "roster") {
    $("#rosterAll").hidden = p === "builds";
    $("#buildsPage").hidden = p !== "builds";
    if (p === "builds") renderBuilds(); else loadRoster();
  }
  else if (nav.screen === "settings") renderSettings(p);
}

/* ---------- components ---------- */
function card(cls) { return el("div", "card" + (cls ? " " + cls : "")); }
function chip(text, tone) { const c = el("span", "chip", text); if (tone) c.dataset.tone = tone; return c; }
function toggle(value, onChange, disabled) {
  const b = el("button", "toggle");
  b.setAttribute("role", "switch");
  b.setAttribute("aria-checked", String(!!value));
  b.disabled = !!disabled;
  b.addEventListener("click", () => { const v = b.getAttribute("aria-checked") !== "true"; b.setAttribute("aria-checked", String(v)); onChange(v); });
  return b;
}
function slider(min, max, step, value, fmt, onChange, onInput) {
  const w = el("label", "slider");
  const i = el("input");
  i.type = "range"; i.min = min; i.max = max; i.step = step; i.value = value;
  const o = el("output", "", fmt(value));
  const fill = () => i.style.setProperty("--fill", `${((i.value - min) / (max - min)) * 100}%`);
  fill();
  i.addEventListener("input", () => { o.textContent = fmt(Number(i.value)); fill(); onInput && onInput(Number(i.value)); });
  i.addEventListener("change", () => onChange(Number(i.value)));
  w.append(i, o);
  return w;
}
function segmented(options, value, onChange) {
  const box = el("div", "segmented");
  for (const [v, label] of options) {
    const b = el("button", "", label);
    b.setAttribute("aria-pressed", String(v === value));
    b.addEventListener("click", () => onChange(v));
    box.appendChild(b);
  }
  return box;
}
function dropdown(options, value, onChange) {
  const s = el("select", "dropdown");
  for (const [v, label] of options) { const o = el("option", "", label); o.value = v; s.appendChild(o); }
  s.value = value;
  s.addEventListener("change", () => onChange(s.value));
  return s;
}
function keyChip(text) { return el("span", "keychip" + (text ? "" : " unset"), text || "Not set"); }
function button(text, onClick, cls) { const b = el("button", "btn small" + (cls ? " " + cls : ""), text); b.addEventListener("click", onClick); return b; }
function settingsRow({ icon: ic, title, sub, control, help }) {
  const r = el("div", "srow");
  r.appendChild(icon(ic || "circle", "sicon"));
  const t = el("div", "stext");
  t.append(el("div", "stitle", title));
  if (sub) t.append(el("div", "ssub", sub));
  if (help) t.append(el("div", "shelp", help));
  r.appendChild(t);
  if (control) { const c = el("div", "sctl"); for (const x of [].concat(control)) c.appendChild(x); r.appendChild(c); }
  return r;
}
function group(rows) { const g = el("div", "group"); for (const r of rows) g.appendChild(r); return g; }
function sectionHeader(text) { return el("div", "section-header", text); }
function emptyState(ic, text) { const e = el("div", "empty"); e.append(icon(ic, "big-ic"), el("div", "", text)); return e; }
function modal({ icon: ic, title, sub, body }) {
  const d = el("dialog", "modal");
  const head = el("div", "modal-head");
  const i = el("span", "modal-ic"); i.appendChild(icon(ic || "alert"));
  const t = el("div"); t.append(el("div", "modal-title", title), el("div", "muted", sub || ""));
  head.append(i, t);
  d.appendChild(head);
  if (body) { const b = el("div", "modal-body"); b.appendChild(body); d.appendChild(b); }
  const close = button("Close", () => { d.close(); d.remove(); });
  const row = el("div", "row end gap"); row.appendChild(close); d.appendChild(row);
  document.body.appendChild(d);
  d.showModal();
  return d;
}
function initials(name) {
  const clean = String(name || "?").replace(/^\[.*?\]\s*/, "");
  return clean.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";
}
function hue(name) { let h = 0; for (const c of String(name || "")) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
function initialsTile(name) {
  const t = el("div", "initials", initials(name));
  const h = hue(name);
  t.style.background = `linear-gradient(135deg, hsl(${h} 55% 28%), hsl(${(h + 40) % 360} 65% 45%))`;
  return t;
}
/* trainee pictures: api.picture gives a cached path, or null while it downloads (the initials stand in meanwhile) */
const pictures = {};
function pictureInto(box, cardId, name) {
  clear(box);
  const url = cardId ? pictures[cardId] : null;
  if (url) { const img = el("img"); img.alt = ""; img.src = url; img.onerror = () => { clear(box).appendChild(initialsTile(name)); }; box.appendChild(img); return; }
  box.appendChild(initialsTile(name));
  if (!cardId || pictures[cardId] === null || pictures[cardId] === false || !api.picture) return;
  pictures[cardId] = null;  // asked: the first ask starts the download, so ask again a few times while it runs
  askPicture(cardId, 6);
}
function askPicture(cardId, tries) {
  Promise.resolve(api.picture(cardId)).then((u) => {
    if (u) { pictures[cardId] = u; document.querySelectorAll(`[data-card="${cardId}"]`).forEach((b) => pictureInto(b, cardId, b.dataset.name)); if (state && state.settings.background === "trainee") applyBackground(); }
    else if (tries > 1) setTimeout(() => askPicture(cardId, tries - 1), 2000);
    else pictures[cardId] = false;  // none on GameTora (or offline): the initials stay this session
  }).catch(() => { pictures[cardId] = false; });
}
function pictureBox(cls, cardId, name) {
  const b = el("div", cls);
  if (cardId) b.dataset.card = cardId;
  b.dataset.name = name || "";
  pictureInto(b, cardId, name);
  return b;
}
function pictureCard({ cardId, name, chipsTL, chipsTR, badges, category, title }) {
  const c = el("div", "pcard");
  const th = pictureBox("pthumb", cardId, name);
  const tl = el("div", "tl"), tr = el("div", "tr"), bl = el("div", "bl");
  (chipsTL || []).forEach((x) => tl.appendChild(x));
  (chipsTR || []).forEach((x) => tr.appendChild(x));
  (badges || []).forEach((x) => bl.appendChild(x));
  c.append(th);
  const keepChips = () => th.append(tl, tr, bl);
  keepChips();
  new MutationObserver(() => { if (!th.contains(tl)) keepChips(); }).observe(th, { childList: true });
  const cat = el("div", "pcat", category || "");
  c.append(cat, el("div", "ptitle", title || name || ""));
  return c;
}

/* ---------- theme and window look ---------- */
function hexToRgba(hex, a) {
  const m = /^#([0-9a-f]{6})$/i.exec(hex || "");
  if (!m) return `rgba(74,222,128,${a})`;
  const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
function palette() {
  const s = state.settings;
  const base = PALETTES[s.theme] || PALETTES.Midnight;
  const pal = s.theme === "Custom" ? { ...PALETTES.Midnight, ...(s.custom_colors || {}) } : { ...base };
  if (s.accent && s.theme !== "Custom") pal.accent = s.accent;
  if (s.theme !== "Custom" || !(s.custom_colors || {}).glow) pal.glow = hexToRgba(pal.accent, 0.35);
  return pal;
}
let appliedOpacity = null;
let appliedOnTop = null;
function applyTheme() {
  const s = state.settings;
  const pal = palette();
  const root = document.documentElement.style;
  for (const k of TOKENS) root.setProperty(`--${k}`, pal[k]);
  root.setProperty("--radius", `${s.radius}px`);
  root.setProperty("--border-w", `${s.border}px`);
  root.setProperty("--font", `"${s.font}", "Segoe UI", system-ui, sans-serif`);
  root.setProperty("--anim", String(s.anim_speed || 1));
  root.setProperty("--pad", s.density === "compact" ? "12px" : "18px");
  root.setProperty("--dim", String(s.dim / 100));
  root.setProperty("--blur", `${s.blur}px`);
  const app = $("#app");
  const light = s.theme === "Light" || (s.theme === "Custom" && /^#[c-f]/i.test(pal.bg));
  document.documentElement.classList.toggle("light", light);
  app.classList.toggle("grid-on", !!s.grid);
  app.classList.toggle("rainbow", !!s.rainbow_border && s.animations);
  app.classList.toggle("rainbow-still", !!s.rainbow_border && !s.animations);  // animations off: a still rainbow
  app.classList.toggle("colorful-icons", !!s.colorful_icons);
  app.classList.toggle("mac-buttons", !!s.mac_buttons);
  app.classList.toggle("watermark", !!s.watermark);
  app.classList.toggle("no-anim", !s.animations);
  app.classList.toggle("anim-snappy", s.anim_style === "snappy");
  app.classList.toggle("anim-minimal", s.anim_style === "minimal");
  $("#verTag").textContent = s.show_version ? `v${state.version}` : "";
  $("#navArrows").hidden = !s.nav_arrows;
  applyBackground();
  applyWindow();
}
function applyBackground() {
  const s = state.settings;
  const img = $("#bgImg"), vid = $("#bgVideo"), track = $("#bgTrack");
  let url = null, isTrack = false;
  if ((s.background === "picture" || s.background === "gif") && state.background_url) url = state.background_url;
  if (s.background === "trainee") {
    const cid = currentCardId();
    url = cid ? pictures[cid] || null : null;
    if (!url) isTrack = true;  // no picture yet: the track stands in
  }
  if (s.background === "track") isTrack = true;
  const on = !!url || isTrack;
  const isVideo = !!url && /\.(mp4|webm)$/i.test(url);
  $("#bg").classList.toggle("on", on);
  $("#app").classList.toggle("has-bg", on);
  $("#app").classList.toggle("glass", on && s.glass);
  track.classList.toggle("on", isTrack);
  img.classList.toggle("on", !!url && !isVideo);
  vid.classList.toggle("on", isVideo);
  if (url && !isVideo && img.getAttribute("src") !== url) img.src = url;
  if (isVideo && vid.getAttribute("src") !== url) { vid.src = url; vid.play().catch(() => {}); }
  if (!isVideo && !vid.paused) vid.pause();
}
function applyWindow() {
  const s = state.settings;
  const want = s.solid_when_focused && document.hasFocus() ? 100 : s.opacity;
  if (api.set_opacity && want !== appliedOpacity) { appliedOpacity = want; Promise.resolve(api.set_opacity(want)).catch(() => {}); }
  if (api.set_on_top && appliedOnTop !== s.always_on_top) {
    if (appliedOnTop !== null || s.always_on_top) Promise.resolve(api.set_on_top(s.always_on_top)).catch(() => {});
    appliedOnTop = s.always_on_top;
  }
}

/* ---------- sounds (WebAudio, no files) ---------- */
let audio = null;
function tone(freq, start, dur, type, gain) {
  audio = audio || new (window.AudioContext || window.webkitAudioContext)();
  const o = audio.createOscillator(), g = audio.createGain();
  o.type = type; o.frequency.value = freq;
  const t0 = audio.currentTime + start;
  g.gain.setValueAtTime(0.0001, t0);
  g.gain.exponentialRampToValueAtTime(gain, t0 + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
  o.connect(g).connect(audio.destination);
  o.start(t0); o.stop(t0 + dur + 0.02);
}
function clickSound(kind) {
  try { if (kind === "click") tone(1800, 0, 0.035, "square", 0.04); else if (kind === "soft") tone(620, 0, 0.08, "sine", 0.08); } catch (e) { /* no audio device */ }
}
function fanfare() {
  try { [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.13, i === 3 ? 0.6 : 0.16, "triangle", 0.12)); } catch (e) { /* no audio device */ }
}

/* ---------- status, notices, toasts ---------- */
function toast(msg, force) {
  if (!force && state && state.settings.toast === false) return;
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("on");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("on"), 2800);
}
function renderStatus() {
  const snap = live || {};
  let st = STATUS.idle, text = STATUS.idle.label;
  const turn = snap.turn ? ` · turn ${snap.turn}` : "";
  if (botPaused) { st = STATUS.paused; text = "Paused"; }
  else if (snap.mode === "playing") { st = STATUS.playing; text = `${state && state.safety.live_session ? "Live" : "Playing"}${turn}`; }
  else if (state && state.running && state.safety.live_session) { st = STATUS.playing; text = `Live${turn}`; }
  else if (snap.mode === "watching" || (state && state.running)) { st = STATUS.watching; text = `Watching${turn}`; }
  else if (stoppedBad && Date.now() - stoppedAt < 60000) { st = STATUS.stopped; text = "Stopped"; }
  if (snap.stale) text += " · reconnecting";
  $("#status").dataset.tone = st.tone;
  $("#statusText").textContent = text;
}
function renderNotice() {
  const liveOn = state.safety.live_session;
  $("#notice").classList.toggle("live", liveOn);
  const k = keys();
  $("#noticeText").textContent = liveOn ? `LIVE. The bot is using your mouse. ${k.pause} pauses, ${k.stop} stops.` : "Dry run is on. The bot watches and decides but never clicks. Carats are never spent.";
  $("#noticeBtn").textContent = liveOn ? "Switch to dry run" : "Go live…";
  $("#noticeBtn").hidden = !liveOn && state.safety.dry_run_setting;
}

/* ---------- Home: Overview (the Dashboard) ---------- */
function currentCardId() {
  const name = (live && live.trainee) || (live && live.last_career && live.last_career.trainee);
  return name && rosterByCard[name] ? rosterByCard[name].card_id : null;
}
function fmtTime(t) { return t ? new Date(t * 1000).toLocaleTimeString([], { hour12: false }) : ""; }
function fmtDate(t) { return t ? new Date(t * 1000).toLocaleDateString([], { day: "numeric", month: "short" }) : ""; }
function num(n) { return n == null ? "—" : Number(n).toLocaleString(); }
function humanChoice(chosen) {
  const [kind, arg] = String(chosen || "").split(/:(.*)/s);
  if (kind === "train" && arg) return `Train ${arg[0].toUpperCase()}${arg.slice(1)}`;
  if (kind === "lesson" && arg) return `Lesson: ${arg}`;
  if (kind === "skills" && arg) return `Buy ${arg.split(",").join(", ")}`;
  if (kind === "choice") return `Event choice ${arg}`;
  if (kind === "race") return "Race";
  if (kind.startsWith("rest")) return "Rest";
  return chosen || "—";
}
function tile(label, value, sub, color) {
  const c = card();
  c.append(el("div", "label-up", label));
  const v = el("div", "big", value);
  if (color) v.style.color = `var(--${color})`;
  if (sub) v.appendChild(el("small", "", sub));
  c.appendChild(v);
  return c;
}
function nowCard(snap) {
  const c = card("now");
  const r = rosterByCard[snap.trainee] || {};
  c.appendChild(pictureBox("portrait", r.card_id, snap.trainee));
  const m = el("div", "now-main");
  m.append(el("div", "now-title", snap.trainee || "Trainee"));
  const prof = state.profile || {};
  m.append(el("div", "muted", [prof.scenario || "Grand Concert", r.distance, r.style].filter(Boolean).join(" · ")));
  const chips = el("div", "chips");
  if (snap.mode === "playing") chips.append(chip(state.safety.live_session ? "● Live" : "● Playing", "green"));
  else chips.append(chip("● Watching", "blue"), chip("shadow run · no clicks"));
  if (snap.date_text) chips.append(chip(snap.date_text, "blue"));
  if (snap.goal_text) chips.append(chip(`Goal: ${snap.goal_text}${snap.goal_turns_left != null ? ` in ${snap.goal_turns_left} turn${snap.goal_turns_left === 1 ? "" : "s"}` : ""}`, "yellow"));
  if (snap.stale) chips.append(chip("reconnecting…"));
  const capNow = capChip(snap);
  if (capNow) chips.append(capNow);
  m.append(chips);
  const turn = snap.turn || 0;
  const bar = el("div", "bar"); bar.style.marginTop = "10px";
  const fill = el("i"); fill.style.width = `${Math.min(100, (turn / TURNS) * 100)}%`; bar.appendChild(fill);
  m.append(bar, el("div", "muted small", `Turn ${turn || "—"} of ${TURNS}${snap.minutes_left != null ? ` · about ${snap.minutes_left} min left` : ""}`));
  c.appendChild(m);
  const side = el("div", "now-side");
  side.append(el("div", "muted small", "Rating so far"));
  const est = snap.rating_estimate;
  const big = el("div", "big", est ? `≈ ${est.rank}` : "—");
  side.append(big, el("div", "muted small", est ? `≈ ${num(est.value)} (estimate)` : ""));
  const lc = snap.last_career;
  if (lc) side.append(el("div", "muted small", `last career ${lc.rank || ""} ${num(lc.rating)}`));
  c.appendChild(side);
  return c;
}
function statsCard(snap) {
  const c = card();
  c.append(el("div", "label-up", "Stats"));
  for (const k of Object.keys(STAT_NAMES)) {
    const v = (snap.stats || {})[k], cap = (snap.caps || {})[k] || 1200;
    const row = el("div", "stat");
    const bar = el("div", "bar"); const f = el("i"); f.style.width = `${v ? Math.min(100, (v / cap) * 100) : 0}%`; f.style.background = STAT_COLORS[k]; bar.appendChild(f);
    const val = el("div", "v", v == null ? "—" : v);
    if ((snap.caps || {})[k]) val.appendChild(el("span", "", ` /${cap}`));
    row.append(el("span", "", STAT_NAMES[k]), bar, val);
    c.appendChild(row);
  }
  return c;
}
function capChip(snap) {
  // the daily play cap (safety.daily_cap_hours): `umabot loop` starts no new career past it
  if (snap.cap_hours == null) return null;
  const h = snap.play_hours_today || 0, cap = snap.cap_hours;
  if (h >= cap) return chip(`Daily cap reached: ${h.toFixed(1)} h of ${cap} h, no new careers today`, "red");
  return chip(`Today ${h.toFixed(1)} h of ${cap} h bot play`, h >= 0.8 * cap ? "yellow" : null);
}
function idleCard(snap) {
  const c = card();
  const lc = snap.last_career;
  if (lc) {
    const r = rosterByCard[lc.trainee] || {};
    const row = el("div", "now");
    row.appendChild(pictureBox("portrait", r.card_id, lc.trainee));
    const m = el("div", "now-main");
    m.append(el("div", "label-up", "Last career"), el("div", "now-title", lc.trainee || "Trainee"));
    const chips = el("div", "chips");
    if (lc.rank) chips.append(chip(lc.rank, lc.rank.startsWith("S") ? "yellow" : "blue"));
    chips.append(chip(`Rating ${num(lc.rating)}`), chip(fmtDate(lc.ended)));
    m.append(chips);
    row.append(m);
    const side = el("div", "now-side");
    side.append(el("div", "muted small", "Result"), el("div", "big", lc.rank || "—"));
    row.append(side);
    c.appendChild(row);
  } else c.appendChild(emptyState("trophy", "No careers yet. Start watching to see the bot read the game."));
  const g = state.game, p = state.profile;
  const info = el("div", "chips");
  info.append(chip(g.found ? "● Game found" : "Game not running", g.found ? "green" : "red"));
  if (p) info.append(chip(p.trainee_name));
  const capIdle = capChip(snap);
  if (capIdle) info.append(capIdle);
  if (state.running) info.append(chip("Starting…", "blue"));
  c.appendChild(info);
  const actions = el("div", "idle-actions");
  const start = button(state.running ? "Open the run" : "Start watching", () => (state.running ? go("run") : startRun()), "accent");
  const gl = button("Go live…", goLive);
  gl.disabled = state.safety.dry_run_setting || !state.running;
  gl.title = state.safety.dry_run_setting ? "Allow live mode in Settings › Safety first" : state.running ? "" : "Start watching first";
  actions.append(start, gl);
  c.appendChild(actions);
  return c;
}
function renderOverview() {
  const top = clear($("#dashTop"));
  const snap = live || {};
  if (!snap.mode || snap.mode === "idle") top.appendChild(idleCard(snap));
  else {
    top.appendChild(nowCard(snap));
    const row = el("div", "dash-row");
    row.appendChild(statsCard(snap));
    const tiles = el("div", "tiles-col");
    const mood = MOODS[snap.mood] || ["—", "muted"];
    tiles.append(tile("Energy", snap.energy == null ? "—" : snap.energy, snap.energy == null ? "" : "%"), tile("Mood", mood[0], "", mood[1]),
      tile("Skill points", num(snap.skill_pts)), tile("Songs", snap.songs == null ? "—" : snap.songs, " /18"));
    const d = card("wide");
    d.append(el("div", "label-up", "Last decision"));
    const ld = snap.last_decision;
    d.append(el("div", "decision-title", ld ? humanChoice(ld.chosen) : "Waiting for the first decision"));
    if (ld && ld.why) d.append(el("div", "muted small", ld.why));
    tiles.append(d);
    row.appendChild(tiles);
    top.appendChild(row);
  }
  renderPanel();
}
function renderPanel() {
  const snap = live || {};
  const tabs = clear($("#panelTabs"));
  const defs = [["activity", "Activity", (snap.activity || []).length], ["log", "Log", null], ["problems", "Problems", (snap.problems || []).length]];
  for (const [id, label, n] of defs) {
    const b = el("button", "ptab", label);
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(panelTab === id));
    if (n) b.appendChild(chip(String(n), id === "problems" ? "red" : null));
    b.addEventListener("click", () => { panelTab = id; renderPanel(); });
    tabs.appendChild(b);
  }
  tabs.appendChild(el("span", "tb-spacer"));
  const st = el("span", "pstat" + (state.running || snap.mode === "playing" ? " live" : ""));
  st.append(el("span", "sdot"), el("span", "", state.running || snap.mode === "playing" ? "Running" : "Idle"));
  tabs.appendChild(st);
  $("#panelActivity").classList.toggle("on", panelTab === "activity");
  $("#console").classList.toggle("on", panelTab === "log");
  $("#panelProblems").classList.toggle("on", panelTab === "problems");
  const feed = clear($("#panelActivity"));
  if (!(snap.activity || []).length) feed.appendChild(emptyState("list", "Nothing yet. What the bot does shows up here."));
  for (const a of snap.activity || []) feed.appendChild(eventRow(a.icon, a.title, a.detail, a.t));
  const probs = clear($("#panelProblems"));
  if (!(snap.problems || []).length) probs.appendChild(emptyState("shield", "No problems. When the bot is unsure it stops and saves the frame here."));
  for (const p of snap.problems || []) {
    const r = eventRow("alert", p.reason, "", p.t);
    if (p.frame) r.querySelector(".etext").appendChild(button("Open frame", async () => { const x = await api.open_path(p.frame); if (!x.ok) toast(x.error, true); }));
    probs.appendChild(r);
  }
  if (!$("#console").childElementCount) $("#console").appendChild(emptyState("list", "The bot's output appears here once it runs."));
}
function eventRow(ic, title, detail, t) {
  const r = el("div", "ev");
  const i = el("span", "eic"); i.appendChild(icon(ICONS[ic] ? ic : "circle"));
  const tx = el("div", "etext"); tx.append(el("div", "", title));
  if (detail) tx.append(el("div", "edetail", detail));
  r.append(i, tx, el("span", "etime", fmtTime(t)));
  return r;
}

/* ---------- Home: Update log ---------- */
function renderUpdates() {
  const box = clear($("#updates"));
  box.append(el("h2", "", "What's new"));
  const c = card();
  (state.changelog || []).forEach((entry, i) => {
    const h = el("div", "row between");
    const left = el("div", "row gap");
    left.append(el("strong", "", `v${entry.version}`));
    if (i === 0) left.append(chip("LATEST", "green"));
    h.append(left, el("span", "muted small", entry.date));
    const ul = el("ul", "muted");
    for (const it of entry.items) ul.appendChild(el("li", "", it));
    c.append(h, ul);
  });
  if (!(state.changelog || []).length) c.appendChild(emptyState("list", "No update notes."));
  box.appendChild(c);
}

/* ---------- Run ---------- */
function renderRun() {
  const head = clear($("#runHead"));
  const p = state.profile;
  const c = card();
  const top = el("div", "row between wrap gap");
  const t = el("div");
  t.append(el("h2", "", p ? `${state.settings.hide_names ? "Trainee" : p.trainee_name.replace(/^\[.*?\]\s*/, "")} · ${p.scenario}` : "Live run"));
  t.append(el("div", "muted", state.running ? (state.safety.live_session ? "Playing live: the bot uses your mouse." : "Watching the game. The bot reads each screen and decides, but never clicks.") : "Not running."));
  const btns = el("div", "row gap wrap");
  const startB = button("Start watching", startRun, "accent"); startB.disabled = state.running;
  const stopB = button("Stop", async () => { await api.stop_run(); await refresh(); }, "danger"); stopB.disabled = !state.running;
  const liveB = button("Go live…", goLive); liveB.disabled = !state.running || state.safety.live_session || state.safety.dry_run_setting;
  const dryB = button("Switch to dry run", async () => { await api.go_dry(); await refresh(); }); dryB.disabled = !state.safety.live_session;
  btns.append(startB, stopB, liveB, dryB);
  top.append(t, btns);
  c.appendChild(top);
  head.appendChild(c);
  const rs = $("#runState");
  rs.className = "pstat" + (state.running ? " live" : "");
  clear(rs).append(el("span", "sdot"), el("span", "", state.running ? (state.safety.live_session ? "LIVE" : "Watching") : "Idle"));
}
function consoleLine(ev) {
  const line = el("div");
  line.append(el("span", "t", fmtTime(ev.t)));
  const msg = el("span", ev.kind === "screen" ? "screen-line" : ev.kind === "stopped" ? "stop" : ev.kind === "error" ? "error" : "",
    ev.kind === "screen" ? `screen: ${ev.text}` : ev.kind === "stopped" ? `stopped: ${ev.text}` : ev.text);
  line.append(msg);
  return line;
}
function appendConsole(ev) {
  logLines.push(ev);
  if (logLines.length > 500) logLines.shift();
  for (const id of ["#console", "#runConsole"]) {
    const box = $(id);
    const empty = box.querySelector(".empty"); if (empty) empty.remove();
    const stick = box.scrollTop + box.clientHeight >= box.scrollHeight - 8;
    box.appendChild(consoleLine(ev));
    while (box.childElementCount > 500) box.firstChild.remove();
    if (stick) box.scrollTop = box.scrollHeight;
  }
}

/* ---------- Careers ---------- */
function svgEl(name, attrs, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  return e;
}
function drawTrend(trend) {
  const svg = clear($("#trendChart"));
  const pts = trend.points || [];
  const W = 720, H = 240, L = 48, R = 40, T = 12, B = 24;
  if (!pts.length) { svg.appendChild(svgEl("text", { x: W / 2, y: H / 2, "text-anchor": "middle" }, "No rated careers yet")); return; }
  const bands = Object.entries(trend.bands || {});
  const vals = pts.map((p) => p.rating).concat(bands.map(([, v]) => v));
  const lo = Math.floor(Math.min(...vals) / 1000) * 1000 - 500, hi = Math.ceil(Math.max(...vals) / 1000) * 1000 + 500;
  const x = (n) => L + (pts.length === 1 ? (W - L - R) / 2 : ((n - 1) / (pts.length - 1)) * (W - L - R));
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  for (let v = Math.ceil(lo / 2000) * 2000; v <= hi; v += 2000) svg.append(svgEl("line", { class: "grid", x1: L, x2: W - R, y1: y(v), y2: y(v) }), svgEl("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, v));
  for (const [name, v] of bands) svg.append(svgEl("line", { class: "band", x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: name === "S" ? "#fbbf24" : "#a78bfa" }), svgEl("text", { x: W - R + 4, y: y(v) + 4 }, name));
  svg.appendChild(svgEl("polyline", { class: "mean", points: pts.map((p) => `${x(p.n)},${y(p.mean)}`).join(" ") }));
  for (const p of pts) {
    const c = svgEl("circle", { class: "dot" + (p.rating >= ((trend.bands || {}).S || Infinity) ? " s" : ""), cx: x(p.n), cy: y(p.rating), r: 4 });
    c.appendChild(svgEl("title", {}, `#${p.n} ${p.rank || ""} ${p.rating}${p.trainee ? " · " + p.trainee : ""}`));
    svg.appendChild(c);
  }
  svg.appendChild(svgEl("text", { x: L, y: H - 6 }, "1"));
  svg.appendChild(svgEl("text", { x: W - R, y: H - 6, "text-anchor": "end" }, String(pts.length)));
}
function rankTone(rank) { return !rank ? null : rank.startsWith("SS") ? "purple" : rank.startsWith("S") ? "yellow" : "blue"; }
function renderCareerGrid() {
  const filter = $("#histTrainee").value;
  const rows = histRows.filter((r) => !filter || r.trainee === filter);
  const grid = clear($("#careerGrid"));
  if (!rows.length) { grid.appendChild(emptyState("trophy", "No careers yet")); return; }
  for (const r of rows) {
    const ro = rosterByCard[r.trainee] || {};
    const name = r.trainee || "Trainee";
    grid.appendChild(pictureCard({
      cardId: ro.card_id, name,
      chipsTL: [chip(r.rank || (r.result === "complete" ? "—" : "unfinished"), "dark")],
      chipsTR: [chip(fmtDate(r.ended), "dark")],
      badges: [r.rating != null ? chip(num(r.rating), rankTone(r.rank) || "blue") : chip("no rating", "red")].concat(r.songs != null ? [chip(`♪ ${r.songs}/18`, "purple")] : []),
      category: [r.scenario === "grand_concert" ? "Grand Concert" : r.scenario, `${r.minutes} min`, `${r.skills} skills`].filter(Boolean).join(" · "),
      title: name,
    }));
  }
}
async function loadHistory() {
  let rows = [], trend = { points: [], bands: {}, summary: [], trainees: [] };
  try {
    const sel = $("#histTrainee");
    histRows = rows = await api.history();
    const names = [...new Set(rows.map((r) => r.trainee).filter(Boolean))].sort();
    const keep = names.includes(sel.value) ? sel.value : "";
    clear(sel);
    for (const n of [""].concat(names)) { const o = el("option", "", n || "All trainees"); o.value = n; sel.appendChild(o); }
    sel.value = keep;
    trend = await api.rating_trend(keep || null);
  } catch (e) { toast("Could not read the history", true); }
  $("#histSub").textContent = `${rows.length} finished career${rows.length === 1 ? "" : "s"}`;
  drawTrend(trend);
  const grid = clear($("#histSummary"));
  for (const s of trend.summary || []) {
    const c = card();
    c.append(el("div", "label", s.trainee), el("div", "value", `mean ${num(s.mean)} · best ${num(s.best)}`), el("div", "muted small", `${s.careers} careers · S rate ${Math.round(s.s_rate * 100)}%`));
    grid.appendChild(c);
  }
  renderCareerGrid();
}

/* ---------- Roster ---------- */
async function fetchRoster() {
  try { rosterRows = await api.roster(); } catch (e) { rosterRows = []; }
  for (const k of Object.keys(rosterByCard)) delete rosterByCard[k];
  for (const r of rosterRows) rosterByCard[r.card] = r;
}
async function loadRoster() {
  await fetchRoster();
  const grid = clear($("#rosterGrid"));
  $("#rosterSub").textContent = `${rosterRows.length} trainees · view only`;
  if (!rosterRows.length) { grid.appendChild(emptyState("users", "No trainees found")); return; }
  for (const r of rosterRows) {
    grid.appendChild(pictureCard({
      cardId: r.card_id, name: r.card,
      chipsTL: r.distance ? [chip(r.distance, "dark")] : [],
      chipsTR: (r.style ? [chip(r.style, "dark")] : []).concat(r.build ? [chip("Build: " + r.build.map((x) => SPARK_LABEL[x] || x).join(", "), "green")] : []),
      badges: (r.best_rank ? [chip(`★ ${r.best_rank} ${num(r.best_rating)}`, rankTone(r.best_rank))] : []).concat([chip(`${r.careers} career${r.careers === 1 ? "" : "s"}`, r.careers ? "green" : null)]),
      category: [r.outfit, r.surface].filter(Boolean).join(" · "),
      title: r.name,
    }));
  }
}

/* ---------- Set up build (docs/superpowers/specs/2026-11-23-set-up-build-revamp-design.md) ---------- */
const SPARK_LABEL = { turf: "Turf", dirt: "Dirt", sprint: "Sprint", mile: "Mile", medium: "Medium", long: "Long",
  front: "Front Runner", pace: "Pace Chaser", late: "Late Surger", end: "End Closer" };
const BUILD_STYLES = ["front", "pace", "late", "end"], BUILD_DISTANCES = ["sprint", "mile", "medium", "long"], BUILD_SURFACES = ["turf", "dirt"];
const BUILD_PURPOSES = [["rank", "Rank"], ["sparks", "Sparks"], ["cm", "Champions Meeting"]];
const build = { card: null, trainees: [], choice: { purpose: "rank", style: null, distance: null, surface: null }, gifText: "",
  sparks: [], pin_own: null, pin_guest: null, page: null, rows: [], error: null, retry: 0, legaciesOpen: false, loadedHide: false };
function buildSparks() { return [build.choice.style, build.choice.distance, build.choice.surface].filter(Boolean); }
async function loadBuild(keepChoice) {
  build.loadedHide = !!(state && state.settings.hide_names);
  try { build.page = await api.build_page(build.card); } catch (e) {
    build.page = { card: build.card, build: null, choice: build.choice, playable: true, preset: null, photo: null, gif: null,
      sparks: Object.keys(SPARK_LABEL), store_age_h: null, rows: [], error: String(e) };
  }
  const b = build.page.build;
  if (!keepChoice) {
    const c = build.page.choice || {};
    build.choice = { purpose: c.purpose || "rank", style: c.style || null, distance: c.distance || null, surface: c.surface || null };
    build.gifText = c.gif_url || "";
    build.pin_own = b ? b.pin_own : null;
    build.pin_guest = b ? b.pin_guest : null;
    build.rows = build.page.rows || [];
    build.error = build.page.error || null;
  }
  build.sparks = buildSparks();
  // an older build the three dropdowns cannot show whole: list its stored sparks until the owner changes a dropdown
  if (!keepChoice && build.page.legacy_sparks && build.page.legacy_sparks.length) build.sparks = build.page.legacy_sparks.slice();
  else if (!build.sparks.length && b && b.sparks) build.sparks = b.sparks.slice();
}
/* pictures still downloading come back null: ask the page again a few times, keeping what is typed */
function pendingBuildPictures() {
  const p = build.page;
  if (!p || (state && state.settings.hide_names)) return false;
  const cards = p.preset ? p.preset.cards.concat(p.preset.friend ? [p.preset.friend] : []) : [];
  return !p.photo || !!(p.choice && p.choice.gif_url && !p.gif) || cards.some((c) => !c.picture);
}
function retryBuildPictures(card) {
  if (build.retry <= 0 || !pendingBuildPictures()) return;
  build.retry -= 1;
  setTimeout(async () => {
    if (build.card !== card || $("#buildsPage").hidden) return;
    const keep = build.page && build.page.gif_error;
    await loadBuild(true);
    if (keep) build.page.gif_error = keep;
    drawBuilds();
    retryBuildPictures(card);
  }, 2000);
}
async function refreshCandidates() {
  build.sparks = buildSparks();
  if (!build.sparks.length) { build.rows = []; build.error = null; return; }
  try {
    const r = await api.build_candidates(build.card, build.sparks);
    build.rows = r.rows || []; build.error = r.error || null;
  } catch (e) { build.rows = []; build.error = String(e); }
}
async function renderBuilds() {
  // trainees by card id: with hide_names on the labels are masked, the ids still work
  try { build.trainees = await api.build_trainees(); } catch (e) { build.trainees = []; }
  if (!build.trainees.some((t) => t.id === build.card)) { build.card = build.trainees.length ? build.trainees[0].id : null; build.page = null; }
  if (build.card && build.page && build.loadedHide !== !!(state && state.settings.hide_names)) build.page = null;  // Hide names flipped: reload the masked/unmasked data
  if (build.card && (!build.page || build.page.card !== build.card)) { build.retry = 3; await loadBuild(false); }
  drawBuilds();
  if (build.card) retryBuildPictures(build.card);
}
function buildPick(label, options, key) {
  const l = el("label", "inline-label", label + " ");
  l.appendChild(dropdown([["", "—"]].concat(options.map((o) => [o, SPARK_LABEL[o]])), build.choice[key] || "", async (v) => {
    build.choice[key] = v || null; await refreshCandidates(); drawBuilds();
  }));
  return l;
}
function buildTile(item, hide) {
  const t = el("div", "build-tile" + (item ? "" : " empty"));
  if (item && item.picture && !hide) { const img = el("img"); img.alt = ""; img.src = item.picture; img.title = item.name; t.appendChild(img); }
  else if (item) { if (!hide) t.title = item.name; t.appendChild(el("span", "small muted", hide ? "?" : initials(item.name))); }
  return t;
}
function drawBuilds() {
  const box = clear($("#buildsPage"));
  const hide = !!(state && state.settings.hide_names);
  const head = el("div", "page-head");
  const t = el("div");
  t.append(el("h2", "", "Set up build"), el("p", "muted", "Pick a trainee and what her next careers are for: they use the legacies with the most stars for it."));
  head.appendChild(t);
  box.appendChild(head);
  if (!build.card) { box.appendChild(emptyState("users", "No trainees found")); return; }
  const page = build.page;
  const label = (build.trainees.find((x) => x.id === build.card) || {}).label || "";
  const c = card("build-card");
  // top: trainee picker left, photo right
  const top = el("div", "build-top");
  const pick = el("label", "inline-label", "Trainee ");
  pick.appendChild(dropdown(build.trainees.map((x) => [String(x.id), x.label]), String(build.card), (v) => { build.card = Number(v); build.page = null; renderBuilds(); }));
  const photo = el("div", "build-photo");
  if (page.photo && !hide) { const img = el("img"); img.alt = ""; img.src = page.photo; img.onerror = () => { clear(photo).appendChild(initialsTile(label)); }; photo.appendChild(img); }
  else photo.appendChild(initialsTile(label));
  top.append(pick, photo);
  c.appendChild(top);
  // the row: Style, Distance, Surface, For
  const row = el("div", "row gap wrap build-row");
  row.append(buildPick("Style", BUILD_STYLES, "style"), buildPick("Distance", BUILD_DISTANCES, "distance"), buildPick("Surface", BUILD_SURFACES, "surface"));
  const forBox = el("label", "inline-label", "For ");
  forBox.appendChild(segmented(BUILD_PURPOSES, build.choice.purpose, (v) => { build.choice.purpose = v; drawBuilds(); }));
  row.appendChild(forBox);
  c.appendChild(row);
  if (page.legacy_sparks && page.legacy_sparks.length) {
    c.appendChild(el("p", "muted small", `Older build: sparks ${page.legacy_sparks.map((s) => SPARK_LABEL[s] || s).join(", ")}; saving replaces them with the row above.`));
  }
  if (build.choice.purpose !== "rank") c.appendChild(el("p", "muted small", "Not playable yet: careers play for rank"));
  // bottom: preset left, GIF right
  const bottom = el("div", "build-bottom");
  const left = el("div", "build-preset");
  const preset = page.preset;
  left.appendChild(el("div", "label-up", preset ? (hide ? "Deck hidden" : preset.name) : "No preset for her"));
  const tiles = el("div", "row gap wrap");
  if (preset) {
    for (const p of preset.cards) tiles.appendChild(buildTile(p, hide));
    tiles.appendChild(buildTile(preset.friend, hide));
  }
  left.appendChild(tiles);
  const right = el("div", "build-gif");
  const gifBox = el("div", "build-gifbox");
  if (page.gif && !hide) { const img = el("img"); img.alt = ""; img.src = page.gif; gifBox.appendChild(img); }
  else gifBox.appendChild(el("span", "small muted", "No GIF"));
  const link = el("input", "build-link"); link.type = "text"; link.placeholder = "Paste GIF link"; link.value = hide ? "" : build.gifText;
  link.disabled = hide;
  link.addEventListener("input", () => { build.gifText = link.value.trim(); });
  right.append(gifBox, link);
  if (page.gif_error) right.appendChild(el("p", "small build-gif-error", page.gif_error));
  bottom.append(left, right);
  c.appendChild(bottom);
  if (page.store_age_h != null && page.store_age_h > 24) {
    c.appendChild(el("p", "muted small", `The legacy list is ${Math.round(page.store_age_h)} h old: run the bot through the game's Home to refresh it.`));
  }
  const actions = el("div", "row gap");
  actions.append(
    button("Save", async () => {
      const ch = build.choice;
      // gif_url null keeps the stored link; "" clears it. With names hidden the box is empty and the stored link stays.
      const gif = hide ? null : build.gifText;
      const r = await api.save_build(build.card, ch.purpose, ch.style, ch.distance, ch.surface, gif, build.pin_own, build.pin_guest);
      toast(r.ok ? "Build saved" : r.error, true);
      if (!r.ok) return;
      build.retry = 3; await loadBuild(false);
      if (r.gif_error) { build.page.gif_error = r.gif_error; build.gifText = gif || ""; toast(r.gif_error, true); }
      drawBuilds(); retryBuildPictures(build.card);
    }, "primary"),
    button("Clear", async () => { await api.clear_build(build.card); toast("Build cleared", true); build.page = null; renderBuilds(); }));
  c.appendChild(actions);
  box.appendChild(c);
  // the legacy list, collapsed
  const det = el("details", "build-legacies");
  det.appendChild(el("summary", "", "Legacies this build picks"));
  if (build.error) det.appendChild(el("p", "muted", build.error));
  else if (!build.sparks.length) det.appendChild(el("p", "muted small", "Pick a style, distance or surface to see the legacies."));
  else {
    det.appendChild(el("div", "muted small section-gap", "Stars: the legacy's own, then its two parents'. The chosen pair is highlighted; click a row to pin it to its slot (Save keeps it)."));
    const table = el("table", "build-table");
    const hr = el("tr");
    for (const h of ["Legacy", "Kind", ...build.sparks.map((s) => SPARK_LABEL[s]), "Rank score", ""]) hr.appendChild(el("th", "", h));
    table.appendChild(hr);
    for (const r of build.rows) {
      const pinned = r.key === (r.own ? build.pin_own : build.pin_guest);
      const tr = el("tr", r.chosen ? "chosen" : "");
      tr.append(el("td", "", r.name), el("td", "", r.own ? "Own" : "Guest"),
        ...build.sparks.map((s) => el("td", "", r.stars[s] || "")), el("td", "", num(r.rank_score)),
        el("td", "", pinned ? "pinned" : r.chosen ? "chosen" : ""));
      tr.addEventListener("click", () => {
        if (r.own) build.pin_own = pinned ? null : r.key; else build.pin_guest = pinned ? null : r.key;
        build.legaciesOpen = true; drawBuilds();
      });
      table.appendChild(tr);
    }
    det.appendChild(table);
  }
  det.open = build.legaciesOpen;
  det.addEventListener("toggle", () => { build.legaciesOpen = det.open; });
  box.appendChild(det);
}

/* ---------- Settings ---------- */
function themeStrips() {
  const s = state.settings;
  const box = el("div", "themes");
  const custom = el("button", "theme");
  custom.setAttribute("aria-pressed", String(s.theme === "Custom"));
  const cs = { ...PALETTES.Midnight, ...(s.custom_colors || {}) };
  const strip0 = el("div", "strip"); for (const k of ["bg", "surface", "surface2", "text"]) { const i = el("i"); i.style.background = cs[k]; strip0.appendChild(i); }
  const n0 = el("div", "tname"); n0.append(el("span", "", "+ Custom theme"), el("span", "", s.theme === "Custom" ? "✓" : ""));
  custom.append(strip0, n0);
  custom.addEventListener("click", () => { expanded.colors = true; save({ theme: "Custom" }); });
  box.appendChild(custom);
  for (const name of THEME_ORDER) {
    const p = PALETTES[name];
    const b = el("button", "theme");
    b.setAttribute("aria-pressed", String(s.theme === name));
    const strip = el("div", "strip");
    for (const k of name === "Light" ? ["bg", "surface", "surface2", "text"] : ["bg", "surface2", "accent", "text"]) { const i = el("i"); i.style.background = p[k]; strip.appendChild(i); }
    const n = el("div", "tname"); n.append(el("span", "", name), el("span", "", s.theme === name ? "✓" : ""));
    b.append(strip, n);
    b.addEventListener("click", () => save({ theme: name, accent: p.accent }));
    box.appendChild(b);
  }
  return box;
}
function accentSwatches() {
  const s = state.settings;
  const box = el("div", "swatches");
  for (const [name, hex] of ACCENTS) {
    const b = el("button", "swatch");
    b.style.background = hex; b.title = name; b.setAttribute("aria-label", name);
    b.setAttribute("aria-pressed", String((s.accent || "").toLowerCase() === hex));
    b.addEventListener("click", () => save({ accent: hex }));
    box.appendChild(b);
  }
  const custom = el("input", "swatch-input"); custom.type = "color"; custom.value = s.accent; custom.title = "Custom accent";
  custom.addEventListener("change", () => save({ accent: custom.value }));
  box.appendChild(custom);
  return box;
}
function fontTiles() {
  const box = el("div", "tiles");
  for (const f of FONTS) {
    const b = el("button", "tile font", "Aa");
    b.style.fontFamily = `"${f}"`; b.title = f;
    b.setAttribute("aria-pressed", String(state.settings.font === f));
    b.addEventListener("click", () => save({ font: f }));
    box.appendChild(b);
  }
  return box;
}
function bgTiles() {
  const s = state.settings;
  const box = el("div", "tiles");
  const defs = [["none", "None", ""], ["trainee", "Trainee", "trainee-tile"], ["track", "Track", "track-tile"], ["picture", "＋ Picture", ""], ["gif", "＋ GIF / video", ""]];
  for (const [mode, label, cls] of defs) {
    const b = el("button", "tile " + cls, label);
    b.setAttribute("aria-pressed", String(s.background === mode));
    b.addEventListener("click", async () => {
      if (mode === "picture" || mode === "gif") {
        const r = await api.choose_background(mode);
        if (!r.ok && r.error !== "No file chosen") toast(r.error, true);
        await refresh();
      } else save({ background: mode });
    });
    box.appendChild(b);
  }
  return box;
}
function liveVar(name, unit) { return (v) => document.documentElement.style.setProperty(name, `${v}${unit}`); }
function block(node) { const b = el("div", "sblock"); b.appendChild(node); return b; }
function collapser(id, ic, title, sub, count, rows) {
  const r = settingsRow({ icon: ic, title, sub, control: [chip(String(count))] });
  r.classList.add("collapser");
  r.setAttribute("aria-expanded", String(!!expanded[id]));
  r.insertBefore(icon("chev", "sicon chev"), r.firstChild.nextSibling);
  r.firstChild.remove();
  r.addEventListener("click", () => { expanded[id] = !expanded[id]; renderPage(); });
  return [r].concat(expanded[id] ? rows() : []);
}
function colourRows() {
  const s = state.settings;
  const pal = palette();
  const labels = { bg: "Background", surface: "Surface", surface2: "Surface 2", border: "Border", text: "Text", muted: "Muted text", accent: "Accent", glow: "Glow", danger: "Danger", warning: "Warning", success: "Success" };
  return TOKENS.map((k) => {
    const i = el("input", "swatch-input"); i.type = "color";
    i.value = /^#[0-9a-f]{6}$/i.test(pal[k]) ? pal[k] : "#4ade80";
    i.addEventListener("change", () => {
      const base = { ...palette(), ...(s.custom_colors || {}) };
      const colors = {};
      for (const t of TOKENS) if (/^#[0-9a-f]{6}$/i.test(base[t])) colors[t] = base[t];
      colors[k] = i.value;
      const changes = { theme: "Custom", custom_colors: colors };
      if (k === "accent") changes.accent = i.value;
      save(changes);
    });
    return settingsRow({ icon: "circle", title: labels[k], sub: `--${k}`, control: [el("span", "muted small mono", i.value), i] });
  });
}
function settingsSections() {
  const s = state.settings;
  const set = (key) => (v) => save({ [key]: v });
  const k = keys();
  const sf = state.safety;
  return [
    { id: "appearance", title: "Appearance", groups: [
      { header: "Theme", rows: [
        block(themeStrips()),
        settingsRow({ icon: "contrast", title: "Accent colour", sub: "Buttons, toggles and the status dot", control: accentSwatches() }),
        settingsRow({ icon: "grid2", title: "Interface grid", sub: "A faint grid behind the pages", control: toggle(s.grid, set("grid")) }),
        settingsRow({ icon: "sparkle", title: "Colourful icons", sub: "Give the sidebar icons colour", control: toggle(s.colorful_icons, set("colorful_icons")) }),
      ] },
      { header: "Font", rows: [settingsRow({ icon: "type", title: "App font", sub: "Typeface used everywhere (system fonts only)" }), block(fontTiles())] },
      { header: "Window", rows: windowLookRows() },
      { header: "Background", rows: [
        block(bgTiles()),
        settingsRow({ icon: "contrast", title: "Dim", sub: "Darken the picture behind the cards", control: slider(0, 85, 1, s.dim, (v) => `${v}%`, set("dim"), (v) => liveVar("--dim", "")(v / 100)) }),
        settingsRow({ icon: "wave", title: "Blur", sub: "Soften the picture", control: slider(0, 20, 1, s.blur, (v) => `${v}px`, set("blur"), liveVar("--blur", "px")) }),
        settingsRow({ icon: "layers", title: "Blur and glass", sub: "Frosted cards over the background", control: toggle(s.glass, set("glass")) }),
        settingsRow({ icon: "pause", title: "Pause when unfocused", sub: "Stop a GIF or video background when you're not looking", control: toggle(s.pause_unfocused, set("pause_unfocused")) }),
        settingsRow({ icon: "bot", title: "Logo watermark", sub: "A faint tiled Umabot logo behind the app", control: toggle(s.watermark, set("watermark")) }),
      ] },
      { header: "Motion and sound", rows: [
        settingsRow({ icon: "sparkle", title: "Animations", sub: "Turn UI motion on or off", control: toggle(s.animations, set("animations")), help: reducedMotion() ? "Windows asks for reduced motion, so animations stay off." : "" }),
        settingsRow({ icon: "clock", title: "Animation speed", sub: "Shared timing for transitions", control: slider(0.5, 2, 0.1, s.anim_speed, (v) => `${Number(v).toFixed(1)}×`, set("anim_speed"), liveVar("--anim", "")) }),
        settingsRow({ icon: "wave", title: "Animation style", sub: "How things move", control: segmented([["smooth", "Smooth"], ["snappy", "Snappy"], ["minimal", "Minimal"]], s.anim_style, set("anim_style")) }),
        settingsRow({ icon: "volume", title: "Button sound", sub: "A short sound when you press a button", control: dropdown([["none", "None"], ["click", "Click"], ["soft", "Soft"]], s.button_sound, (v) => { clickSound(v); save({ button_sound: v }); }) }),
        settingsRow({ icon: "flag", title: "Career-end fanfare", sub: "Play a short tune when a career finishes", control: [button("Play", fanfare), toggle(s.fanfare, set("fanfare"))] }),
      ] },
      { header: "Title bar", rows: [
        settingsRow({ icon: "hash", title: "Version in title bar", sub: "Show the Umabot version next to the name", control: toggle(s.show_version, set("show_version")) }),
        settingsRow({ icon: "arrows", title: "Navigation arrows", sub: "Back and forward buttons", control: toggle(s.nav_arrows, set("nav_arrows")) }),
        settingsRow({ icon: "circle", title: "macOS window buttons", sub: "Coloured dots instead of – □ ×", control: toggle(s.mac_buttons, set("mac_buttons")) }),
      ] },
      { header: "Privacy", rows: [
        settingsRow({ icon: "eyeoff", title: "Hide trainer and trainee names", sub: "For screenshots and streaming", control: toggle(s.hide_names, set("hide_names")) }),
      ] },
      { header: "Advanced", rows: [
        ...collapser("colors", "palette", "Colours", "Background, surface, text, border, accent, glow, danger, warning, success", TOKENS.length, colourRows),
        ...collapser("layout", "layers", "Layout", "Spacing between and inside the cards", 1, () => [
          settingsRow({ icon: "grid", title: "Density", sub: "Comfortable or compact spacing", control: segmented([["comfortable", "Comfortable"], ["compact", "Compact"]], s.density, set("density")) }),
        ]),
        settingsRow({ icon: "refresh", title: "Reset all", sub: "Every look setting back to its default", control: button("Reset", resetLook) }),
      ] },
    ] },
    { id: "window", title: "Window", groups: [
      { header: "Window", rows: [
        settingsRow({ icon: "contrast", title: "Window opacity", sub: "See the game through the app", control: slider(40, 100, 1, s.opacity, (v) => `${v}%`, set("opacity")) }),
        settingsRow({ icon: "circle", title: "Solid when focused", sub: "Opaque while you use it", control: toggle(s.solid_when_focused, set("solid_when_focused")) }),
        settingsRow({ icon: "pin", title: "Always on top", sub: "Keep the app above other windows", control: toggle(s.always_on_top, set("always_on_top")) }),
        settingsRow({ icon: "window", title: "Keep over the game's side panel", sub: "While the bot runs: stay on top at the right, never over the area the bot clicks", control: toggle(s.keep_over_side_panel, set("keep_over_side_panel")) }),
        settingsRow({ icon: "monitor", title: "Save window size", sub: "The app remembers where you left it", control: chip("Always on", "green") }),
      ] },
      { header: "Startup", rows: [
        settingsRow({ icon: "power", title: "Start with Windows", sub: "Open Umabot when you sign in (watching only; it never starts the bot)", control: toggle(s.start_with_windows, startWithWindows) }),
        settingsRow({ icon: "link", title: "Desktop shortcut", sub: "Put an Umabot shortcut on the desktop", control: button("Create", async () => { const r = await api.create_shortcut(); toast(r.ok ? "Shortcut created on your desktop." : r.error, !r.ok); }) }),
      ] },
      { header: "App icon", rows: [iconRow()] },
    ] },
    { id: "bot", title: "Bot", groups: botGroups() },
    { id: "safety", title: "Safety", groups: [
      { header: "Live play", rows: [
        settingsRow({ icon: "shield", title: "Live permission", sub: sf.dry_run_setting ? "Dry run only: the bot can watch but never click" : "Live allowed: Go live plays with your mouse", control: [chip(sf.dry_run_setting ? "Dry run only" : "Live allowed", sf.dry_run_setting ? "green" : "yellow"), sf.dry_run_setting ? button("Allow live mode…", allowLive) : button("Keep dry run only", async () => { await api.set_dry_run_permission(false); await refresh(); })] }),
        settingsRow({ icon: "play", title: "This session", sub: sf.live_session ? "The career loop is playing live" : "Each run starts watching until you press Go live", control: [chip(sf.live_session ? "LIVE" : "Dry run", sf.live_session ? "yellow" : "green"), sf.live_session ? button("Switch to dry run", async () => { await api.go_dry(); await refresh(); }) : (() => { const b = button("Go live…", goLive); b.disabled = sf.dry_run_setting || !state.running; return b; })()] }),
      ] },
      { header: "Spending", rows: [
        settingsRow({ icon: "lock", title: "Never spends carats", sub: "Any dialog that would spend carats is cancelled and the bot stops. TP, alarm clocks and items may be used.", control: [el("span", "lock", "Locked on"), toggle(true, () => {}, true)] }),
      ] },
    ] },
    { id: "hotkeys", title: "Hotkeys", groups: [
      { header: "While the bot runs", rows: [
        settingsRow({ icon: "pause", title: "Pause / resume", sub: "Nothing is sent to the game while paused", control: keyChip(k.pause) }),
        settingsRow({ icon: "minus", title: "Stop", sub: "Ends the run", control: keyChip(k.stop) }),
        settingsRow({ icon: "alert", title: "Emergency stop", sub: "Move the mouse into a screen corner", control: chip("Mouse to a corner") }),
      ] },
      { header: "Changing them", rows: [settingsRow({ icon: "keyboard", title: "Set in the bot's config", sub: "config/umabot.yaml › safety.pause_key and stop_key (F1–F12)" })] },
    ] },
    { id: "notifications", title: "Notifications", groups: [
      { header: "In the app", rows: [
        settingsRow({ icon: "bell", title: "Pop-up notices", sub: "Short notices in the corner (errors always show)", control: toggle(s.toast, set("toast")) }),
        settingsRow({ icon: "volume", title: "Sound when the bot stops", sub: "Finished, paused or stuck", control: toggle(s.sound_on_stop, set("sound_on_stop")) }),
        settingsRow({ icon: "flag", title: "Career-end fanfare", sub: "A short tune when a career finishes", control: toggle(s.fanfare, set("fanfare")) }),
      ] },
      { header: "Elsewhere", rows: [
        settingsRow({ icon: "link", title: "Discord webhook", sub: "The bot posts pauses and results to your channel", control: chip("Set in config/umabot.yaml › notify") }),
      ] },
    ] },
    { id: "data", title: "Data", groups: [
      { header: "Files", rows: [
        settingsRow({ icon: "folder", title: "Runs folder", sub: "Logs, saved frames and the run database", control: button("Open", async () => { const r = await api.open_path("runs"); if (!r.ok) toast(r.error, true); }) }),
        settingsRow({ icon: "image", title: "Picture cache", sub: "Trainee pictures downloaded from GameTora", control: button("Clear cache", async () => { const r = await api.clear_pictures(); for (const id of Object.keys(pictures)) delete pictures[id]; toast(`Removed ${r.removed} picture${r.removed === 1 ? "" : "s"}.`); }) }),
        settingsRow({ icon: "refresh", title: "Reset all settings", sub: "Every look setting back to its default (profile, window and Bot settings are kept)", control: button("Reset", resetLook, "danger") }),
      ] },
    ] },
  ];
}
function reducedMotion() { return matchMedia("(prefers-reduced-motion: reduce)").matches; }
function windowLookRows() {
  const s = state.settings;
  const set = (key) => (v) => save({ [key]: v });
  return [
    settingsRow({ icon: "radius", title: "Corner radius", sub: "Roundness of the window and cards", control: slider(0, 20, 1, s.radius, (v) => String(v), set("radius"), liveVar("--radius", "px")) }),
    settingsRow({ icon: "minus", title: "Border thickness", sub: "Outline of the window", control: slider(0, 4, 1, s.border, (v) => String(v), set("border"), liveVar("--border-w", "px")) }),
    settingsRow({ icon: "sparkle", title: "Rainbow border", sub: "Animate the outline through the colours", control: toggle(s.rainbow_border, set("rainbow_border")),
      help: reducedMotion() ? "Windows asks for reduced motion (animation effects are off), so the rainbow stands still." : "" }),
    settingsRow({ icon: "contrast", title: "Window opacity", sub: "See the game through the app", control: slider(40, 100, 1, s.opacity, (v) => `${v}%`, set("opacity")) }),
    settingsRow({ icon: "circle", title: "Solid when focused", sub: "Opaque while you use it", control: toggle(s.solid_when_focused, set("solid_when_focused")) }),
  ];
}
function iconRow() {
  const img = el("img"); img.alt = "Current app icon"; img.src = state.icon_url; img.width = 28; img.height = 28; img.style.borderRadius = "6px";
  return settingsRow({ icon: "image", title: state.settings.icon ? "Your image" : "Default icon", sub: "PNG, JPG or ICO. Used for the window, the taskbar and the desktop shortcut.", control: [img,
    button("Choose image…", async () => { const r = await api.choose_icon(); if (!r.ok && r.error !== "No file chosen") toast(r.error, true); await refresh(); }),
    button("Reset", async () => { await api.reset_icon(); await refresh(); })] });
}
function botGroups() {
  if (!botCache) {
    Promise.resolve(api.bot_settings ? api.bot_settings() : {}).then((b) => { botCache = b || {}; if (nav.page === "bot") renderPage(); }).catch(() => { botCache = {}; });
    return [{ header: "Bot", rows: [settingsRow({ icon: "clock", title: "Loading…" })] }];
  }
  const keysIn = (prefix) => Object.entries(botCache).filter(([key]) => prefix.includes(key));
  const rowFor = ([key, b]) => {
    const isBool = b.type === "bool";
    const onNow = isBool ? b.value === true : b.value === b.on;
    const off = isBool ? false : b.default;
    const sub = isBool ? key : `${key}: ${off} → ${b.on}${!isBool && b.value !== b.on && b.value !== b.default ? ` (now ${b.value})` : ""}`;
    return settingsRow({ icon: BOT_ICONS[key] || "bot", title: b.label, sub, control: toggle(onNow, async (v) => {
      const value = isBool ? v : v ? b.on : off;
      const r = await api.save_bot_settings({ [key]: value });
      botCache = r.settings || null;
      toast(r.applies === "next career" ? "Saved. It applies from the next career." : "Saved. It applies from the next start.");
      renderPage();
    }) });
  };
  if (!Object.keys(botCache).length) return [{ header: "Bot", rows: [settingsRow({ icon: "bot", title: "Bot settings appear in the app", sub: "Open Umabot from its shortcut to change them" })] }];
  return [
    { header: "Speed-ups (off by default)", rows: keysIn(["career.packet_facilities", "career.skip_empty_lessons", "career.skill_visit_points", "nav.reuse_obs_s", "nav.still_s", "nav.poll_s"]).map(rowFor) },
    { header: "Career", rows: keysIn(["career.select_deck", "career.guest_legacy", "career.buy_skills", "career.use_alarm_clocks"]).map(rowFor) },
    { header: "Packets", rows: keysIn(["packets.enabled", "packets.read_state"]).map(rowFor) },
    { header: "Measuring", rows: keysIn(["telemetry.timing"]).map(rowFor) },
  ];
}
const BOT_ICONS = { "career.packet_facilities": "bolt", "career.skip_empty_lessons": "lesson", "career.skill_visit_points": "skill", "nav.reuse_obs_s": "refresh",
  "nav.still_s": "clock", "career.guest_legacy": "users", "packets.enabled": "database", "packets.read_state": "list", "career.buy_skills": "coins", "career.use_alarm_clocks": "bell",
  "telemetry.timing": "clock", "nav.poll_s": "refresh", "career.select_deck": "layers" };

function renderSettings(page) {
  const body = clear($("#settingsBody"));
  const sections = settingsSections();
  const banner = $("#settingsBanner");
  banner.hidden = true;
  if (search) {
    $("#settingsTitle").textContent = `Results for “${search}”`;
    const q = search.toLowerCase();
    let found = 0;
    for (const sec of sections) for (const g of sec.groups) {
      const rows = g.rows.filter((r) => r.classList.contains("srow") && r.textContent.toLowerCase().includes(q));
      if (!rows.length) continue;
      found += rows.length;
      body.append(sectionHeader(`${sec.title} › ${g.header}`), group(rows));
    }
    if (!found) body.appendChild(emptyState("list", "No settings match"));
    return;
  }
  const sec = sections.find((x) => x.id === page) || sections[0];
  $("#settingsTitle").textContent = sec.title;
  if (sec.id === "bot") {
    banner.hidden = false;
    banner.textContent = state.running ? "The bot is running: changes here apply from the next career." : "These write the app's own bot configs (config/app_dry.yaml for Start, config/app_live.yaml for Go live). config/umabot.yaml is never changed.";
  }
  for (const g of sec.groups) { if (!g.rows.length) continue; body.append(sectionHeader(g.header), group(g.rows)); }
}

/* ---------- actions ---------- */
let pageKey = "";
async function refresh(quiet) {
  state = await api.get_state();
  applyTheme();
  renderNotice();
  renderStatus();
  const key = JSON.stringify([state.running, state.safety, state.game.found, state.keys]);
  if (quiet && key === pageKey) return;
  pageKey = key;
  renderSide();
  if (!(nav.screen === "careers" || nav.screen === "roster")) renderPage();
}
async function save(changes) { await api.save_settings(changes); await refresh(); }
async function resetLook() {
  if (!(await confirmDialog("Reset every look setting to its default? Your profile, window placement, icon and Bot settings are kept."))) return;
  await api.reset_look();
  appliedOpacity = null;
  await refresh();
  toast("Look settings reset.");
}
async function startWithWindows(on) {
  if (!api.set_start_with_windows) { toast("Only in the desktop app.", true); await refresh(); return; }
  const r = await api.set_start_with_windows(on);
  if (!r.ok) toast(r.error, true);
  await refresh();
}
async function allowLive() {
  if (await confirmDialog("Allow live mode? The app writes config/app_live.yaml, a copy of your config with live clicks. Each run still starts watching until you press Go live, and carats are never spent.")) {
    await api.set_dry_run_permission(true);
    await refresh();
  }
}
let starting = false;
async function startRun() {
  if (starting) return;
  starting = true;
  try {
    const r = await api.start_run();
    if (r && r.error) toast(r.error, true); else go("run");
  } finally { starting = false; await refresh(); }
}
function confirmDialog(text) {
  $("#confirmText").textContent = text;
  $("#confirmLive").showModal();
  return new Promise((resolve) => { pending = resolve; });
}
async function goLive() {
  if (!state.running) { toast("Start watching first.", true); return; }
  const k = keys();
  if (!(await confirmDialog(`Go live? The bot will use your mouse to play. ${k.pause} pauses, ${k.stop} stops, mouse to a corner is an emergency stop. Carats are never spent.`))) return;
  const r = await api.go_live();
  toast(r.ok ? "Live." : r.message, !r.ok);
  await refresh();
}

async function pollLoop() {
  try {
    const events = await api.poll_events();
    let stopped = false;
    for (const ev of events) {
      appendConsole(ev);
      if (/paused with the pause key/i.test(ev.text)) botPaused = true;
      if (/\bresumed\b/i.test(ev.text)) botPaused = false;
      if (ev.kind === "stopped") { stopped = true; botPaused = false; stoppedAt = Date.now(); stoppedBad = !/exit 0\b/.test(ev.text); }
    }
    if (stopped) { toast("The bot stopped."); await refresh(); }
  } catch (e) { /* the window may be closing */ }
  setTimeout(pollLoop, 250);
}
async function liveLoop() {
  if (!document.hidden && api.live) {
    try {
      live = await api.live();
      const ended = live.last_career ? live.last_career.ended : null;
      if (lastCareerEnded !== undefined && ended && ended !== lastCareerEnded) {
        if (state.settings.fanfare) fanfare();
        toast(`Career finished: ${live.last_career.rank || ""} ${num(live.last_career.rating)}`);
      }
      lastCareerEnded = ended;
      const k = JSON.stringify(live);
      const changed = k !== liveKey;
      liveKey = k;
      if (live.trainee && !rosterByCard[live.trainee] && !rosterRows.length) await fetchRoster();
      renderStatus();
      if (changed && nav.screen === "home" && nav.page === "overview") renderOverview();
      if (state.settings.background === "trainee") applyBackground();
    } catch (e) { /* keep the last snapshot */ }
  }
  setTimeout(liveLoop, 1000);
}

function wire() {
  $("#switcher").addEventListener("click", (e) => { e.stopPropagation(); $("#switcherMenu").hidden ? openSwitcher() : closeSwitcher(); });
  document.addEventListener("click", (e) => {
    if (!$("#switcherMenu").hidden && !e.target.closest("#switcherMenu")) closeSwitcher();
    const b = e.target.closest("button");
    if (b && state && state.settings.button_sound !== "none") clickSound(state.settings.button_sound);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeSwitcher();
    if (e.altKey && e.key === "ArrowLeft") back();
    if (e.altKey && e.key === "ArrowRight") fwd();
  });
  $("#navBack").addEventListener("click", back);
  $("#navFwd").addEventListener("click", fwd);
  $("#btnCollapse").addEventListener("click", () => $("#app").classList.toggle("collapsed"));
  $("#btnMin").addEventListener("click", () => api.window_minimize && api.window_minimize());
  $("#btnMax").addEventListener("click", () => api.window_toggle_maximize && api.window_toggle_maximize());
  $("#btnClose").addEventListener("click", () => api.window_close && api.window_close());
  wireResize();
  $("#sideSearch").addEventListener("input", (e) => { search = e.target.value.trim(); renderSide(); renderPage(); });
  $("#histTrainee").addEventListener("change", loadHistory);
  $("#noticeBtn").addEventListener("click", async () => (state.safety.live_session ? (await api.go_dry(), refresh()) : goLive()));
  $("#confirmYes").addEventListener("click", () => { $("#confirmLive").close(); pending && pending(true); pending = null; });
  $("#confirmNo").addEventListener("click", () => { $("#confirmLive").close(); pending && pending(false); pending = null; });
  $("#confirmLive").addEventListener("cancel", () => { pending && pending(false); pending = null; });
  window.addEventListener("focus", () => { if (state) applyWindow(); const v = $("#bgVideo"); if (v.classList.contains("on") && v.paused) v.play().catch(() => {}); });
  window.addEventListener("blur", () => { if (!state) return; applyWindow(); if (state.settings.pause_unfocused) $("#bgVideo").pause(); });
}

/* Dragging a page edge sizes the window (Python does the Win32 call). One call in flight at a time; the newest
   position wins, so a fast drag never queues up stale sizes. */
function wireResize() {
  for (const h of document.querySelectorAll("#resizers [data-edge]")) {
    h.addEventListener("pointerdown", async (e) => {
      if (e.button !== 0 || !api.window_resize_begin) return;
      e.preventDefault();
      h.setPointerCapture(e.pointerId);
      const edge = h.dataset.edge, x0 = e.screenX, y0 = e.screenY;
      let want = null, busy = false, live = true, ready = false;  // no size is sent before Python has the start
      const send = async () => {
        if (!ready || busy || !want) return;
        busy = true;
        const [dx, dy] = want;
        want = null;
        try { await api.window_resize_to(edge, dx, dy); } finally { busy = false; if (want) send(); }
      };
      const move = (ev) => { if (live) { want = [ev.screenX - x0, ev.screenY - y0]; send(); } };
      const end = () => { live = false; h.removeEventListener("pointermove", move); h.removeEventListener("pointerup", end); h.removeEventListener("pointercancel", end); };
      h.addEventListener("pointermove", move);
      h.addEventListener("pointerup", end);
      h.addEventListener("pointercancel", end);
      if (await api.window_resize_begin()) { ready = true; send(); } else end();
    });
  }
}

function keys() { return (state && state.keys) || { pause: "F8", stop: "F9" }; }

/* ---------- preview stub (a plain browser; never clicks anything) ---------- */
function mockApi() {
  let s = { theme: "Midnight", accent: "#4ade80", background: "none", background_file: null, dim: 45, blur: 2, glass: true, density: "comfortable",
    hide_names: false, sound_on_stop: true, keep_over_side_panel: false, icon: null, active_profile: "maruzensky-mile", window: null, custom_colors: {},
    grid: false, colorful_icons: false, font: "Segoe UI", radius: 8, border: 1, rainbow_border: false, opacity: 100, solid_when_focused: true,
    watermark: false, pause_unfocused: false, animations: true, anim_speed: 1.0, anim_style: "smooth", button_sound: "none", fanfare: true,
    show_version: false, nav_arrows: true, mac_buttons: false, always_on_top: false, start_with_windows: false, toast: true, bot: {} };
  const defaults = { ...s };
  let running = false;
  const KITA = "[Gilded Shrine to Glory] Kitasan Black", MARU = "[Hot☆Summer Night] Maruzensky";
  const t0 = Date.now() / 1000;
  const last = { trainee: MARU, rank: "S", rating: 15830, ended: t0 - 3600 };
  const stats = { speed: 902, stamina: 498, power: 405, guts: 330, wit: 660 }, caps = { speed: 1600, stamina: 1300, power: 1300, guts: 1500, wit: 1300 };
  const activity = [
    { t: t0 - 5, icon: "train", title: "Trained Speed", detail: "+24 Spd +11 Pow · failure 0% · beat Wit by 31" },
    { t: t0 - 30, icon: "lesson", title: "Learned Dance Step Advanced Class", detail: "" },
    { t: t0 - 60, icon: "event", title: "Event: picked choice 2", detail: "" },
    { t: t0 - 120, icon: "race", title: "Raced Satsuki Sho", detail: "" },
    { t: t0 - 200, icon: "skill", title: "Bought Focus, Straightaway Adept", detail: "" },
  ];
  const problems = [{ t: t0 - 4000, reason: "the Lessons screen could not be read: card 2 cost da: read '14' with score 0.88", frame: "runs/x/anomalies/a.png" }];
  const states = [
    { career_id: "c1", mode: "playing", turn: 42, date_text: "Classic Year Late Jun", goal_text: "Japanese Derby", goal_turns_left: 2, energy: 64, mood: 5, stats, caps,
      skill_pts: 412, songs: 9, trainee: KITA, last_decision: { turn: 42, chosen: "train:speed", why: "+24 Spd +11 Pow · failure 0% · beat Wit by 31" },
      activity, problems, last_career: last, minutes_left: 23, rating_estimate: { value: 13950, rank: "S" }, stale: false, play_hours_today: 3.4, cap_hours: 10 },
    { career_id: "c2", mode: "watching", turn: 12, date_text: "Junior Year Early Jul", goal_text: "Make Debut", goal_turns_left: 1, energy: 92, mood: 3,
      stats: { speed: 160, stamina: 120, power: 110, guts: 100, wit: 140 }, caps, skill_pts: 80, songs: 1, trainee: MARU, last_decision: null, activity: [], problems: [],
      last_career: last, minutes_left: null, rating_estimate: { value: 4200, rank: "C" }, stale: false, play_hours_today: 9.1, cap_hours: 10 },
    { career_id: null, mode: "idle", turn: null, date_text: "", goal_text: "", goal_turns_left: null, energy: null, mood: null, stats: {}, caps: {}, skill_pts: null,
      songs: null, trainee: null, last_decision: null, activity: [], problems, last_career: last, minutes_left: null, rating_estimate: null, stale: false, play_hours_today: 10.2, cap_hours: 10 },
  ];
  const bot = { "career.packet_facilities": ["Read the other facilities from the packets", "bool", true, false], "career.skip_empty_lessons": ["Skip a Lessons visit that can't buy anything", "bool", true, false],
    "career.skill_visit_points": ["Skill points that open the skill list", "int", 1000, 600], "nav.reuse_obs_s": ["Reuse a screen read for this long (s)", "float", 1.5, 0],
    "nav.still_s": ["Seconds before a screen counts as still", "float", 0.3, 0.4], "career.guest_legacy": ["Borrow a followed trainer's legacy", "bool", true, false],
    "packets.enabled": ["Record the game's packets", "bool", true, false], "packets.read_state": ["Log the turn state from the packets", "bool", true, false],
    "career.buy_skills": ["Buy skills", "bool", true, true], "career.use_alarm_clocks": ["Use alarm clocks on a failed goal race", "bool", true, true],
    "telemetry.timing": ["Time every step (for the speed report)", "bool", true, false],
    "nav.poll_s": ["Seconds between looks at the screen", "float", 0.05, 0.1],
    "career.select_deck": ["Use each trainee's own deck (named decks in the game)", "bool", true, false] };
  const botSettings = () => Object.fromEntries(Object.entries(bot).map(([k, [label, type, on, def]]) => [k, { label, type, on, default: def, value: k in s.bot ? s.bot[k] : def }]));
  const roster = [
    { card: KITA, card_id: 106801, chara_id: 1068, name: "Kitasan Black", outfit: "[Gilded Shrine to Glory]", distance: "Long", style: "Front", surface: "Turf", best_rank: "S+", best_rating: 16596, careers: 24 },
    { card: MARU, card_id: 100402, chara_id: 1004, name: "Maruzensky", outfit: "[Hot☆Summer Night]", distance: "Mile", style: "Front", surface: "Turf", best_rank: "S+", best_rating: 17366, careers: 3 },
    { card: "[El☆Número 1] El Condor Pasa", card_id: 101401, chara_id: 1014, name: "El Condor Pasa", outfit: "[El☆Número 1]", distance: "Mile", style: "Pace", surface: "Turf", best_rank: "S+", best_rating: 16235, careers: 2 },
    { card: "[Red Strife] Gold Ship", card_id: 100701, chara_id: 1007, name: "Gold Ship", outfit: "[Red Strife]", distance: "Long", style: "End", surface: "Turf", best_rank: null, best_rating: null, careers: 0 },
  ];
  const hist = [
    { career_id: "a", ended: t0 - 3600, started: t0 - 7000, trainee: MARU, scenario: "grand_concert", rank: "S", rating: 15830, stats, skills: 14, songs: 18, minutes: 57.9, result: "complete" },
    { career_id: "b", ended: t0 - 90000, started: t0 - 95000, trainee: KITA, scenario: "grand_concert", rank: "S+", rating: 16596, stats, skills: 16, songs: 17, minutes: 84.2, result: "complete" },
    { career_id: "c", ended: t0 - 190000, started: t0 - 195000, trainee: KITA, scenario: "grand_concert", rank: null, rating: null, stats: {}, skills: 3, songs: 4, minutes: 20.1, result: "unfinished" },
  ];
  return {
    get_state: async () => ({ settings: { ...s, custom_colors: { ...s.custom_colors }, bot: { ...s.bot } }, background_url: null, icon_url: "icon.ico", running, version: "0.2.0",
      keys: { pause: "F8", stop: "F9" },
      profile: { name: "Maruzensky · Mile", trainee_name: MARU, scenario: "Our Grand Concert", distance: "Mile", style: "Front Runner", surface: "Turf" },
      game: { found: true, width: 1920, height: 1080, fullscreen: true }, safety: { dry_run_setting: true, live_session: false },
      changelog: [{ version: "0.2.0", date: "2026-11-18", items: ["A new look in the style of Real", "The Overview is a live Dashboard"] }, { version: "0.1.0", date: "2026-11-12", items: ["First app"] }] }),
    live: async () => states[Math.floor(Date.now() / 10000) % 3],
    roster: async () => roster, picture: async () => null,
    build_trainees: async () => [{ id: 106801, label: KITA }, { id: 100402, label: MARU }, { id: 101401, label: "[El☆Número 1] El Condor Pasa" }],
    build_page: async (card) => ({ card, build: null, sparks: ["turf", "dirt", "sprint", "mile", "medium", "long", "front", "pace", "late", "end"], store_age_h: 30, rows: [], error: null }),
    build_candidates: async (card, sparks) => ({ error: null, rows: [
      { key: "guest:9:1", name: "Kitasan Black", own: false, stars: Object.fromEntries(sparks.map((x) => [x, "3+3+3"])), rank_score: 18306, chosen: true },
      { key: "own:1", name: "Haru Urara", own: true, stars: Object.fromEntries(sparks.map((x) => [x, "2+1+0"])), rank_score: 9000, chosen: true },
      { key: "own:2", name: "Special Week", own: true, stars: Object.fromEntries(sparks.map((x) => [x, "1+0+0"])), rank_score: 8000, chosen: false }] }),
    save_build: async () => ({ ok: true }), clear_build: async () => ({ ok: true }), bot_settings: async () => botSettings(),
    save_bot_settings: async (c) => { s.bot = { ...s.bot, ...c }; return { ok: true, applies: running ? "next career" : "now", settings: botSettings() }; },
    poll_events: async () => [], start_run: async () => ({ running: (running = true) }), stop_run: async () => ({ running: (running = false) }),
    save_settings: async (c) => (s = { ...s, ...c }), reset_look: async () => { s = { ...defaults, bot: s.bot }; return { ok: true }; },
    choose_background: async () => ({ ok: false, error: "Preview mode" }), choose_icon: async () => ({ ok: false, error: "Preview mode" }), reset_icon: async () => ({ ok: true }),
    go_live: async () => ({ ok: false, message: "Preview mode" }), go_dry: async () => ({}), set_dry_run_permission: async () => ({}),
    create_shortcut: async () => ({ ok: false, error: "Preview mode" }), open_path: async () => ({ ok: false, error: "Preview mode" }), clear_pictures: async () => ({ ok: true, removed: 0 }),
    history: async () => hist,
    rating_trend: async () => ({ points: [{ n: 1, rating: 16596, mean: 16596, rank: "S+", trainee: KITA }, { n: 2, rating: 15830, mean: 16213, rank: "S", trainee: MARU }], bands: { S: 14500, "S+": 15900 },
      summary: [{ trainee: KITA, mean: 16596, best: 16596, careers: 1, s_rate: 1 }, { trainee: MARU, mean: 15830, best: 15830, careers: 1, s_rate: 1 }], trainees: [KITA, MARU] }),
  };
}

async function boot() {
  api = window.pywebview && window.pywebview.api ? window.pywebview.api : mockApi();
  wire();
  await fetchRoster();
  await refresh();
  go("home", "overview");
  pollLoop();
  liveLoop();
  setInterval(() => { if (!document.hidden) refresh(true).catch(() => {}); }, 2000);
}

let booted = false;
window.addEventListener("pywebviewready", () => {
  if (!booted) { booted = true; boot(); return; }
  if (window.pywebview && window.pywebview.api && api !== window.pywebview.api) { api = window.pywebview.api; refresh(); }  // booted on the preview stub; switch to the real bot
});
// Plain-browser preview only: the desktop app always has window.pywebview, even before its API is ready.
window.addEventListener("load", () => setTimeout(() => { if (!booted && !window.pywebview) { booted = true; boot(); } }, 1500));
