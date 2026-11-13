# ADR 0008: Navigation layer

- Status: proposed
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
