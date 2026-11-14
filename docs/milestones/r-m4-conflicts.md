# M4 observable playbook conflicts: status

The observable conflict rows from the design (section 7.4), as of Task 1 (2026-11-14). Evidence is in `docs/reference/master-mdb-findings.md`, reproduced by `tools/gc_master_findings.py`. Facts that master.mdb settles are in `umabot/policy/scenarios/grand_concert/data/`. Until a row is settled, the code uses the playbook default and stops on a mismatch.

| Row | Status | Evidence | Fixture still needed | Sub-milestone |
|---|---|---|---|---|
| C-07 Lessons start turn | Settled by data: lessons (and tokens) from turn 5 | `single_mode_turn.unique_command = 1` from turn 5 to 78 (`data/turns.json`); frames show tokens 10/200 and "Concert in 19" at turn 5 | None | done (M4.0) |
| C-22 Light Hello's energy cut | Settled by data: 30 % reduction, SSR only, from card level 30 | `support_card_unique_effect` type 113 on card 30052; the R card (10083) has no unique effect | None. Whether the 30 adds to the card's base Energy Cost Reduction is not in the data | done (M4.0) |
| C-13 What counts toward "18 songs" | Partly settled: the album target is 20 (18 bought + Make Debut! + Girls' Legend U) | `single_mode_live_live_data` concert 5: `song_num = 20`; the album has 23 songs | A read of the "Learned x/23" album at turn 71/72: Girls' Legend U shares `command_id` 1006 with Make Debut!, so the target may be 19 purchases | M4.2 |
| C-01 Gains above 1,200 halved | Partly settled: caps only (1200 + `single_mode_scenario` column = 1600/1300/1300/1500/1300) | `single_mode_scenario` id 3; GK02 agrees | The halving itself is not in master.mdb: an on-screen gain test near 1,200 | M4.3 |
| C-03 Junior lesson cadence | Open: the techniques per song are server-side. `playbook.yaml` holds the playbook default | No table carries it | Count the techniques offered per song in a dev career | M4.2 |
| C-05 Last fan milestone (Early vs Late Dec) | Open: `skill_up_scenario_condition` is empty | `playbook.yaml` uses Early Dec (turn 71) | A unique-skill level-up condition read on screen | M4.4 |
| C-10 Holding a song across a concert | Open: shop persistence is server logic | None | A shop screen before and after a concert with a song unbought | M4.4 |
| C-12 Token formula (card count) | Open: no token-yield table; `single_mode_live_training_plate` is only a display tier | None | Token gains read over several trainings with known card counts | M4.3 |
| C-17 Light Hello event titles | Partly settled: she has 5 outings and the titles are known; which title is the invitation and which a date's reward is not in the data | `single_mode_story_data` support_chara 9008: events 809008005-8 and 830052001 | The event screens with their choices, captured in a dev career | M4.3 |
