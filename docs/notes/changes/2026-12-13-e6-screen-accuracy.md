---
date: 2026-12-13
type: change
area: perception, datasets (master prompt E6)
branch: claude/hopeful-heyrovsky-7c3b91
commit: see `git log restart..claude/hopeful-heyrovsky-7c3b91`
files: docs/notes/changes/2026-12-13-e6-screen-accuracy.md (labels in datasets/, outside git)
related: [2026-12-13-e3-windowed-home-exit-game.md, 2026-12-13-t2-dataset-rebuild.md, ../remaining-work-2026-12-13.md, ../../STATUS.md]
---
# E6: screen accuracy measured on every labelled frame: 98.05 % → 99.96 %

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md).

## What changed

- **Measured** the screen classifier (`real_setup` from `perception/bench.py`, the bot's own rules and templates) on
  every labelled dataset frame whose image exists, transitions left out as the bench does.

  | | Frames scored | Correct | Accuracy | Transitions (908) given a concrete screen |
  |---|---|---|---|---|
  | Before (the trunk as it was) | 2,356 | 2,310 | 98.05 % | 243 |
  | After (E3 rule, labels fixed, T2 frames) | 2,374 | 2,373 | **99.96 %** | 243 |

- **The worst confusions were stale labels, not misreads.** 45 of the 46 misses were frames labelled before their
  screen existed in the classifier: `unknown` for race_view (19), race_lineup (8), support_formation (4),
  legacy_select (3), on_stage (2), opening (2), sparks, scenario_select, trainee_select; `popup` for borrow_card (2);
  `dialog` for recreation_picker (2). Each was checked by eye on a contact sheet (all 45 show the predicted screen;
  several are already that screen's fixture, e.g. golden-d `7689a879ebb2` opening, `f2eeef5e8690` borrow_card) and
  relabelled in `datasets/<session>/labels.jsonl` (append-only; the old lines stay). Sessions: dev-d, golden-c..f.
- **The one real miss left:** golden-f `fd912147c482`, labelled event_dialogue, read as unknown. It is the Grand
  Concert finale's still (a CG with a rounded effects box, no header, no banner, the Skip/Quick pair). No rule fits it
  safely: the Skip/Quick templates also score 1.0 on training_preview, career_turn, skill_list and transitions, so a
  rule on them would misname those. Unknown is the safe answer (the bot waits, then recovers); left as it is.
- **The E3 rule changed no other read:** on all 3,264 frames in both runs (transitions included), 0 predictions
  differ before and after; the 18 new frames are T2's restored dev-m4a frames, all right.

## Not done, and why

- **Golden gate:** every golden session (b-f) has been retired to dev, so `pytest -m golden` has nothing to measure and
  99.96 % is a dev-set number. A held-out number needs a fresh recorded session in the golden split (live:
  `umabot record <session> --split golden` beside a career).
- **The M7 dailies frames** (`datasets/dailies-20261121`, 243) are still unlabelled. The classifier names 199 of them
  (M7 screens: Team Trials, daily races, missions, gift box); 44 read unknown, most of them result pages mid-animation.
  Labelling them needs a per-frame call on each unknown (transition or miss); the M7 screens are covered by their live
  fixtures meanwhile. Method: `umabot label sheet` / `set`, checked by eye.
- **The 566 slow reader tests:** no reader changed in this round, so they weren't run (memory rule: only the files
  touched).

## Checked

- Bench: the scratch script runs `real_setup`'s classifier over `Dataset.frames()` with images; numbers above.
- Tests: no code changed in E6 itself (labels only); E3's tests cover the rule.
- Live: none.

## Related notes

- [E3](2026-12-13-e3-windowed-home-exit-game.md), [T2](2026-12-13-t2-dataset-rebuild.md),
  [remaining work](../remaining-work-2026-12-13.md), [STATUS](../../STATUS.md), [Home](../../../Home.md)
