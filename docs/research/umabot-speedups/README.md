# UmaBot speed-up research pack

Collected 2026-11-14. Unzip into the UmaBot repo as `research/umabot-speedups/`, then paste `CLAUDE_CODE_PROMPT.md` into Claude Code.

## Files

| File | What's in it |
|---|---|
| [`CLAUDE_CODE_PROMPT.md`](CLAUDE_CODE_PROMPT.md) | Paste this into Claude Code to start. |
| [`00-SUMMARY.md`](00-SUMMARY.md) | Ranked top findings and what each changes. |
| [`01-planner-ai.md`](01-planner-ai.md) | UmaAi (MCTS + neural-net career planner) and forks. |
| [`02-game-state-packets.md`](02-game-state-packets.md) | Reading the game's own data (CarrotJuicer/CarrotBlender/Hachimi) and the risks. |
| [`03-game-data.md`](03-game-data.md) | master.mdb tools, event-outcome sources, data APIs. |
| [`04-race-sim.md`](04-race-sim.md) | Race/skill simulators and mechanics references. |
| [`05-bots-and-vision.md`](05-bots-and-vision.md) | Other bots, OCR/vision helpers, and ones ruled out. |
| [`06-live-testing-shortcuts.md`](06-live-testing-shortcuts.md) | Ways to cut live time: Room Match, Independent Training, emulator/ADB, locked-PC fix. |
| [`07-global-timeline.md`](07-global-timeline.md) | Which scenarios are on Global now and what's next. |
| [`08-risks-and-tos.md`](08-risks-and-tos.md) | Cygames enforcement, ToS warnings, guard implications. |
| [`09-milestone-impact.md`](09-milestone-impact.md) | Effect on M5–M10 and the estimate. |
| [`10-plan-update.md`](10-plan-update.md) | The plan update after this pack (step 1, 2026-11-14). |
| [`11-repo-reviews.md`](11-repo-reviews.md) | Guard reviews and pinned commits of the reference repos. |
| [`12-click-plugin.md`](12-click-plugin.md) | The project's own Hachimi input plugin ([its README](../../../plugins/umabot_input/README.md)). |
| [`13-locked-pc-and-cm.md`](13-locked-pc-and-cm.md) | Pack steps 6 and 7: unattended runs (locked PC) and Champions Meeting testing, as proposals. |
| `sources.json` | Every source in machine-readable form (url, category, license, status, guard notes, milestones). |

## Ground rules carried over from the project

- Every third-party repo goes through the guard's review before it runs, and stays pinned to the reviewed commit.
- Its dependencies go into that repo's own environment, never UmaBot's.
- Nothing gets pointed at the live game/account without the owner's OK for that run.
- Owner decision (2026-11-14): game mods and packet capture (Hachimi Edge, CarrotBlender, CarrotJuicer) are allowed. CarrotBlender can't be source-reviewed; the owner accepts that. The owner installs these themselves.

## Confidence

Everything was checked against the linked page on 2026-11-14. Where a page didn't say something (license, weights, Global support), the files say "not stated" rather than guess.
