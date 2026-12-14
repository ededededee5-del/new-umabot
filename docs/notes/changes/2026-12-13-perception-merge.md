---
type: change
date: 2026-12-13
area: perception
---

# Perception round merged into restart, pushed

## What changed

- Merged `claude/hopeful-heyrovsky-7c3b91` (E3, E4, E6, T1, T2) into `restart` as `b83482c`. STATUS "Now" conflict
  resolved by hand: both the Phase E and perception rounds are now merged.
- `tests/perception/test_templates.py`: `EXPECTED` had no entry for the new `scout_tab_win` template, so
  `test_every_template_has_an_expectation` failed after the merge. Added `{"home", "event_missions"}`, the folders it
  really matches (5 Home frames, 1 Event Missions frame at 0.958; that page's own rules sit above home).
- Pushed `restart` with the owner's yes ("yes merge it, run tests, and push", chat 2026-12-13).

## How it was checked

Full suite after the merge: 5 failed, 5,024 passed (34 min). After the fix, the template tests pass (3 passed, scoped).
The other 4 failures are not from this merge:

- `tests/navigation/test_dialogs.py::test_the_mid_career_goal_splash_is_named_too`: lost dataset frame (known).
- `test_event_coverage.py` (2) and `test_deck_optimizer.py::test_load_owned_takes_the_newer_level`: their card counts
  (36/51/53) predate the 2026-12-07 data refresh (`2496065`), which added 2 SR cards to `data/owned_supports.json`
  from the 2026-11-23 login capture. Left for the owner to confirm the new card list; tests not edited.

## Links

- [Phase E offline round](2026-12-13-phase-e-offline.md)
- [Remaining work](../remaining-work-2026-12-13.md)
- [STATUS](../../STATUS.md)
