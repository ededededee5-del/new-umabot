# Bot shortcuts audit (after M10), 2026-11-18

Scope: the bot (everything under `umabot/` except the desktop app). Sources:
- the plans, specs and milestone reports in `docs/`;
- the build ledgers in `.superpowers/sdd/`;
- the code;
- every run from 2026-11-15 to 2026-11-18 in `runs/` (177 folders, 120 live runs, 36 careers) and `runs/umabot.sqlite`.

This is a report only. No code was changed, and no run was started.

**Update, the same day:** §3 and §5 are done, §2's goal line is done, and §4 turned out to be fixed already (see each
section's "Done" line).

## Bottom line

The bot plays a Grand Concert career well when it gets to the end. It made 28 finished careers:
- 3 at S+ (best 17,366);
- 14 at S;
- 6 at A+;
- 4 at B or C+, which were failed goals, all fixed since.

It does not yet get to the end by itself reliably. Only about **8 of those 28 careers finished without a person restarting the bot**. Many of the reasons were fixed on 11-16 and 11-17, but nothing has measured the bot since those fixes.

Of the 15 live runs after the last big fix (7706da1, 11-17 09:51), 5 ended OK. The rest stopped on:
- skill-confirm checks (3; two of the causes were fixed later that day);
- number misreads (3);
- a career-start tap that did not register (1);
- other stops (3).

The milestones' own exit checks were mostly cut:
- M4's "10 unattended careers" was dropped.
- M7's 48-hour soak never ran; the longest soak was 2 hours.
- Screen accuracy was last measured at 98.5 %, against a 99.5 % target.
- M3, M7 and M10 have no report.

So the biggest gap is not one bug: the bot's reliability has not been measured since it changed. Once it is, the misreads and loop stops below are the things that will show up.

## How runs ended, 15 to 18 Nov (evidence)

| | Count |
|---|---|
| Live runs (not watch-only) | 120 (84 were resumes) |
| Ended OK / paused / stopped / no exit line | 21 / 80 / 11 / 9 |
| Careers with a final rank | 28 of 36 (6 never started) |
| Careers finished with no person stepping in | about 8 |
| Longest unattended streak | 4 careers (loop `3ae7925c`, 11-16 05:53 to 14:22) |
| Game restarts by the bot | 56; about half of them worked |
| Carat-guard stops | 7, all popups *giving* carats; nothing was ever spent |

Top stop reasons across all runs:
1. Restart budget used up (3 restarts an hour): 17.
2. Training-screen gain digits: 7.
3. Skill points read: 8.
4. Carat popups: 7.
5. Career never started (`no_career`): 5.
6. The stat panel still sliding in: 3.
7. A train tap with no effect: 3.

The worst single incidents are all fixed:
- an unregistered "Data Download" dialog: 5 hours stuck, 12 restarts;
- a Grand Concert result screen whose Next button was missed: 491 frames in 20 minutes;
- the Outing Login Bonus popup;
- a crash on the skill name "Sunny Days ○".

## Must fix before trusting unattended live careers

Ranked by how likely each is to stop or spoil an unattended career.

### 1. Measure it: a supervised soak of 5 to 10 careers (effort: M)
Nothing has counted unattended careers since the 11-17 fixes and the speed switches.
- **Run:** `umabot loop` with the current settings on 2 or 3 trainees, plus the app's dashboard.
- **Record:** careers finished per stop, and every stop reason.
- **Why it ranks first:** the M4 "10 unattended careers" bar and the M7 48-hour soak were the planned way to do this, and both were dropped. Without it every item below is a guess about frequency.
- **Needs:** your OK for a live run.

### 2. Number misreads that stop a career (effort: M)
Live evidence, all stops:
- **Training gain digits** (7 stops, the latest on 11-17): the gold "boosted" digit font only has 0/1/3/7 cut. Gold 2/4/5/6/8/9 still stop the bot, safely (memory 2026-11-15; `tools/cut_glyphs.py`).
- **Skill points** (8 stops).
- **Lessons cost:** "card 2 cost read '14' with score 0.88".
- **Rank badge:** 13 unsure reads.
- **The goal line:** "Earn 5000 ans" and "Earn 12000 tans" for "fans" pause at `umabot/policy/flows/turn.py:63`. A goal line with "fans" misread should still be understood.

Fix: add the saved frames to the datasets and recut the glyphs (the `add-perception-reader` skill), and make the goal parser tolerate OCR noise around the word "fans". Each stop is safe, but each one ends an unattended career.

**Goal line done (2026-11-18):** any short word close to "fans" after "Earn N" is now the fans goal (`umabot/perception/readers/goal.py`); "wins" or a longer line still stops. The two logged misreads were already fixed one variant at a time. The digit glyphs, skill points, Lessons cost and rank badge are still open: they need the saved frames labelled.

### 3. The career loop gives up on any stop it doesn't know (effort: S–M)
`umabot/supervisor/career_loop.py:106-116` resumes after only a few stop reasons:
- restart budget;
- no career started;
- no career in progress;
- focus or failsafe.

Everything else ends the loop. Several of those other stops would clear with a plain `--resume`:
- An **opening scene after a game restart** pauses with "no flow for opening" (`umabot/policy/career.py:169`). Only `StartPolicy` handles the setup screens, and only with `--new-career`.
- **In-career screens missing from `IN_CAREER`** (`umabot/policy/start.py:68-88`): `on_stage`, `grand_live`, `sparks`, `rewards`, `recreation_picker` and `home`. Each pauses as "career start: nothing to do on X" when it is the first screen after hand-over.
- **The restart budget**, 3 an hour (`config.py:151`), caused 17 stops. The loop waits 20 minutes and then goes on.

Fix: give `CareerPolicy` a flow for `opening` (tap through, like the start policy does). Add the missing screens to `IN_CAREER`. Let the loop retry once with `--resume` on any pause that isn't a carat, a misread or a safety stop.

**Done (2026-11-18):**
- `OpeningFlow` (`umabot/policy/flows/nav.py`) skips the opening scene and its confirm, and pauses after 3 skips.
- The five screens are added to `IN_CAREER`.
- The loop resumes once per career after a stop it doesn't know. It never resumes after a misread, a carat or a safety stop (`NEVER_RESUME` in `career_loop.py`).

### 4. Skill-buy confirm check cancels on garbled names (effort: S)
On 11-17, three careers paused with "Learn confirm cancelled". Two causes were fixed the same day (60e3f9e and e4bae42: a gold skill's white version joins the confirm list). The third is still open. The confirm list was read as `'GOO Nst. F∞;'`, so it couldn't be matched against the ticked skills (`umabot/policy/flows/skills.py:275-288`).

Cancelling is the safe choice. But a fuzzy match of each confirm line against the catalogue, with Cancel only when a line matches nothing, would keep the safety and stop most of these pauses.

**Correction (2026-11-18): this was already fixed.** "G00 1st. F∞;" is the skill's real name, and a9589ef (11-17 14:29, two minutes after that run stopped) matches O and 0 alike. All three logged cases pass with the current `confirm_problem`.

### 5. The daily play-time cap is not enforced (effort: S)
`daily_cap_hours: 10.0` exists in `umabot/core/config.py:35`, but nothing reads it. An unattended loop has no play-time limit. That is a safety stopgap you'd reasonably assume is on. Fix: the loop checks the day's play time before each new career, and the cap shows in the app.

**Done (2026-11-18):** `umabot loop` starts no new career once today's bot play time reaches `safety.daily_cap_hours`, then stops and notifies. The time is counted from each run's start to exit in the run DB (`RunDb.play_seconds_since`), from local midnight. A career already in progress is finished. Time you play by hand is not counted. It doesn't show in the app yet.

### 6. Dialogs with guessed titles that pause (effort: S each, needs a frame)
`config/dialogs.yaml` has 11 entries marked `verified: false`. The ones a normal career can meet:
- **`follow_trainer`** (:80) pauses. It can appear after a career that borrowed a stranger's card.
- **`update`** pauses.
- **`alarm_clock`** pauses.
- **`connection_error`, `network_error`, `date_changed` and `maintenance`** restart the game. The 11-17 runs show `date_changed` worked once.

Capture each of these when it next appears, and register it properly.

## Should fix

- **Unread events are picked blind.** When an event can't be read or matched, the bot takes choice 1 with no pause (`umabot/policy/events/chooser.py:131`, `flows/event.py:70-80`). There were 16 such frames in the logs, and the M5 career had 0 of 21. It's rare, but silent: it should at least count it on the Dashboard's Problems tab.
- **Screen accuracy is below target.** It was last measured at 98.5 % against the 99.5 % target. Round 6 (99.96 % on dev data) was never checked on a fresh recording. The accuracy gate (`pytest -m golden`) and 566 slow reader tests are left out of the default test run. Run them before each release.
- **Weights were tuned on a broken race calendar.** M6 calibration and tuning ran on the wrong calendar (`docs/milestones/r-m6-report.md:89-92`), which was fixed in 5ee4ae5. Re-tune on the fixed sim. Also, `GAIN_RATING = 60` for skills was never tuned (`umabot/policy/skills/pick.py:34`).
- **Stamina and recovery skills are valued at 0.** The skill sim has no HP model (`docs/milestones/r-m5-report.md:26-28`). A Long-distance career (Kikuka, Arima) under-buys stamina. One Kikuka was already lost on stamina.
- **Grand Concert scoring ignores performance tokens.** Tokens count as 0 in training and events (`kb.tokens` off; `chooser.py:5`, `grand_concert/config.yaml:93`). Song saving is off, lessons use the greedy pick, and there is no racing for fan milestones. These are deliberate (the KB tests didn't beat the current setup), but they are the main areas where the score could still grow.
- **Some races aren't retried when they could be.** When the Try Again button shows on the placing or result screen, rather than as the dialog, the bot hands the retry to you (`umabot/policy/flows/race.py:321-326`). Retries also never read whether the goal was met (`goal_met=None`, `race.py:276, 306`).
- **`umabot run` without `--trainee` silently does nothing.** It falls back to `HoldPolicy`, which holds on the turn screen forever with no pause or notice (`umabot/supervisor/bot.py:126-135`, `umabot/cli/main.py:748-751`).
- **The Quick toggle is never set.** Events run at whatever speed you last left it (`umabot/policy/flows/event.py:49-51`).
- **There is still no real carat-confirm frame.** The carat guard's confirm path is tested on a synthetic frame only. Also, a TP item's quantity is assumed to be 1.

## Later (fine for now)

- **Other scenarios** (URA, Unity Cup, Trackblazer; M8): built offline, every screen unverified, Grand Concert weights copied.
- **Champions Meeting (M9):** offline only, waiting for a CM on Global.
- **Packet-first decisions:** a cross-check only, off by default.
- **The simulator's 20 `ASSUMPTION` numbers** and lesson-shop odds.
- **Telemetry and tooling minors:**
  - `RunDb.last()` orders by turn first;
  - no schema version;
  - `as_posix` SQLite URIs;
  - toast dedupe;
  - `SimUma.to_json` KeyError;
  - catalogue version order.
- **Stale comments** that contradict the code:
  - `race.py:23-26` and `readers.py:58-60` (Try Again is wired);
  - `end.py:8-11` (SkillsFlow is wired);
  - `start.py:8-10` (TP items are used).
- **`docs/PROGRESS.md` is stale** ("M2–M10 not started"), and M3, M7 and M10 have no report.
- **A pre-existing failing sim test:** `tests/sim/test_calibrate.py`, Riko 0.899 vs 0.9.

## Already fixed (so they don't get chased again)

| Problem | Fixed in |
|---|---|
| Data Download / update dialog after a restart | 7706da1 |
| Rewards Collected popup that lists carats | 7706da1 |
| Stale careers | 7706da1 |
| Outing Login Bonus and after-restart splash pages | 652c76a |
| Grand Concert result after the concert | ff79913 |
| Crash on skill names with symbols | e995708 |
| TROPHY WON! read as a carat dialog | c922361, 074cd5e |
| Two bots on one game | a36ecb2 |
| Lost goal race: auto Try Again with alarm clocks | 97dfe86 (worked live 11-16) |
| Eager fan races before goal races | 5ee4ae5 |
| Skill confirm and a gold skill's white | 60e3f9e, e4bae42 |

## Open questions for you

1. What counts as "finished" for the bot: an overnight loop of how many careers, on which trainees? That sets the soak's pass bar (for example, 8 of 10 careers with no stop).
2. Should the loop also retry once on a misread, or is stopping on every misread still what you want? Misreads are the most common stop left.
3. What should the daily cap be (10 h is the default), and should it count time played by hand?

## Recommended order

| # | What | Effort | Why now |
|---|---|---|---|
| 1 | ~~Daily cap enforced (§5)~~ done | S | Safety, cheap |
| 2 | ~~Loop resumes after recoverable stops; `opening` flow; `IN_CAREER` screens (§3)~~ done | S–M | Turns many stops into nothing |
| 3 | ~~Skill confirm (§4, already fixed) and goal-line "fans" tolerance (§2)~~ done | S | Two known stop reasons |
| 4 | Supervised soak, 5–10 careers, with your OK (§1) | M | Gives the real failure list |
| 5 | Digit glyphs, skill points, Lessons cost and rank badge from the soak's saved frames (§2) | M | Whatever the soak shows most |
| 6 | Capture and register the guessed dialogs as they appear (§6) | S each | |
| 7 | Re-tune on the fixed calendar; HP-aware skill value (Should fix) | M–L | Score, not reliability |
