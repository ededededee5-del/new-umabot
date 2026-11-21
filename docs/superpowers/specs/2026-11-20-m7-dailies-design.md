---
date: 2026-11-20
type: design
milestone: M7
status: draft (waiting for the owner's approval; nothing is built)
---
# M7 dailies: design draft (2026-11-20)

The owner asked for "everything" overnight on 2026-11-20. Building dailies needs the owner's rulings and frames from the
game, so this is a draft to approve, change or park, not a plan. It follows the
[M7 status note](../../milestones/r-m7-status.md). Spec row: [restart design §5 M7](2026-11-12-restart-design.md).
Master prompt: [§10 dailies](../../MASTER_PROMPT.md). Owner rulings: [decision log](../../notes/decisions.md).

## Why

The career loop already plays careers back to back: [11-18 soak](../../notes/soak-2026-11-18.md), and the overnight soak
of 11-20 through the app's Go Live. What a player does every day besides careers still needs a person. The biggest
item is Team Trials: per the owner's YouTube knowledge base (Part I), holding Class 6 is worth about 20,000 carats a
year plus 7,500 friend points a week. The smaller ones are the daily races (monies), the gift box and missions.

## Goals

1. **Team Trials:** spend the day's runs with the team as the owner set it. The banner choice comes from config. The
   bot never edits the team.
2. **Daily races:** run the free daily race tickets on the row config names (Umaplay's default: the monies row).
3. **Gifts and missions:** "Receive all" in the gift box and on the missions page. This only receives; carats in
   them are received, never spent.
4. Run between careers (after a finished career, and while TP refills), inside the play cap, through the same Actor
   and carat guard as everything else.

## Non-goals (and anti-goals)

- No shop buys of any kind in v1. Umaplay's Team Trials flow opens the post-race shop and buys alarm clocks. Here a
  post-race shop is closed, and any confirm that names carats gets Cancel and a pause (hard rule).
- No ticket refills. When the game offers more daily-race tickets, the answer is Cancel (Umaplay does the same; the
  offer may cost carats).
- No team or deck edits, no veteran lock, transfer or delete, no Legend races, roulette or prize derby.
- Nothing runs if its screens have no recorded frame: an unverified step pauses with the frame (as M9 does).

## Approaches

| | How | Trade-off |
|---|---|---|
| **A. Port Umaplay's flows onto our navigator (recommended)** | `core/actions/team_trials.py` and `daily_race.py` from `uma_ref/A/Magody__Umaplay` (Global, PC) give the screen order, the buttons and the edge cases (stale screen, finished prompt, post-race shop, ticket refill). We rebuild them as graph edges, registry dialogs and flows under `umabot/meta/dailies/`, with templates instead of their YOLO detector | Most work, but it fits the bot's rules: every tap is a declared edge, every dialog is registered, the carat guard sees everything. Keep a source comment on everything copied (CLAUDE.md) |
| B. Run Umaplay itself for dailies | Review it with the guard, put it in its own venv, run it between careers | Fastest to try. But a second bot clicking the game sits outside our carat guard, and CLAUDE.md says another bot can click anything: it needs the owner's OK each run. Not for unattended use |
| C. Packets first | Read ticket counts and daily states from CarrotBlender messages; screens only to tap | Fewer screen readers. But packet decoding isn't working yet ([packets questions](../../milestones/packets-questions.md)), and taps still need frames |

Recommendation: **A**, with C later for counts once packets decode.

## Shape

- `umabot/meta/dailies/`: one flow per daily (TeamTrialsFlow, DailyRaceFlow, ReceiveAllFlow), the same `Step`
  interface as the career flows, and a `DailyRunner` that runs the enabled ones in order and stops each when its
  "none left" state reads.
- `config/umabot.yaml`: a `dailies:` section, every switch off by default. Fields: `team_trials` (on/off,
  `banner: 1-3`), `daily_races` (on/off, `row: monies`), `receive_all` (on/off).
- `umabot loop`: after a finished career, and while it waits for TP, it runs `DailyRunner` once a day (the run DB
  remembers the day).
- `config/graph.yaml` and `config/dialogs.yaml`: new screens and dialogs, each `verified: false` until its frame exists.
  The ticket-refill and post-race shop dialogs get `pause` or `back`, never `tap`.

## Frames needed first (one session with the game, Cancel on every confirm)

Home → Race tab; Team Trials top, banner select, team confirm, race, result, rewards, "finished for today", post-race
shop; Daily Races top, row list, entry confirm, race, result, "no tickets" and ticket-refill offer; gift box with and
without items, "Receive all" result; missions page and "Receive all". The fixtures go to `tests/fixtures/dialogs/` and
`tests/fixtures/screens/`.

## Owner's rulings (2026-11-21, [decision log](../../notes/decisions.md))

1. All three goals, in the draft's order: Team Trials, then daily races, then receive-all (gifts and missions).
2. Team Trials banner: **2**.
3. Daily races: the **monies** row.
4. Receiving gifts that contain carats is fine. It only receives; a reward popup that shows carats is closed like
   "Rewards Collected" at the end of a career. Nothing is spent.
5. Dailies may go ahead: the app's live play had a clean overnight soak on 2026-11-21 (5 of 5 careers, no help:
   [soak note](../../notes/soak-2026-11-21.md)).

## Plan sketch (after approval)

1. Capture the frames and cut the templates (`add-perception-reader` skill), with fixture tests.
2. Graph edges and registry entries for the screens above, each tested on its fixture.
3. TeamTrialsFlow, ported from Umaplay with a source comment, plus a test against a scripted device.
4. DailyRaceFlow, the same way.
5. ReceiveAllFlow.
6. DailyRunner in the loop, with config switches off by default and a run DB "done today" record.
7. A supervised live run of each daily, then one overnight soak with dailies on.

Estimate: about 1.5-2 days, of which the frames and live runs need the game.
