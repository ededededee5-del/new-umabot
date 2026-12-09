# ADR 0008: Navigation layer

- Status: accepted in practice (built in M3 from 2026-11-13, `f76f22f` screen graph model, `1bf9315` the graph for
  every Career screen; every live career since runs on it). Recorded 2026-12-07 (master prompt H8): the code is
  `umabot/navigation/` (graph, navigator, Actor with the carat guard, dialog registry) and `config/graph.yaml` +
  `config/dialogs.yaml`; no maafw dependency. Not done yet: the MaaDebugger-style overlay (M10 report) and the M3 live
  verification of about 10 dialogs ([M3 report](../milestones/r-m3-report.md)).
- Context: Prompt §4 asks whether to adopt MaaFramework or replicate its pipeline model. Facts (blueprint report 04):
  maafw 5.16.0 (36.7 MB wheel, LGPL-3.0); its OCR and template matching duplicate what we have; no OpenVINO; per-turn
  Python decisions would run as callbacks inside it; MAA-Pretty-Derby is an empty starter template.
- Decision: Replicate the model in Python. A screen graph (YAML) of nodes with recognition, action, ordered `next`,
  timeout and `on_error`; interrupt nodes (popups, connection errors, level-ups) that handle and jump back; wait for a
  still frame before acting; every action declares its expected next screen and is verified (prompt §5). All clicks go
  through one `Actor` with the carat guard. The desktop app gets a MaaDebugger-style overlay (frame, matched node,
  boxes) later.
- Consequences: More code than adopting maafw, but one language, one click path, and the decision engine stays plain
  Python.
