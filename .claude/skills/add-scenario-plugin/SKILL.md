---
name: add-scenario-plugin
description: Add or update a career scenario plugin for UmaBot (URA Finale, Unity Cup, Make a New Track, Our Grand Concert/Grand Live, Grand Masters, future ones). Use when a new scenario launches on Global or a scenario's rules or UI change.
---

# Add a scenario plugin

## 1. Research first — write `docs/scenarios/<name>.md`
- Sources: GameTora scenario page (Global database), uma.guide / Game8 / Prydwen guides, and our own captured frames. Use web fetch; cite URLs in the doc.
- Record: turn structure, stat caps, unique resources/currencies, extra actions, special races, scenario NPCs, special events, finale, how it changes training gains, known strong strategies.
- List every new screen/UI element → each becomes an `add-perception-reader` task.

## 2. Scaffold
```
umabot/policy/scenarios/<name>/
  __init__.py   # registers the plugin
  state.py      # ScenarioState (pydantic, frozen)
  readers.py    # binds perception readers to ScenarioState
  actions.py    # extra actions + navigation edges
  value.py      # V_scenario terms for the utility function
  planner.py    # scenario-specific scheduling (optional)
  config.yaml   # weights/thresholds with units + comments
tests/scenarios/<name>/
```
Implement the full `ScenarioPolicy` interface. No `if scenario == ...` branches outside the plugin.

## 3. Value model
- Express every scenario mechanic as a term in `U(action)` with config weights.
- Set the weak-turn threshold and the energy plan for the scenario's peak turns.
- Scenario-specific event choices go in event-resolver data overrides, not code.

## 4. Benchmark
- Fixed set: ≥ 3 trainees × 1 deck × fixed parents. Record greedy baseline and planner results in `benchmarks/<name>.csv`.
- Tune weights with Optuna on the career simulator; accept only gains that hold on a held-out trainee.

## 5. Gate
Scenario golden perception suite passes; ask the user to run 10 consecutive live careers and a 24 h soak, and wait for results; report mean rating (vs. a manual expert run if the user provides one). Finish with `milestone-gate`.
