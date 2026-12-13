---
date: 2026-12-13
type: change
area: dialogs, carat guard (master prompt E4)
branch: claude/hopeful-heyrovsky-7c3b91
commit: see `git log restart..claude/hopeful-heyrovsky-7c3b91`
files: tests/fixtures/screens/carat_dialog/live-20261115-225917.png, tests/fixtures/README.md
related: [2026-12-13-e3-windowed-home-exit-game.md, 2026-12-13-t1-live-failure-replays.md, ../remaining-work-2026-12-13.md, ../decisions.md]
---
# E4: the unverified dialogs, audited offline (one frame found: date_changed)

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md).

## What changed

- **Audit.** Every frame on disk was searched for the ten `verified: false` entries of `config/dialogs.yaml`: the
  3,539 dataset images (11 sessions), the 450 `tests/fixtures/` PNGs and the 24 surviving anomaly frames (4,013 frames),
  plus the 195 run logs for their titles or ids, and the title band of every dataset frame that has one was read with
  the real OCR (493 frames). Result: **one frame, `date_changed`** (golden-e 6d59c08730fc, title read "Date Changed");
  none of the other nine.

  | Entry | Action today | Evidence on disk |
  |---|---|---|
  | `update` | pause | none (the logs' "update" hits are `data_update`, verified) |
  | `alarm_clock` | pause | none |
  | `follow_trainer` | pause | none: no log line either (the 11-22 stop's frame is gone) |
  | `cm_league_select`, `cm_register_confirm`, `cm_entry_confirm`, `cm_rewards` | pause | none (no CM run yet) |
  | `network_error` | restart | none |
  | `date_changed` | restart | **verified now**: golden-e 6d59c08730fc ("Date Changed / It's a new day!", one OK, over a
  career turn); 3 more in the logs (11-15, 11-17, 11-21), frames lost |
  | `maintenance` | restart | none |

  `date_changed` is `verified: true` with its fixture `dialogs/date_changed/golden-e-6d59c08730fc.png` (the dataset
  frame also carries `fields.dialog: date_changed` now); its action stays a restart. Tapping its OK instead would
  keep the game running (then Login Bonus pages and Home) and save a restart: the owner's call. The other nine stay
  unverified (CLAUDE.md: never without a frame), and `follow_trainer` stays a pause: an unverified
  entry may only pause or restart (`test_unverified_entry_cannot_tap`), so "decline" needs its frame first.
- **Carat guard.** Searched the same 4,013 frames for the carat icon (21 hits): reward popups, Rewards Collected and
  presents lists giving carats, the TROPHY WON! popup and the Recover TP list. **No real carat-cost confirm** (OK /
  Cancel with a carat price) was ever recorded. Added the one real full-screen carat frame that wasn't in the guard's
  set: `screens/carat_dialog/live-20261115-225917.png` (the Recover TP list with its Carats row and Use button, a copy
  of the `recover_tp_list` fixture). The guard's tests now run on it (classified carat_dialog; icon and guard both
  catch it). The synthetic `dialogs/carat/` frame stays the `carat` entry's fixture.

## Needs a live frame (owner's yes for the run)

1. **A real carat-cost confirm, cancelled**: e.g. Recover TP > Carats "Use" (the confirm shows the carat price), or a
   shop item priced in carats. Take the frame with `umabot capture carat_confirm`, then Cancel by hand. Never confirm.
2. `follow_trainer`: after a career with a borrowed card. Then make it decline (Cancel) with a test.
3. `alarm_clock` (a failed goal race with retry),
   `update` / `maintenance` / `network_error` (when the game shows them), and the four CM dialogs (CM23 league
   selection opens 2026-12-14 22:00 UTC). Every anomaly frame from a live run already saves itself under `runs/`; copy
   it to `tests/fixtures/dialogs/<id>/` and flip `verified` with a test.

## Checked

- Tests: `tests/navigation/test_carat_guard.py` and `tests/perception/test_screens.py -k carat` 76 passed.
  `test_every_verified_entry_has_a_fixture` failed with the fixture and no entry (red), then passed; the slow
  fixture test identifies `date_changed` with the real OCR; 134 dialog tests selected around it passed.
- Live: none.

## Related notes

- [E3](2026-12-13-e3-windowed-home-exit-game.md), [T1](2026-12-13-t1-live-failure-replays.md),
  [remaining work](../remaining-work-2026-12-13.md), [decision log](../decisions.md), [Home](../../../Home.md)
