# ADR 0012: Repository layout and reuse of the first build

- Status: proposed
- Context: The owner chose to restart from the master prompt. The first build (tagged `pre-restart`) has working,
  live-verified parts: carat guard, game window lookup, capture, safe SendInput, F8/F9 hotkeys, templates and full-screen
  fixtures, the RapidOCR wrapper, the master.mdb roster export, and the desktop app.
- Decision: Work on a `restart` branch in the same repository, in the prompt's layout (§5: `core/`, `device/`,
  `perception/`, `navigation/`, `policy/`, `sim/`, `meta/`, `data/`, `supervisor/`, `telemetry/`, `ui/` = the desktop
  app, `cli/`). A first-build part moves in only when it fits the new interfaces and comes with its tests; the rest is
  rewritten. Old modules are deleted from the branch once replaced. `master` keeps the first build (and the working app)
  until M10 ports the app to the new core; then `restart` replaces it on `master`.
- Consequences: The desktop app on `master` keeps working with the first build; it is ported to the new core in M10
  (ADR 0003).
