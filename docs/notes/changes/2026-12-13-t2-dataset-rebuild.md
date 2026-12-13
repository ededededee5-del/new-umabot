---
date: 2026-12-13
type: change
area: datasets (master prompt T2)
branch: claude/hopeful-heyrovsky-7c3b91
commit: see `git log restart..claude/hopeful-heyrovsky-7c3b91`
files: umabot/perception/dataset.py, tests/perception/test_dataset.py
related: [../../STATUS.md, ../remaining-work-2026-12-13.md, 2026-12-07-hygiene-triage-incidents.md, 2026-12-13-e6-screen-accuracy.md]
---
# T2: what could be rebuilt of the lost dev-m3 / dev-m4a datasets

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md).

## What changed

- `Dataset.missing(session=None)`: the records whose frame image is gone.
- `Dataset.restore(img)`: puts a lost frame back from an exact copy. A dataset id is the SHA-1 of the frame's pixels,
  so a copy whose pixels hash to a missing record's id is that very frame; it is written lossless and the record's
  labels are untouched. Anything else (a near copy, a frame already there, an unknown frame) is refused: never a
  stand-in for a lost frame.
- Rebuilt (in `datasets/`, outside git): every PNG and WebP under the project (9,326 files: fixtures in the checkout
  and its worktrees, run anomalies, assets, docs; not `datasets/` or `.venv`) was offered to `restore`. **25 dev-m4a
  frames came back** (the fixtures copied from it: race view, runner list, paddock, on-stage, Grand Live, result,
  popup, loading, the trophy and playback dialogs). 18 of them were unlabelled in the dataset and are now labelled
  with the screen their fixture folder asserts (`screens/<screen>/`; the fixture tests check those).
- The pre-wipe backup (`C:\Users\edede\PreWipeBackup-2026-11-24\umabot`, 4,369 images: its fixtures, glyphs, the
  kept datasets) was offered to `restore` as well: nothing more came back (its README says the dev-m3/dev-m4a images,
  15.6 GB, were left out on purpose).

## What can't be rebuilt

| Session | Records | Images now | Lost for good (no exact copy anywhere) |
|---|---|---|---|
| dev-m3 | 5,570 | 0 | 5,570 (its 15 `dev-m3-*` fixtures are separate captures, not dataset frames) |
| dev-m4a | 13,589 | 25 | 13,564, among them `2b05dd3198fb` (the mid-career goal splash) |

Tests that read those images still fail on the missing files (not regressions; owner's 12-09 ruling stands):

- `tests/perception/test_templates.py::test_find_fast_matches_find_on_every_dev_frame` (slow, 3 params): reads every
  dev record's image.
- `tests/navigation/test_dialogs.py::test_the_mid_career_goal_splash_is_named_too`: dev-m4a `2b05dd3198fb`.

The `requires_dataset` marker that would skip them (H5) is still an unapplied draft: the guardrail hook blocks
adding skips, so it waits on the owner. The real rebuild is new recordings: `umabot record <session>` beside a live
career (it never clicks) gives a fresh session; label it with `umabot label sheet / set / accept`. Recording one as a
`golden` split would also bring back the held-out gate: every golden session has been retired to dev, so
`pytest -m golden` has nothing to measure (see [E6](2026-12-13-e6-screen-accuracy.md)).

## Checked

- Tests: `tests/perception/test_dataset.py` 12 passed (3 new: `missing`, exact restore with labels kept, refusals; red
  before the methods existed). ruff, ruff format, mypy clean.
- Restore: each of the 25 written frames read back with the same pixel id.
- Live: none.

## Related notes

- [STATUS](../../STATUS.md) (Known gaps), [hygiene note](2026-12-07-hygiene-triage-incidents.md) (H5 draft),
  [E6](2026-12-13-e6-screen-accuracy.md), [remaining work](../remaining-work-2026-12-13.md), [Home](../../../Home.md)
