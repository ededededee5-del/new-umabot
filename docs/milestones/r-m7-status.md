---
date: 2026-11-19
type: milestone
milestone: M7
branch: restart
status: partly-done
---
# M7 status: meta loop (2026-11-19)

Branch `restart`. Design: [restart design](../superpowers/specs/2026-11-12-restart-design.md) (§5 row M7, §7 call 3).
Master prompt: [§10](../MASTER_PROMPT.md), the hands-off meta loop. There is no M7 plan.

The spec row: "48 h soak: TP (natural + items only), legacy, deck, friend card, veterans, dailies". Some pieces were
built inside other milestones. The 48 h soak never ran (the longest was about 2 h; the
[shortcuts audit](m10-shortcuts-audit.md) says so). This note says what exists and what doesn't. Nothing was built for it.

## What exists

| Piece | State | Where |
|---|---|---|
| TP, natural | The loop waits when TP is short and tries a new career again (`LOW_TP_WAIT_S`, 1 h). TP comes back 1 per 10 min | `umabot/supervisor/career_loop.py` |
| TP, items | A TP-short Home opens Recover TP and uses a Toughness 30, at most twice (`career.use_tp_items`, on). The Carats row is never used. The item quantity is assumed to be 1 | `umabot/policy/start.py`, `config/dialogs.yaml` (`recover_tp_*`) |
| TP, carats | Never. The master prompt's daily-capped carat refills are not built and are against the hard rule | [decisions](../notes/decisions.md) |
| Legacy select | Both slots filled: Next. Empty: Auto-Select once, "Include guests" unticked (`career.guest_legacy` ticks it) | `umabot/policy/start.py` |
| Deck | The deck selected in the game is used as it is. The bot never edits a deck and never taps Auto-Fill | `umabot/policy/start.py` |
| Friend card | The Friends slot takes the plan's `borrow` from the Borrow Card list: matching row, highest level first, at most 4 scrolls. No follow or refresh logic | `umabot/policy/start.py`, `umabot/policy/trainees/plan.py` |
| Back-to-back careers | `umabot loop`: new career or resume, trainee rotation, waits, daily play cap (`safety.daily_cap_hours`), stops and notifies on misreads and carats | `umabot/supervisor/career_loop.py` |
| Veterans | Read-only: finished careers from a copy of the run DB, used to pick the Champions Meeting team. Nothing is saved, locked, transferred or deleted in the game | `umabot/meta/cm/veterans.py`, `team.py` |
| Champions Meeting | Offline only: plan, team picker, a flow whose steps all pause ([M9](r-m9-offline.md)) | `umabot/meta/cm/` |

`umabot/meta/__init__.py` still says "TP, legacy, deck, friend card, veterans, dailies, Champions Meeting", but the
package holds only `cm/`. The career-start pieces live in `umabot/policy/start.py`.

## What doesn't exist

- **Dailies.** No Team Trials, daily races, Legend races, missions, gifts, shop, event roulette or prize derby. A grep
  of `umabot/` and `config/` finds none; only docs mention them ([master prompt §10](../MASTER_PROMPT.md); the Ace goal
  in [features later](../features-later.md)). No screens for them are in `config/graph.yaml`, and there are no templates
  or fixtures.
- **Veteran management in the game.** Auto-lock by rating or spark score, and transfer or delete of low-value
  veterans before storage fills.
- **Legacy scoring.** The master prompt wants owned and rental veterans scored by sparks against a target. The bot
  uses the game's own Auto-Select.
- **Deck presets, friend follow and refresh.** The bot uses what the game shows.
- **Modes** (`rating`, `cm`, `parent_farm`, `fan_farm`, `missions`) and a schedule or play windows. The loop plays
  careers for rating only. The Rank, Ace and Parent goals are parked in [features later](../features-later.md).
- **Per-action switches** for the irreversible actions (spec §7 call 3: transfers, shop buys, follows, game updates).
  Nothing irreversible is built, so no switches exist. The game's own update and Data Download dialog is accepted
  by the dialog registry.
- **The 48 h soak** itself.

## What building the rest would need

1. **Frames first.** The bot can't tap a screen it has no frame of. Each daily needs captures of its screens (entry,
   result, rewards, "no tickets left"), cut templates, graph nodes and edges, and a fixture test
   (`add-perception-reader` skill). Team Trials and the Legend and daily races need the most: they have real races
   with team choice.
2. **A daily runner** beside `CareerLoop`, with its own flows under `umabot/meta/` and a switch per daily in config.
   It would run between careers or while TP refills, and go through the Actor and the carat guard like everything else.
3. **The owner's rulings:** which dailies, in what order, how long a day's play window is, and whether shop buys with
   monies or items are allowed at all (a shop exchange that names carats stays Cancel).
4. **Veterans.** A reader for the veteran list (rating, sparks, locked) and rules for lock and transfer. "Never delete
   a locked one" needs the lock icon read reliably.
5. **A soak harness.** The [2026-11-18 soak](../notes/soak-2026-11-18.md) was three careers. A 48 h soak needs the
   dailies, the daily cap lifted for the run, and the stop tally kept in the run DB.
6. **Packets could help.** The game's own messages (CarrotBlender) may list daily states and ticket counts, which
   would avoid reading them from the screen. See [packets questions](packets-questions.md).

## Questions for the owner

1. Do you want dailies at all before the app's Go Live is tested? ([Features later](../features-later.md) is where
   they would be parked.)
2. Is "TP natural plus items" with the career loop enough to count as M7's TP part?

Next: [M7 dailies design draft](../superpowers/specs/2026-11-20-m7-dailies-design.md) (2026-11-20, waiting for the owner).
