---
date: 2026-11-19
type: milestone
milestone: M10
branch: restart
status: partly-done
---
# M10 report: unattended careers and the app (2026-11-19)

Branch `restart`. Design: [restart design](../superpowers/specs/2026-11-12-restart-design.md) (§5 row M10; §7 call 1:
the app is rewired once, in M10). App specs: [app design](../superpowers/specs/2026-11-12-app-design.md),
[app restyle](../superpowers/specs/2026-11-17-app-restyle-design.md). Plan: [app restyle plan](../superpowers/plans/2026-11-17-app-restyle.md).

The spec row: "every feature reachable from the desktop app (state, utility breakdown, history, rating trends, CM,
overlay); notifications; runbooks". The working goal since then is "careers run unattended". This note sums up four
sources: the [shortcuts audit](m10-shortcuts-audit.md), the [2026-11-18 soak](../notes/soak-2026-11-18.md),
[app verification](app-verification.md) and the [CHANGELOG](../../CHANGELOG.md).

## What was built

- **`umabot loop`** (00fce0c, 11-16): careers back to back, with waits for TP, game restarts and server outages. It stops
  and notifies on a misread, a carat or any safety stop. Runbook: [playing careers](../runbooks/careers.md).
- **The app drives the new bot** (426b9ac, 11-16): Start is a shadow run (decides, logs, no input). Go Live needs
  Safety's permission, writes `config/app_live.yaml` (never edits `config/umabot.yaml`) and runs `umabot loop`. Stop and
  Go Dry end the child process.
- **App v0.2.0 and v0.2.1** (11-18): a live Dashboard (trainee, turn, goal, stats against caps, energy, mood, last
  decision and why, rating estimate), Activity, Log and Problems tabs, Careers and Roster pages with pictures, 11 themes,
  bot settings, a resizable window. See the [CHANGELOG](../../CHANGELOG.md).
- **Audit fixes of 11-18** (the audit's section numbers):
  - §3: an opening-scene flow, the missing `IN_CAREER` screens, and one resume after an unknown stop;
  - §5: the daily play cap is enforced by the loop;
  - §2: a goal line with "fans" misread is still understood.
  The audit's §4 turned out to be fixed already.
- **Soak 2026-11-18:** three careers, S 15,585, S 15,674 and S+ 17,471; two of three ran with no one stepping in.
  Seven fixes came out of it (Retry on Connection Error, race list after an event, race-day re-entry, a crash as
  `GameUnavailable`, loop log lines, `cut-template`, a gold "5" glyph). Stop tally: [soak note](../notes/soak-2026-11-18.md).
- **App checks:** [app verification](app-verification.md) (2026-11-12, first build) and the 11-18 real-window pass
  (22b074d, ee20557).

## Not done (still open)

- **App Go Live is untested live.** The owner said "not yet" ([decisions](../notes/decisions.md)); live runs go through
  `umabot loop` for now. The refusal path and the config writing are unit-tested only.
- **Misread policy.** The loop stops on every misread, by design, and misreads are the commonest stop left (audit open
  question 2: retry once or keep stopping?). Unanswered. The digit glyphs, skill points, Lessons cost and rank badge need
  their saved frames labelled; each new gold digit is one `tools/add_gain_glyph.py` run plus a test.
- **Champions Meeting live.** The CM flow is offline and every step pauses ([M9](r-m9-offline.md)). It waits for a CM on Global.
- **The soak is short.** Three careers, not the five planned; careers 4 and 5 wait for the owner. The M4 bar of
  10 unattended careers and M7's 48 h soak were dropped or never run ([M7 status](r-m7-status.md)). Before the soak, only
  about 8 of 28 finished careers ran without a person restarting the bot (audit).
- **Guessed dialogs.** About ten dialog entries are `verified: false`; `follow_trainer`, `update` and `alarm_clock` pause.
  Each needs a real frame ([M3 report](r-m3-report.md)).
- **App gaps.** It doesn't show the daily cap yet. The spec row's history, rating trends, CM page and overlay are not built.
- **Screen accuracy** was last measured at 98.5 % against 99.5 % ([M2](r-m2-golden.md)); round 6 was never checked on
  a fresh recording.
- **Other audit items:** weights tuned on a broken race calendar (re-tune), stamina skills valued at 0, performance tokens
  ignored in scoring, unread events picked blind, the Quick toggle never set, no real carat-confirm frame.
- **Tests:** two CLI tests fail while a live bot holds the lock. One sim test (Riko 0.899 vs 0.9) was already failing.

## Verification

- Tests: `tools/check`.
- Live: [soak 2026-11-18](../notes/soak-2026-11-18.md), [careers runbook](../runbooks/careers.md).

## Questions for the owner

1. When may the app's Go Live be tested on a real career?
2. Misreads: keep stopping on each one, or retry once?
3. Careers 4 and 5 of the soak: go?
