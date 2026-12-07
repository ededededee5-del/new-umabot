# Runbook: preparing a new Champions Meeting (one research note + one YAML)

Each new cup is two files: `docs/research/cm<N>-advice.md` and `config/cm/cm<N>.yaml`, plus the gains JSON the tool
writes. No code and no new test: `tests/meta/test_cm_plans.py` checks every `config/cm/cm<N>.yaml` it finds. Offline
only: nothing here starts the game. Examples: CM22 ([advice](../research/cm22-advice.md), `config/cm/cm22.yaml`) and
CM23 ([advice](../research/cm23-advice.md), `config/cm/cm23.yaml`). Background: [M9 offline report](../milestones/r-m9-offline.md),
[M9 questions](../milestones/m9-questions.md).

## Steps

1. **Course facts.** GameTora's Champions Meeting page (`gametora.com/umamusume/events/champions-meeting?cm=<N>`)
   or uma.guide's CM schedule: track, surface, distance, direction, inner/outer, season, weather, ground, dates.
2. **Course id.** In `tools/sim/uma-skill-tools/data/course_data.json`, find the entry with that `raceTrackId`
   (10005 Nakayama, 10006 Tokyo, 10008 Kyoto, 10009 Hanshin), `distance`, `surface` (1 turf, 2 dirt), `turn`
   (1 right, 2 left) and `course` (inner/outer when a track has both). The test re-checks it.
3. **Research note.** Copy the shape of `docs/research/cm23-advice.md`: sources table with dates, recommendation,
   tier list and team shapes, stat line and stamina per style, skills by style, debuffs, decks, the owner's trainees
   that fit (`data/owned_trainees.json` + `data/roster.json` aptitudes), the open owner questions. Cite every source.
4. **YAML.** Copy `config/cm/TEMPLATE.yaml` to `config/cm/cm<N>.yaml` and replace every `CHANGE` value. Card names
   come from `data/roster.json`; skill names are Global names from the catalog (`data/catalog/*/catalog.json`).
   Put `gain: 0.0` everywhere at first.
5. **Node tool, once per checkout.** `cd tools/sim/uma-skill-tools && npm ci --ignore-scripts` (node_modules is
   git-ignored; a new worktree needs it again).
6. **Surface table and stamina floors** (gain.ts commands in the template's comments): the `-S` sweep for
   `surface_lengths`; the `--hp` heal sweep for each slot's stamina floor.
7. **Gains.**
   `.venv\Scripts\python tools/cm_skill_check.py --plan config/cm/cm<N>.yaml --out data/cm/cm<N>_gains.json`
   (about 10 to 20 minutes for 50 skills at 300 samples with `hp: true`). Copy the means into the YAML's `gain`
   fields so the plan reads right without the JSON, and set priorities from the guides plus the gains.
8. **Test.** `.venv\Scripts\python -m pytest -q tests/meta/test_cm_plans.py tests/meta/test_cm_team.py tests/tools/test_cm_skill_check.py`.
9. **Team.** `umabot cm-team --plan config/cm/cm<N>.yaml --gains data/cm/cm<N>_gains.json` (the command's default
   plan is still CM22: always pass `--plan`).
10. **Owner.** Ask the open questions (league first: it locks at Round 1), log the answers in
    [decisions](../notes/decisions.md), and write a change note.

## What gain.ts can't tell you

One runner, no field: position conditions (Angling and Scheming, Bring on the Banquet!, order-rate debuffs) are
assumed met; no rushing, spot struggle or position keeping, so its stamina floor is a lower bound; weather, season
and ground skill conditions aren't evaluated; wit checks are off unless asked. Read every gain as relative value.
