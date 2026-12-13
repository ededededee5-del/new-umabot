---
type: status
updated: 2026-12-09
---
# Umabot status

The one page that says what is going on. Every session (Claude here, Studio, a cloud session) reads it before it
starts and updates it when it starts or finishes a piece of work. Milestone history is in [PROGRESS](PROGRESS.md), the
owner's rulings in the [decision log](notes/decisions.md), what changed each day in [Changes](notes/changes/README.md).
Back to [Home](../Home.md).

## How work is organised

- **One trunk: `restart`** (on GitHub: `origin/restart`). Work goes on a short branch off `restart` and is merged back
  as soon as it is done and tested. A one-commit fix may go straight onto `restart`. No long-lived branches.
- **One writer per area.** Before editing, look at "Now" below. If someone is already on that area (a Claude session, a
  Studio mission), wait or pick something else. Put your own line in "Now" when you start, and take it out when you
  finish.
- **Where things go:**
  - owner rulings go in the [decision log](notes/decisions.md);
  - each finished task gets a change note in [Changes](notes/changes/README.md);
  - live runs get a run note in [notes](notes/README.md);
  - plans and specs go in `docs/superpowers/`.
- **Rules:** [CLAUDE.md](../CLAUDE.md) wins over any skill or playbook that says otherwise.

## Now

| Who | What | Where |
|---|---|---|
| (nothing in flight) | Merged into `restart` 2026-12-13: Phase E offline round (E2, E5, E7 part, E9, E10, E12; [summary](notes/changes/2026-12-13-phase-e-offline.md)) and the perception round (E3, E4, E6, T1, T2). Rank lane 2 (R-3 to R-11) still on its branch. | |

## Next (in order)

The December round and its order are in the [2026-12-09 handoff](notes/handoff-2026-12-09.md) (master prompt 2026-12);
what's left (23 % of items done) and the Gemini/Claude split: [remaining work 2026-12-13](notes/remaining-work-2026-12-13.md).

1. **M7 dailies, live check (plan Task 10).**
   - Tasks 1-9 are built and on the trunk.
   - The first live run (2026-11-26 05:00) stopped: the reinstalled game had opened windowed (1291x726). It is back
     to full screen, which is saved in the registry.
   - Run `umabot dailies --live` again with the three switches on and `runner: Kitasan Black`, then fix every stop.
2. **Speed and rank roadmap** ([roadmap](superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)), after the dailies.
3. **Champions Meeting (M9) live** when a league opens ([M9 questions](milestones/m9-questions.md)).

## Waiting on the owner

- **Live runs need an approval token (E9, 2026-12-13, once merged):** run `umabot approve-live` in a terminal before
  Go Live, `umabot loop` or any `--live` command; one approval per run (a loop keeps it for all its careers). Also
  waiting: O2 (misread retry switch), O10 (phone channel in `config/notify.local.yaml`), the E2 Hachimi A/B, E8's
  Try Again frame. [Summary](notes/changes/2026-12-13-phase-e-offline.md).
- **Grandmasters (Phase G1-G5), merged into `restart` (PR 1, 2026-12-09).** Data, plugin (every screen pauses),
  simulator and an unwired packet reader are built. The simulator found no evidence that Grandmasters beats Grand
  Concert (Kitasan Black: -1,717 rating, P>=SS 0 % vs 15.7 %), but the whole gap is skill hints the Grandmasters model
  lacks ([sim note](notes/sim-2026-12-07-grandmasters-vs-gc.md)). Next needs your yes: one supervised Grandmasters
  career with `umabot packets listen` (question O5).
- CM23: the owner answered O6 on 2026-12-09 (Graded; bot careers only; legacy recorded from the next career; Kitasan
  Black first CM-mode career), see the [decision log](notes/decisions.md). C3 and C4 are built offline
  ([change](notes/changes/2026-12-09-cm23-c3-c4.md), [sim](notes/sim-2026-12-09-cm-mode-careers.md)). Waiting on the
  owner: a yes for one CM-mode career (`umabot run --live --new-career --trainee "Kitasan Black" --cm
  config/cm/cm23.yaml`, with `packets.enabled` and `packets.read_state` on so the legacy is recorded); first run
  `python tools/cm_legacy_check.py` on the existing recordings. C5 (live CM run) still needs a yes.
- Your career in progress (opened 11-24, 42 turns, Classic Year Early October in the game) is open in the run DB.
  `umabot loop --resume` continues it.
- The three `prewipe/*` branches on GitHub are snapshots of uncommitted work from before the 2026-11-24 wipe, one
  commit each, not on the trunk. Look at them, or say they can go. Every other old branch was fully merged and has
  been deleted (2026-11-26).
- GitHub's default branch is still `app-desktop` (from 2026-11-12), so GitHub can't delete it. Set the default to
  `restart` in the repository's Settings > General > Default branch, and it can go too.
- Game data after the 12-01 update ([patch-day runbook](runbooks/patch-day.md),
  [change note](notes/changes/2026-12-07-december-data-refresh.md)):
  - one game start with packets on, then `python tools/import_owned_supports.py runs\<run>\packets.jsonl --mdb <copy>`
    for the December card list (the newest capture is 11-23);
  - guide rows for Twin Turbo, Mr. C.B. and Shinko Windy if the bot should raise them (no plan = pause at start);
  - should `RunDb.last()` return the last row written instead of the highest turn? Its test fixes today's choice.

## Known gaps

- The images of datasets dev-m3 and dev-m4a were lost in the 2026-11-24 wipe. Tests that load them fail with
  `FileNotFoundError`; those are not regressions.
- M8 scenarios (URA, Unity Cup, Trackblazer): every screen is still unverified and pauses.
- Studio's Umabot test command is `python -m pytest -q`, which runs the system Python. That Python has none of the
  bot's packages; `.venv\Scripts\python -m pytest -q` works. The owner decides.

## Latest numbers

- Screen accuracy 2026-12-13: 99.96 % (2,373 of 2,374 labelled dev frames; no golden split left), up from 98.05 %
  after 45 stale labels were fixed ([E6](notes/changes/2026-12-13-e6-screen-accuracy.md)).
- Soak 2026-11-21: five careers unattended, 5 of 5 finished, S to S+ 17,092 ([soak](notes/soak-2026-11-21.md)).
- First Set up build career 2026-11-22: S+ 16,260 ([run](notes/run-2026-11-22-first-build-career.md)).
- Laptop, all speed-ups on: 41 min a career, S 14,821 ([run](notes/run-2026-11-22-laptop-first-career.md)).
