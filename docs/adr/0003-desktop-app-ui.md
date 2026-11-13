# ADR 0003: The Umabot desktop app is the UI

- Status: accepted (owner, 2026-11-12)
- Context: Prompt §12 asks for a FastAPI + websocket backend with a React/Svelte dashboard on 127.0.0.1. The owner has
  an approved desktop app (pywebview 6 + WebView2, `umabot/app/`, built and reviewed 2026-11-12) and asked that
  everything be ported into it when the work is done.
- Decision: The pywebview app stays the UI. It talks to the bot through a Python `js_api` bridge and an event queue
  (no network port other than pywebview's own 127.0.0.1 page server). The prompt's dashboard features (live frame with
  detection overlays, state, per-option utility terms, run history, rating trends, CM results, pause/resume/kill) are
  ported into its screens in M10, once, as the owner asked; until then the restart runs from the CLI and the app on
  `master` keeps working with the first build. The bot core never imports UI code, so it runs headless as well.
- Consequences: No FastAPI/React build chain. Discord notifications (prompt §12) are a separate, opt-in module.
