# M8: URA Finale, Unity Cup, Trackblazer (2026-11-17)

Branch `claude/m8-scenarios-33b701`. Select with `career.scenario: ura | unity | trackblazer` (names match Scenario
Select's words, `perception/readers/career_start.py`). Grand Concert is unchanged and stays the default.

## What was built

- `umabot/policy/scenarios/common.py`: the base for scenarios without concerts or lessons. It's a copy of Grand Concert's
  gates and failure rules, minus GC-TRAIN-09 (Power needs performance tokens) and the concert/lesson checks. Its
  `scenario_state` is Unsure on a concert box or on stat caps unlike the scenario's (`cap_slack` 100), which catches
  the wrong plugin playing.
- `ura/`, `unity/`, `trackblazer/`: each has `config.yaml`, `events.yaml` (no overrides) and `data/` written by
  `tools/export_scenarios.py` from a read-only master.mdb copy. The data covers turn maps and caps: URA 1400 on every
  stat; Unity 1300, Wit 1800; Trackblazer ("TS Climax") 1200/1900/1200/1200/1500.
- The scenario-specific rules:
  - Trackblazer: the gates wait for the free energy on turns 29/60/72 (old UmaBot) and the free mood step on 27/42/68
    (MQA `mant_free_bonus.py`). MQA only waits for the mood; the energy wait is the improvement.
  - URA and Unity: the generic New Year, Shrine and raffle energy turns 25/49/50.
  - Unity: the team-race turns 24/36/48/60/72 are Unsure (pause) while the Cup screens are unverified.
- Readers: `read_turn(..., concert_turns=())` reads a turn screen with no concert box (tested on a GC frame).
  `policy/readers.py for_scenario` makes any screen in a plugin's `unverified_screens` Unsure, so the bot pauses and
  saves the frame. The career policy's readers and the supervisor's turn read (`supervisor/wiring.py real_perception`, `scenario_turn_state`) both go through it; Grand Concert's readers are untouched.
- The scorer, gate and event weights are Grand Concert's, copied (no simulator for these scenarios yet).

## Not ported (needs frames or packets first)

- MQA URA versus-duel bonus: a packet field (`ura_data_set`), no screen reading yet.
- MQA Unity spirit-burst and soul-gauge terms need the facility's Unity icons read. The Unity Cup team-race flow (team,
  opponents, race, result) isn't ported either.
- Trackblazer coin shop, items, grade points and Twinkle Star Climax races. master.mdb has the tables
  (`single_mode_free_shop*`, `single_mode_free_coin_race`, `single_mode_free_win_point`) for a later export.

## Frames the PC session must capture (one career start each is enough to begin)

| Scenario | Screen (`unverified_screens`) | What to capture |
|---|---|---|
| all three | `career_turn` | 2+ turn screens (Pre-Debut, a dated turn, a camp turn), to check stats/caps/date boxes line up without the concert box |
| all three | `training_preview` | each facility once (gains, failure, bonds, hints) |
| all three | Scenario Select | the scenario's page (the start flow's blurb words are unverified) |
| URA | `ura_finale_race` | a finale race day (turns 74/76/78) |
| Unity | `unity_training` | a facility showing teammates and spirit flames |
| Unity | `unity_cup_team`, `unity_cup_opponents`, `unity_cup_race`, `unity_cup_result` | the whole Unity Cup flow on turn 24 |
| Trackblazer | `shop`, `items`, `climax_race` | the shop list, the item bag, a Twinkle Star Climax race |

Remove each screen from the plugin's `config.yaml` `unverified_screens` once its fixture and test exist.
