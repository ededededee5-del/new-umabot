/* Umabot app front end. Talks to Python through window.pywebview.api (AppApi). */
"use strict";
window.__errs = [];
window.addEventListener("error", (e) => window.__errs.push(String(e.message)));
window.addEventListener("unhandledrejection", (e) => window.__errs.push("promise: " + String(e.reason && (e.reason.message || e.reason))));

const $ = (sel) => document.querySelector(sel);

const THEMES = { Midnight: "11,11,12", Graphite: "24,24,28", Navy: "14,20,40", Forest: "12,26,20" };
const ACCENTS = [["Mint", "#4ade80"], ["Sky", "#60a5fa"], ["Pink", "#f472b6"], ["Amber", "#fbbf24"], ["Violet", "#a78bfa"], ["White", "#e4e4e7"]];
const SIDE = {
  home: { title: "Home", items: [["overview", "Overview"], ["updates", "Update log"]] },
  run: { title: "Run", items: [["live", "Live", true], ["turns", "Turn log (soon)"], ["seen", "Screens seen (soon)"]] },
  settings: { title: "Settings", items: [["appearance", "Appearance"], ["safety", "Safety & spending"], ["hotkeys", "Hotkeys"], ["bot", "Bot behaviour (soon)"], ["notify", "Notifications (soon)"]] },
  history: { title: "History", items: [] },
  roster: { title: "Roster", items: [] },
};

let api = null;
let state = null;
let screen = "home";
let settingsPage = "appearance";
let pending = null;
let consoleLines = 0;

/* ---------- API ---------- */
function mockApi() {
  // Used only when the page is opened in a plain browser (design preview). Never clicks anything.
  let s = { theme: "Midnight", accent: "#4ade80", background: "none", background_file: null, dim: 45, blur: 2, glass: true,
    density: "comfortable", hide_names: false, sound_on_stop: true, keep_over_side_panel: false, icon: null };
  let running = false;
  return {
    get_state: async () => ({ settings: { ...s }, background_url: null, icon_url: "icon.ico", running, version: "0.1.0",
      profile: { name: "Maruzensky · Mile", trainee_name: "[Hot☆Summer Night] Maruzensky", scenario: "Our Grand Concert", distance: "Mile", style: "Front Runner", surface: "Turf" },
      game: { found: true, width: 1920, height: 1080, fullscreen: true }, safety: { dry_run_setting: true, live_session: false },
      changelog: [{ version: "0.1.0", date: "preview", items: ["Opened outside the app: preview mode"] }] }),
    poll_events: async () => [], start_run: async () => ({ running: (running = true) }), stop_run: async () => ({ running: (running = false) }),
    save_settings: async (c) => (s = { ...s, ...c }), choose_background: async () => ({ ok: false, error: "Preview mode" }),
    choose_icon: async () => ({ ok: false, error: "Preview mode" }), reset_icon: async () => ({ ok: true }),
    go_live: async () => ({ ok: false, message: "Preview mode" }), go_dry: async () => ({}), set_dry_run_permission: async () => ({}),
    create_shortcut: async () => ({ ok: false, error: "Preview mode" }),
    history: async () => [], rating_trend: async () => ({ points: [], bands: { S: 14500, "S+": 15900 }, summary: [], trainees: [] }),
  };
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("on");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("on"), 2600);
}

/* ---------- theme ---------- */
function applyTheme() {
  const s = state.settings;
  const rgb = THEMES[s.theme] || THEMES.Midnight;
  const hasBg = s.background !== "none" && !!state.background_url;
  const see = hasBg && s.glass;
  const a = (alpha) => `rgba(${rgb},${alpha})`;
  const root = document.documentElement.style;
  root.setProperty("--bg", `rgb(${rgb})`);
  root.setProperty("--side", see ? a(0.55) : a(1));
  root.setProperty("--bar", see ? a(0.35) : "transparent");
  root.setProperty("--panel", see ? a(0.6) : "rgba(255,255,255,0.03)");
  root.setProperty("--accent", s.accent);
  root.setProperty("--pad", s.density === "compact" ? "12px" : "20px");
  root.setProperty("--dim", String(s.dim / 100));
  root.setProperty("--blur", `${s.blur}px`);
  $("#app").classList.toggle("glass", see);

  const img = $("#bgImg");
  const vid = $("#bgVideo");
  $("#bg").classList.toggle("on", hasBg);
  const isVideo = hasBg && /\.(mp4|webm)$/i.test(state.background_url);
  img.classList.toggle("on", hasBg && !isVideo);
  vid.classList.toggle("on", isVideo);
  if (hasBg && !isVideo && img.getAttribute("src") !== state.background_url) img.src = state.background_url;
  if (isVideo && vid.getAttribute("src") !== state.background_url) { vid.src = state.background_url; vid.play().catch(() => {}); }
  if (!isVideo && !vid.paused) vid.pause();
}

/* ---------- navigation ---------- */
function show(tab) {
  screen = tab;
  document.querySelectorAll(".tab").forEach((b) => b.setAttribute("aria-current", b.dataset.tab === tab ? "page" : "false"));
  const target = tab === "roster" ? "soon" : tab;
  document.querySelectorAll(".screen").forEach((sec) => sec.classList.toggle("on", sec.id === `screen-${target}`));
  if (target === "soon") $("#soonTitle").textContent = `${SIDE[tab].title}: coming soon`;
  if (tab === "history") loadHistory();
  renderSide();
}

function renderSide() {
  const side = SIDE[screen];
  $("#sideTitle").textContent = side.title;
  const nav = $("#sideNav");
  nav.textContent = "";
  for (const [id, label, dot] of side.items) {
    const b = document.createElement("button");
    const current = (screen === "settings" && id === settingsPage) || (screen !== "settings" && side.items[0][0] === id);
    b.setAttribute("aria-current", current ? "true" : "false");
    if (dot) { const d = document.createElement("span"); d.className = "dot"; b.appendChild(d); }
    const l = document.createElement("span"); l.className = "label"; l.textContent = label; b.appendChild(l);
    b.disabled = label.endsWith("(soon)");
    b.addEventListener("click", () => {
      if (screen === "settings") { settingsPage = id; renderSettingsPage(); renderSide(); }
      else if (id === "updates") $("#whatsNew").scrollIntoView({ behavior: "smooth" });
    });
    nav.appendChild(b);
  }
  const k = keys();
  $("#sideFooter").textContent = screen === "run" ? `${k.pause} pause · ${k.stop} stop · mouse to a corner = emergency stop` : `Umabot ${state ? state.version : ""}`;
}

function renderSettingsPage() {
  for (const p of ["appearance", "safety", "hotkeys"]) $(`#set-${p}`).classList.toggle("on", p === settingsPage);
}

/* ---------- screens ---------- */
function kv(label, value, sub, right, cls) {
  const d = document.createElement("div");
  if (right) d.className = "right";
  const l = document.createElement("span"); l.className = "label"; l.textContent = label;
  const v = document.createElement("span"); v.className = `value ${cls || ""}`; v.textContent = value;
  d.append(l, v);
  if (sub) { const s = document.createElement("span"); s.className = "sub"; s.textContent = sub; d.appendChild(s); }
  return d;
}

function renderHome() {
  const g = state.game;
  const p = state.profile;
  const grid = $("#statusGrid");
  grid.textContent = "";
  grid.append(
    kv("Game", "Umamusume · Steam Global", g.found ? `${g.width} × ${g.height}${g.fullscreen ? " full-screen" : " window"}` : "Not running"),
    kv("Status", g.found ? "Connected" : "Game not found", g.found ? "Window found, capture OK" : "Start the game", true, g.found ? "ok" : "warn"),
    kv("Trainee", p ? p.trainee_name : "No profile yet", p ? [p.distance, p.style, p.surface].filter(Boolean).join(" · ") : ""),
    kv("Scenario", p ? p.scenario : "—", "", true),
    kv("Bot version", `umabot-${state.version}`, "", false, "mono"),
    kv("Safety", state.safety.live_session ? "LIVE" : "Dry run", "Carat guard on", true, state.safety.live_session ? "warn" : "ok"),
  );
  $("#btnStart").textContent = state.running ? "Watching… (open Live run)" : "Start watching";
  const wn = $("#whatsNew");
  wn.textContent = "";
  for (const entry of state.changelog.slice(0, 2)) {
    const h = document.createElement("div"); h.className = "row gap";
    const v = document.createElement("strong"); v.textContent = `v${entry.version}`;
    const d = document.createElement("span"); d.className = "muted small"; d.textContent = entry.date;
    h.append(v, d);
    const ul = document.createElement("ul"); ul.className = "muted";
    for (const it of entry.items) { const li = document.createElement("li"); li.textContent = it; ul.appendChild(li); }
    wn.append(h, ul);
  }
}

function renderRun() {
  const p = state.profile;
  $("#runTitle").textContent = p ? `${state.settings.hide_names ? "Trainee" : p.trainee_name.replace(/^\[.*?\]\s*/, "")} · ${p.scenario}` : "Live run";
  $("#runSub").textContent = state.running ? "Watching the game. The bot logs the screen it sees every second." : "Not running.";
  $("#btnRunStart").disabled = state.running;
  $("#btnRunStop").disabled = !state.running;
  $("#runState").textContent = state.running ? (state.safety.live_session ? "LIVE · 1 frame/s" : "Watching · 1 frame/s") : "Idle";
  for (const [id, title] of [["#statsCard", "Stats"], ["#decisionCard", "Decision"]]) {
    const c = $(id);
    if (!c.dataset.done) {
      const h = document.createElement("h3"); h.textContent = title;
      const t = document.createElement("p"); t.className = "placeholder"; t.textContent = "Appears when the bot plays (milestone 2).";
      c.append(h, t); c.dataset.done = "1";
    }
  }
}

function renderSettings() {
  const s = state.settings;
  const themeRow = $("#themeRow");
  themeRow.textContent = "";
  for (const [name, rgb] of Object.entries(THEMES)) {
    const b = document.createElement("button");
    b.textContent = name; b.style.background = `rgb(${rgb})`;
    b.setAttribute("aria-pressed", String(s.theme === name));
    b.addEventListener("click", () => save({ theme: name }));
    themeRow.appendChild(b);
  }
  const accentRow = $("#accentRow");
  accentRow.textContent = "";
  for (const [name, hex] of ACCENTS) {
    const b = document.createElement("button");
    b.className = "swatch"; b.style.background = hex; b.setAttribute("aria-label", name);
    b.setAttribute("aria-pressed", String(s.accent.toLowerCase() === hex));
    b.addEventListener("click", () => save({ accent: hex }));
    accentRow.appendChild(b);
  }
  $("#customAccent").value = s.accent;
  segmented("#bgModes", [["none", "None"], ["picture", "Picture"], ["gif", "GIF"]], s.background, (v) => save({ background: v }));
  $("#bgControls").style.display = s.background === "none" ? "none" : "flex";
  $("#bgHint").textContent = state.background_url ? "Using your file." : (s.background === "gif" ? "GIF, WebP, MP4 or WebM loop." : "PNG, JPG or WebP.");
  $("#dimRange").value = s.dim; $("#dimVal").textContent = `${s.dim}%`;
  $("#blurRange").value = s.blur; $("#blurVal").textContent = `${s.blur}px`;
  $("#glassToggle").checked = s.glass;
  segmented("#densityRow", [["comfortable", "Comfortable"], ["compact", "Compact"]], s.density, (v) => save({ density: v }));
  $("#hideNames").checked = s.hide_names;
  $("#soundStop").checked = s.sound_on_stop;
  $("#keepSide").checked = s.keep_over_side_panel;
  $("#iconLabel").textContent = s.icon ? "Your image" : "Default icon";
  const iconSrc = state.icon_url;  // carries ?v=<file time> for a custom icon
  if ($("#iconPreview").getAttribute("src") !== iconSrc) $("#iconPreview").src = iconSrc;
  $("#dryRunState").textContent = state.safety.dry_run_setting ? "Dry run only" : "Live allowed";
  $("#dryRunState").className = `value ${state.safety.dry_run_setting ? "ok" : "warn"}`;
  $("#liveState").textContent = state.safety.live_session ? "LIVE" : "Dry run";
  $("#liveState").className = `value ${state.safety.live_session ? "warn" : "ok"}`;
}

function segmented(sel, options, current, onPick) {
  const box = $(sel);
  box.textContent = "";
  for (const [value, label] of options) {
    const b = document.createElement("button");
    b.textContent = label; b.setAttribute("aria-pressed", String(value === current));
    b.addEventListener("click", () => onPick(value));
    box.appendChild(b);
  }
}

function renderNotice() {
  const live = state.safety.live_session;
  $("#notice").classList.toggle("live", live);
  const k = keys();
  $("#noticeText").textContent = live ? `LIVE. The bot is using your mouse. ${k.pause} pauses, ${k.stop} stops.` : "Dry run is on. The bot watches and decides but never clicks.";
  $("#keyPause").textContent = k.pause;
  $("#keyStop").textContent = k.stop;
  $("#noticeBtn").textContent = live ? "Switch to dry run" : "Go live…";
}

function renderAll() {
  applyTheme();
  renderHome();
  renderRun();
  renderSettings();
  renderSettingsPage();
  renderNotice();
  renderSide();
}

/* ---------- actions ---------- */
async function refresh() { state = await api.get_state(); renderAll(); }
async function save(changes) { await api.save_settings(changes); await refresh(); }

function appendConsole(ev) {
  const box = $("#console");
  const line = document.createElement("div");
  const t = document.createElement("span"); t.className = "t";
  t.textContent = new Date(ev.t * 1000).toLocaleTimeString([], { hour12: false });
  const msg = document.createElement("span");
  msg.textContent = ev.kind === "screen" ? `screen: ${ev.text}` : ev.kind === "stopped" ? `stopped: ${ev.text}` : ev.text;
  msg.className = ev.kind === "screen" ? "screen-line" : ev.kind === "stopped" ? "stop" : ev.kind === "error" ? "error" : "";
  line.append(t, msg);
  box.appendChild(line);
  if (++consoleLines > 500) { box.firstChild.remove(); consoleLines--; }
  box.scrollTop = box.scrollHeight;
}

async function pollLoop() {
  try {
    const events = await api.poll_events();
    let stopped = false;
    for (const ev of events) { appendConsole(ev); if (ev.kind === "stopped") stopped = true; }
    if (stopped) { toast("The bot stopped."); await refresh(); }
  } catch (e) { /* the window may be closing */ }
  setTimeout(pollLoop, 250);
}

function confirmDialog(text) {
  $("#confirmText").textContent = text;
  $("#confirmLive").showModal();
  return new Promise((resolve) => { pending = resolve; });
}

async function goLive() {
  if (!state.running) { toast("Start a run first."); return; }
  const k = keys();
  if (!(await confirmDialog(`Go live? The bot will use your mouse to play. ${k.pause} pauses, ${k.stop} stops, mouse to a corner is an emergency stop.`))) return;
  const r = await api.go_live();
  toast(r.ok ? "Live." : r.message);
  await refresh();
}

function wire() {
  document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
  $("#btnCollapse").addEventListener("click", () => $("#app").classList.toggle("collapsed"));
  $("#btnMin").addEventListener("click", () => api.window_minimize && api.window_minimize());
  $("#btnMax").addEventListener("click", () => api.window_toggle_maximize && api.window_toggle_maximize());
  $("#btnClose").addEventListener("click", () => api.window_close && api.window_close());
  let starting = false;
  const start = async () => {
    if (starting) return;
    starting = true;
    $("#btnStart").disabled = $("#btnRunStart").disabled = true;
    try { await api.start_run(); show("run"); } finally { starting = false; await refresh(); }
  };
  $("#btnStart").addEventListener("click", () => (state.running ? show("run") : start()));
  $("#btnRunStart").addEventListener("click", start);
  $("#btnRunStop").addEventListener("click", async () => { await api.stop_run(); });
  $("#customAccent").addEventListener("change", (e) => save({ accent: e.target.value }));
  $("#btnChooseBg").addEventListener("click", async () => {
    const r = await api.choose_background(state.settings.background === "gif" ? "gif" : "picture");
    if (!r.ok && r.error !== "No file chosen") toast(r.error);
    await refresh();
  });
  $("#dimRange").addEventListener("input", (e) => { $("#dimVal").textContent = `${e.target.value}%`; document.documentElement.style.setProperty("--dim", String(e.target.value / 100)); });
  $("#dimRange").addEventListener("change", (e) => save({ dim: Number(e.target.value) }));
  $("#blurRange").addEventListener("input", (e) => { $("#blurVal").textContent = `${e.target.value}px`; document.documentElement.style.setProperty("--blur", `${e.target.value}px`); });
  $("#blurRange").addEventListener("change", (e) => save({ blur: Number(e.target.value) }));
  $("#glassToggle").addEventListener("change", (e) => save({ glass: e.target.checked }));
  $("#hideNames").addEventListener("change", (e) => save({ hide_names: e.target.checked }));
  $("#soundStop").addEventListener("change", (e) => save({ sound_on_stop: e.target.checked }));
  $("#keepSide").addEventListener("change", (e) => save({ keep_over_side_panel: e.target.checked }));
  $("#btnIcon").addEventListener("click", async () => { const r = await api.choose_icon(); if (!r.ok && r.error !== "No file chosen") toast(r.error); await refresh(); });
  $("#btnIconReset").addEventListener("click", async () => { await api.reset_icon(); await refresh(); });
  $("#btnShortcut").addEventListener("click", async () => { const r = await api.create_shortcut(); toast(r.ok ? "Shortcut created on your desktop." : r.error); });
  $("#btnAllowLive").addEventListener("click", async () => {
    if (await confirmDialog("Allow live mode? This sets dry_run = false in config/settings.toml. Each run still starts in dry run until you press Go live.")) {
      await api.set_dry_run_permission(true); await refresh();
    }
  });
  $("#btnForbidLive").addEventListener("click", async () => { await api.set_dry_run_permission(false); await refresh(); });
  $("#btnGoLive").addEventListener("click", goLive);
  $("#btnGoDry").addEventListener("click", async () => { await api.go_dry(); await refresh(); });
  $("#noticeBtn").addEventListener("click", async () => (state.safety.live_session ? (await api.go_dry(), refresh()) : goLive()));
  $("#confirmYes").addEventListener("click", () => { $("#confirmLive").close(); pending && pending(true); pending = null; });
  $("#histTrainee").addEventListener("change", loadHistory);
  $("#confirmNo").addEventListener("click", () => { $("#confirmLive").close(); pending && pending(false); pending = null; });
  $("#confirmLive").addEventListener("cancel", () => { pending && pending(false); pending = null; });
}

/* ---------- history ---------- */
const HIST_COLS = [["ended", "Date"], ["trainee", "Trainee"], ["scenario", "Scenario"], ["rank", "Rank"], ["rating", "Rating"],
  ["stats", "Stats"], ["skills", "Skills"], ["minutes", "Min"], ["result", "Result"]];
let histRows = [];
let histSort = { key: "ended", dir: -1 };

function histValue(r, key) { return key === "stats" ? Object.values(r.stats || {}).reduce((a, b) => a + b, 0) : r[key]; }

function svgEl(name, attrs, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  return e;
}

function drawTrend(trend) {
  const svg = $("#trendChart");
  svg.textContent = "";
  const pts = trend.points || [];
  const W = 720, H = 260, L = 48, R = 40, T = 12, B = 24;
  if (!pts.length) { svg.appendChild(svgEl("text", { x: W / 2, y: H / 2, "text-anchor": "middle" }, "No rated careers yet")); return; }
  const bands = Object.entries(trend.bands || {});
  const vals = pts.map((p) => p.rating).concat(bands.map(([, v]) => v));
  const lo = Math.floor(Math.min(...vals) / 1000) * 1000 - 500, hi = Math.ceil(Math.max(...vals) / 1000) * 1000 + 500;
  const x = (n) => L + (pts.length === 1 ? (W - L - R) / 2 : ((n - 1) / (pts.length - 1)) * (W - L - R));
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  for (let v = Math.ceil(lo / 2000) * 2000; v <= hi; v += 2000) {
    svg.append(svgEl("line", { class: "grid", x1: L, x2: W - R, y1: y(v), y2: y(v) }), svgEl("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, v));
  }
  for (const [name, v] of bands) {
    svg.append(svgEl("line", { class: "band", x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: name === "S" ? "#fbbf24" : "#a78bfa" }),
      svgEl("text", { x: W - R + 4, y: y(v) + 4 }, name));
  }
  svg.appendChild(svgEl("polyline", { class: "mean", points: pts.map((p) => `${x(p.n)},${y(p.mean)}`).join(" ") }));
  for (const p of pts) {
    const c = svgEl("circle", { class: "dot" + (p.rating >= (trend.bands.S || Infinity) ? " s" : ""), cx: x(p.n), cy: y(p.rating), r: 4 });
    c.appendChild(svgEl("title", {}, `#${p.n} ${p.rank || ""} ${p.rating}${p.trainee ? " · " + p.trainee : ""}`));
    svg.appendChild(c);
  }
  svg.appendChild(svgEl("text", { x: L, y: H - 6 }, "1"));
  svg.appendChild(svgEl("text", { x: W - R, y: H - 6, "text-anchor": "end" }, String(pts.length)));
}

function renderHistoryTable() {
  const head = $("#histTable thead");
  head.textContent = "";
  const tr = document.createElement("tr");
  for (const [key, label] of HIST_COLS) {
    const th = document.createElement("th");
    th.textContent = label + (histSort.key === key ? (histSort.dir > 0 ? " ▲" : " ▼") : "");
    if (histSort.key === key) th.setAttribute("aria-sort", histSort.dir > 0 ? "ascending" : "descending");
    th.addEventListener("click", () => { histSort = { key, dir: histSort.key === key ? -histSort.dir : 1 }; renderHistoryTable(); });
    tr.appendChild(th);
  }
  head.appendChild(tr);
  const filter = $("#histTrainee").value;
  const rows = histRows.filter((r) => !filter || r.trainee === filter);
  // missing values (unread) always sort last
  rows.sort((a, b) => {
    const va = histValue(a, histSort.key), vb = histValue(b, histSort.key);
    if (va == null || vb == null) return (va == null) - (vb == null);
    return (va < vb ? -1 : va > vb ? 1 : 0) * histSort.dir;
  });
  const body = $("#histTable tbody");
  body.textContent = "";
  for (const r of rows) {
    const row = document.createElement("tr");
    const cells = [new Date(r.ended * 1000).toLocaleString([], { dateStyle: "short", timeStyle: "short" }), r.trainee || "—", r.scenario || "—",
      r.rank || "—", r.rating == null ? "—" : r.rating, Object.keys(r.stats || {}).length ? Object.values(r.stats).join("/") : "—", r.skills, r.minutes, r.result];
    cells.forEach((c, i) => {
      const td = document.createElement("td");
      td.textContent = c;
      if (["rating", "skills", "minutes"].includes(HIST_COLS[i][0])) td.className = "num";
      if (HIST_COLS[i][0] === "result") td.className = c === "complete" ? "ok" : "warn";
      row.appendChild(td);
    });
    body.appendChild(row);
  }
  $("#histEmpty").textContent = rows.length ? "" : "No finished careers yet.";
}

async function loadHistory() {
  let rows = [], trend = { points: [], bands: {}, summary: [], trainees: [] };
  try {
    const sel = $("#histTrainee");
    histRows = rows = await api.history();
    const names = [...new Set(rows.map((r) => r.trainee).filter(Boolean))].sort();
    const keep = names.includes(sel.value) ? sel.value : "";
    sel.textContent = "";
    for (const n of [""].concat(names)) { const o = document.createElement("option"); o.value = n; o.textContent = n || "All trainees"; sel.appendChild(o); }
    sel.value = keep;
    trend = await api.rating_trend(keep || null);
  } catch (e) { toast("Could not read the history"); }
  $("#histSub").textContent = `${rows.length} finished career${rows.length === 1 ? "" : "s"}`;
  drawTrend(trend);
  const grid = $("#histSummary");
  grid.textContent = "";
  for (const s of trend.summary || []) grid.appendChild(kv(s.trainee, `mean ${s.mean} · best ${s.best}`, `${s.careers} careers · S rate ${Math.round(s.s_rate * 100)}%`));
  renderHistoryTable();
}

function keys() { return (state && state.keys) || { pause: "F8", stop: "F9" }; }

async function boot() {
  api = window.pywebview && window.pywebview.api ? window.pywebview.api : mockApi();
  wire();
  await refresh();
  show("home");
  pollLoop();
  setInterval(() => { if (!document.hidden) refresh(); }, 2000);
}

let booted = false;
window.addEventListener("pywebviewready", () => {
  if (!booted) { booted = true; boot(); return; }
  if (window.pywebview && window.pywebview.api && api !== window.pywebview.api) { api = window.pywebview.api; refresh(); }  // booted on the preview stub; switch to the real bot
});
// Plain-browser preview only: the desktop app always has window.pywebview, even before its API is ready.
window.addEventListener("load", () => setTimeout(() => { if (!booted && !window.pywebview) { booted = true; boot(); } }, 1500));
