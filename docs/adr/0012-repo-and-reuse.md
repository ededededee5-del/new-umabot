# ADR 0012: Repository layout and reuse of the first build

- Status: proposed
- Context: The owner chose to restart from the master prompt. The first build (tagged `pre-restart`) has working,
  live-verified parts: carat guard, game window lookup, capture, safe SendInput, F8/F9 hotkeys, templates and full-screen
  fixtures, the RapidOCR wrapper, the master.mdb roster export, and the desktop app.
- Decision: Work on a `restart` branch in the same repository, in the prompt's layout (§5: `core/`, `device/`,
  `perception/`, `navigation/`, `policy/`, `sim/`, `meta/`, `data/`, `supervisor/`, `telemetry/`, `ui/` = the desktop
  app, `cli/`). A first-build part moves in only when it fits the new interfaces and comes with its tests; the rest is
  rewritten. Old modules are deleted from the branch once replaced. `master` keeps the first build until the restart
  reaches its M2 (perception v1) and replaces it.
- Consequences: The desktop app keeps working throughout; it is rewired to the new core as each milestone lands
  (ADR 0003).
