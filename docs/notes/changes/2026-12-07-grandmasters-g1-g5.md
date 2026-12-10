---
date: 2026-12-07
type: change
area: scenarios, sim, packets
branch: claude/grandmasters-c4e3cb
commit: 669431b, 61f7671, 12e20b3, 4e8fe92, 16afe52
files: tools/export_grand_masters.py, umabot/policy/scenarios/grand_masters/, umabot/sim/grand_masters.py, tools/sim_gm_vs_gc.py, umabot/device/packets/venus.py
related: docs/notes/grandmasters-data-2026-12-07.md, docs/notes/sim-2026-12-07-grandmasters-vs-gc.md
---
# Grandmasters, Phase G1-G5: data, plugin, simulator, packets

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

## What changed

- **G1 data:** `tools/export_grand_masters.py` exports master.mdb's 'venus' tables (scenario 5) from a read-only copy
  into `umabot/policy/scenarios/grand_masters/data/`: caps, turn map, goddesses (levels and absorb effects),
  fragments, year-end races and the final, training rows. The comparison with section 8.1 and the knowledge base is
  in the [data note](../grandmasters-data-2026-12-07.md).
- **G4 plugin:** `grand_masters` (CommonScenario with its own fact check: one final race on 78). Turns 73-77 keep the
  gates; year-end race turns are Unsure while `year_end_race` is unverified; every new screen is in
  `unverified_screens`. `policy.py` holds the Insight Tree rules (Wisdom colour, absorb rule, training terms).
  Shared code touched, minimally: the scenario registry, `CareerConfig.scenario`'s literal, Scenario Select's words.
- **G3 simulator:** `umabot/sim/grand_masters.py` (`GMCareer` on the Grand Concert `Career`, `GMPlayer` on the sim
  adapter's player) and `tools/sim_gm_vs_gc.py`, the paired comparison. Pass rule written before the run in the
  [sim note](../sim-2026-12-07-grandmasters-vs-gc.md).
- **G5 packets:** no Grandmasters recording exists; `umabot/device/packets/venus.py` reads the JP schema's
  `venus_data_set` with stop-when-unsure checks, not wired in.
- **G2 references:** read through GitHub (uma_ref is gone): umasim `scenario/gm`, UmaAi `grandMasters`,
  UmaGrandMaster, UmamusumeResponseAnalyzer. Copied numbers carry source comments; nothing was run.

## Why

Grandmasters went live on Global 2026-12-01 and the bot had no support. The master prompt's first question: does it
beat Grand Concert for rating on this account?

## Checked

- Tests: new tests for the exporter (5), plugin (12), simulator (8), packet reader (8); the scenario, sim, tools and
  perception suites (results in the sim note's run section).
- Live: none (no live runs without the owner's yes). Every Grandmasters screen pauses.

## Related notes

- [Home](../../../Home.md)
- [Grandmasters data note](../grandmasters-data-2026-12-07.md)
- [Sim note: Grandmasters vs Grand Concert](../sim-2026-12-07-grandmasters-vs-gc.md)
- [02 scenarios](../../reference/game-knowledge/02_scenarios.md)
