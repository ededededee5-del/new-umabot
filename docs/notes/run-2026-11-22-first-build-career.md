---
date: 2026-11-22
type: run
trainee: "[El☆Número 1] El Condor Pasa"
scenario: grand-concert
profile: laptop
config: config/app_live.yaml
commit: c85c5f7 + review fixes 8886531 (the run's code); fix 69cfae0 after it
run_id: 23fe8d08
result: S+ 16,260 (build not applied: fell back to Auto-Select)
---
# Run 2026-11-22: the first career with a Set up build

Back to [Home](../../Home.md). Plan: [Set up build part 2](../superpowers/plans/2026-11-22-set-up-build-part2-picker.md);
simulator: [builds A/B](sim-2026-11-22-builds.md).

## Setup

- Trainee and deck: El Condor Pasa, her named deck (`career.select_deck`).
- Build: Dirt (set through the app's helper). The ranking picked own:264 (the owner's Haru Urara veteran, Dirt 2,
  veteran cell 94) and Kitasan Black's shared 9-star Dirt legacy (guests cell 14, Dirt 3 + 3 + 3).
- Mode: live, `loop --careers 1`, new career, the owner watching.
- Code: branch claude/go-speed-7a3afd at 8886531.

## Result

- Rank and rating: **S+ 16,260** (stat score 10,654, residual 5,606), 32 min.
- Final stats (Spd / Sta / Pow / Gut / Wit): 1227 / 564 / 726 / 453 / 1224. Dirt stayed B (6): the build wasn't
  applied, so this career says nothing about it.

## The picker, live

| Step | What happened | Time |
|---|---|---|
| Plan | slot 1 own:264 (veteran cell 94), slot 2 guest (guests cell 14) | 0 s |
| Slot 1 | list opened, switched to Desc (cell 94 of 94 = Desc cell 1), row checked against the store, cell 1 selected, Confirm | 3.3 s |
| Slot 2 | guests tab, two drags, the whole row matched the store, tapped cell 4 | ~8 s |
| Slot 2 | **no selection seen** after the tap: gave up, Back, Auto-Select (notified) | |
| Next | Auto-Select put legacies 234 and 258 in both slots | total 19 s from Legacy Select to Support Formation |

## Stops

| Turn | Screen | Why it stopped | Frame | Fix / issue |
|---|---|---|---|---|
| setup | legacy_list | the selected guest's cell read as not selected: a guest's three badges (with UNIQ) cover the selection's lower-left arc | `tests/fixtures/screens/legacy_list/laptop-20261122-210355-guest-selected-redacted.png` | 69cfae0: the top-left arc alone decides |

No pause: the give-up path worked as designed (Auto-Select, notification, the career ran on).

## Notes

- After the fix, checked live with the bot stopped (23:25): the guest list at Kitasan's row, cell 4 tapped, the readers
  saw cell 4 selected and all five cells matched the store (Mile 3, Long 2, End 3, Late 3, Dirt 3). Not yet a whole
  career with the build applied: the next El Condor Pasa career is that check.
- Fixture rule kept: the guest preview's lending-trainer name is blacked out before a frame goes in git.
