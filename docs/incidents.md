---
type: reference
updated: 2026-12-07
---
# Incidents

Things that went wrong in a live run, a soak or on the PC: what happened, the cause, the fix and the test that pins
it. One entry each, oldest first. Named in the [M3 plan](superpowers/plans/2026-11-13-restart-m3-navigation.md) and
first written on 2026-12-07 (master prompt H8) from the [M6 report](milestones/r-m6-report.md), the
[shortcuts audit](milestones/m10-shortcuts-audit.md), the soaks ([11-18](notes/soak-2026-11-18.md),
[11-20](notes/soak-2026-11-20.md), [11-21](notes/soak-2026-11-21.md)), the
[speed review](notes/speed-review-2026-11-26.md), the [status page](STATUS.md) and commit messages. Commit ids were
checked with `git show`. Back to [Home](../Home.md).

**Adding one:** date, what happened (with numbers), cause, fix (commit), test (file::name), source. Write "not found"
or "none yet" rather than leaving a field out. A misread fixed in passing is not an incident; a run that stopped,
lost time, lost a career or could have spent something is.

## 2026-11-13: Discord in front paused a run

- **What happened:** Discord came to the front mid-run; the bot paused (exit 4), as designed.
- **Cause:** the bot never takes the focus back.
- **Fix:** a procedure: minimise Discord before every live run (owner ruling, [decision log](notes/decisions.md)).
  `8181c6d` made the pause name the window in front, which is how Discord was found.
- **Test:** none (procedure).

## 2026-11-14 ~01:00: game restarted while Discord covered it

- **What happened:** the owner opened Discord over the game; capture went stale and recovery restarted the game while
  the owner was using the PC.
- **Cause:** a covered game looked frozen.
- **Fix:** `96405af`: a running but covered game pauses as owner activity instead of restarting.
- **Test:** `tests/supervisor/test_recovery.py::test_a_covered_game_pauses_as_owner_activity_instead_of_restarting`,
  `::test_a_closed_game_still_restarts_whatever_is_in_front`.

## 2026-11-15: two bots on one game

- **What happened:** two driver loops ran two bots on the same game for about 10 minutes. They fought over the
  training screen; turn 49 paused on "banner says power, expected wit". The career was resumed and ended S 15,159.
- **Cause:** no single-instance guard.
- **Fix:** `a36ecb2`: an OS file lock on `run --live`. `ccb6f6e` (wip, not reviewed yet) extends it to every live
  command. Open: the 6ff6 branch's loop frees the lock when it can't kill a stuck child
  ([triage](notes/studio-branch-triage-2026-12.md), finding 3).
- **Test:** `tests/supervisor/test_instance.py::test_a_second_bot_is_refused_while_the_first_holds_the_lock`,
  `::test_the_lock_is_free_again_after_the_first_bot_ends`;
  `tests/cli/test_live_lock_all_commands.py::test_a_live_command_is_refused_while_another_bot_holds_the_lock`.
- **Source:** [M6 report](milestones/r-m6-report.md) §4-5, [audit](milestones/m10-shortcuts-audit.md).

## 2026-11-16: two careers lost on goals

- **What happened:** at turn 47, "Top 3 Arima Kinen" needed entry fans the bot hadn't earned; at turn 43, Kikuka Sho
  was lost on low Stamina (314), and a manual alarm-clock retry lost too (C+ 5,491).
- **Cause:** the goal's entry fans weren't raced for; a tuning change cut Stamina.
- **Fix:** `df1e221` (race for entry fans), `17db726` (stamina weights reverted), `97dfe86` (Try Again with an
  alarm clock, never carats).
- **Test:** not checked.
- **Source:** [M6 report](milestones/r-m6-report.md) §6.

## 2026-11-16: restart budget spent four times (about 2 h)

- **What happened:** a missed result screen caused 6 "frozen" restarts; a result whose Next was missed failed
  `no_target` every 1.5 s for 20 minutes (491 frames); 500 anomaly frames (721 MB) were saved.
- **Cause:** the result screen after a concert confirm or a resume wasn't an expected next screen.
- **Fix:** `ff79913`.
- **Test:** `tests/navigation/test_dialogs.py::test_a_concert_confirm_and_a_resumed_career_may_land_on_a_result`,
  `tests/navigation/test_navigator.py::test_go_takes_a_sibling_edge_when_the_planned_ones_button_is_not_shown`,
  `tests/telemetry/test_anomaly.py::test_a_kind_repeated_within_the_gap_is_not_saved_again`.

## 2026-11-16: a skill name crashed the run

- **What happened:** the loop's child died with a UnicodeEncodeError on the skill "Sunny Days ○".
- **Cause:** stdout piped as cp1252.
- **Fix:** `e995708`.
- **Test:** `tests/cli/test_console_encoding.py::test_a_cp1252_stream_takes_any_skill_name_after_utf8_console`.

## 2026-11-16: TROPHY WON! taken for a carat dialog

- **What happened:** a reward popup fading in looked like a carat dialog for one frame; the bot paused.
- **Fix:** `c922361` (a carat dialog must stay 1.5 s before it is Escaped), `074cd5e`.
- **Test:** `tests/navigation/test_navigator.py::test_a_fading_in_reward_is_closed_not_paused_on`.

## 2026-11-17 (overnight): stuck on Data Download

- **What happened:** a mid-career data update sent the game to its title screen, where an unregistered "Data
  Download" dialog (0.02 MB) waited. The audit says 5 h stuck and 12 restarts; the fix's commit says 4 h of restart
  budget. The two numbers disagree.
- **Cause:** the title-screen dialog is centred on the whole window; the readers only looked at the portrait game view.
- **Fix:** `7706da1` (the same commit closes the event's "Rewards Collected" popup that gives 300 carats, which had
  paused the bot).
- **Test:** `tests/navigation/test_dialogs.py::test_the_game_data_update_restarts_and_its_download_is_accepted`,
  `::test_rewards_collected_giving_carats_is_a_reward_closed_with_close`.

## 2026-11-17 18:53: game hung mid-career

- **What happened:** the plugin timed out, the mouse fallback hit the failsafe corner (exit 5); on resume PrintWindow
  blocked the bot for minutes.
- **Fix:** `95a371b`: `IsHungAppWindow` first, then restart the game.
- **Test:** `tests/supervisor/test_recovery.py::test_a_hung_game_restarts_although_its_ghost_window_is_in_front`.
- **Source:** commit message only.

## 2026-11-18 14:07-16:28: server outage spent the restart budget

- **What happened:** 10 Connection Errors, then 20-minute waits; about 1 h lost.
- **Cause:** the game's servers.
- **Fix:** `3499264`: tap Retry twice before restarting.
- **Test:** `tests/navigation/test_navigator.py::test_connection_error_taps_retry`,
  `::test_connection_error_restarts_after_retries_fail`.

## 2026-11-18 17:25: game crash at career start

- **What happened:** GameAssembly.dll access violation right after Legacy Next. The bot took it for a focus stop
  (exit 5), which ended the loop; a person relaunched the game.
- **Cause of the crash:** not found.
- **Fix:** `a2c7d6f`: a dead window is GameUnavailable, so recovery restarts the game.
- **Test:** `tests/device/steam/test_input.py::test_a_game_that_crashed_is_game_unavailable_not_a_focus_stop`.

## 2026-11-18: restart during race entry

- **What happened:** a game restart in the middle of entering a race paused the run.
- **Fix:** `cf2cae1`.
- **Test:** `tests/policy/test_race_flow.py::test_a_race_day_after_a_game_restart_enters_again`.

## 2026-11-20 01:30: Brave came to the front

- **What happened:** an owner stop ended the loop until someone resumed it.
- **Fix:** auto-resume after 10 idle minutes (`3109edb`), live only after `0b3c976` fixed the settings store. Not yet
  seen working live.
- **Test:** `tests/app/test_botcfg.py` (test name not checked).

## 2026-11-20 05:59: a fix restarted the game

- **What happened:** registering the 3-consecutive-races warning as a dialog (`2878775`) made the navigator re-send
  Races, and recovery restarted the game.
- **Fix:** reverted (`17e7ede`), done in the policy instead (`d752f65`).
- **Test:** `tests/policy/test_race_flow.py::test_the_three_consecutive_races_warning_is_declined_and_the_turn_trains`.

## 2026-11-20 (all night): every tap fell back to the mouse

- **What happened:** 201 of 201 taps in run e2bcc9f8 went by mouse, which needs the game in front; one tap ticked the
  wrong skill row.
- **Cause:** the Claude desktop app (a packaged app with its own AppData) held a stale `input_plugin.json` that hid the
  real one.
- **Fix:** `8ab828f`.
- **Test:** `tests/device/steam/test_plugin_input.py::test_a_stale_packaged_copy_is_moved_aside_so_the_real_file_shows`.

## 2026-11-20 (noticed): carats down from 1,245 to 105

- **What happened:** 1,245 carats on 11-18 at 17:28, 105 at 00:58 the next check. The bot's logs show no carat spend;
  a 10-pull by hand was suspected and the owner was asked.
- **Cause:** not confirmed; no answer recorded.
- **Fix / test:** none (the carat guard and its tests stand; nothing points at the bot).
- **Source:** [soak 11-20](notes/soak-2026-11-20.md).

## 2026-11-21 02:21: career-end rank screen never still

- **What happened:** confetti kept the screen moving, Next was never tapped, recovery restarted the game (about 2 min).
- **Fix:** `60a63a2` (merged in `39a63cc`).
- **Test:** `tests/navigation/test_watch.py::test_the_career_end_rank_screen_counts_as_still_while_confetti_falls`.

## 2026-11-22: game crash at Meisho Doto's opening

- **What happened:** an access violation left the cursor at (0, 1079), read as the owner's failsafe stop. The same day
  the laptop's first career hit a Session Verification Error at turn 11 (about 1.5 min).
- **Cause of the crash:** not found.
- **Fix:** `7ece91a`.
- **Test:** `tests/device/steam/test_input.py::test_a_cursor_moved_by_software_before_the_bots_first_click_is_not_a_stop`.

## 2026-11-23 23:46: career start changed

- **What happened:** the "TP Usage x2" box became Normal Career / Independent Training tabs; the bot paused before
  every career.
- **Fix:** `5c922a2`.
- **Test:** not checked.

## 2026-11-24 00:53: window vanished, boot loop, 0xC0000142, career lost

- **What happened:** after 21 minutes, the game window vanished right after an event choice. Three restarts each
  "closed again while booting" (7.8 min), the restart budget ran out, then a 20-minute wait; the next run died at start
  with 0xC0000142 (DLL init failed, empty `run-02.out`). 0 careers, about 29 minutes and the career lost.
- **Cause:** not found (Hachimi fps 690 and animation scale 1.5 are only a hypothesis).
- **Fix:** `ccb6f6e` (wip, not reviewed) retries a child that never started once, then stops. The crash: none yet.
- **Test:** `tests/supervisor/test_career_loop_errors.py::test_a_child_that_never_started_is_retried_once`,
  `::test_two_children_in_a_row_that_never_started_stop_the_loop`.
- **Source:** [speed review](notes/speed-review-2026-11-26.md).
- **E2 (2026-12-13, offline):** the boots "closed" right where the game switches windowed -> full screen (plugin saw
  1291x726, then 1920x1080): a re-created window now gets a 5 s grace. Leading hypothesis for the crash and 0xC0000142:
  commit (page file) exhaustion ("low on virtual memory" popups 11-25 to 12-07); a boot loop now ends a windowless game
  exe and waits for memory room. [Change note](notes/changes/2026-12-13-e2-boot-loop.md).

## 2026-11-24: PC wipe

- **What happened:** the PC was wiped and the game and Hachimi reinstalled. The pre-wipe backup left out the dev-m3
  and dev-m4a images (19,159 frames, 15.6 GB) on purpose; only their `labels.jsonl` survived. Uncommitted work survives
  as the three `prewipe/*` branches ([triage](notes/studio-branch-triage-2026-12.md)).
- **Cause:** a deliberate wipe; why is not written down.
- **Fix:** none yet. Tests that open those frames fail with `FileNotFoundError`
  (`test_find_fast_matches_find_on_every_dev_frame[*]`, `test_the_mid_career_goal_splash_is_named_too`). A
  `requires_dataset` skip that names the folder is drafted (H5) and waits on the owner, because the repo's guardrail
  hook refuses new skips.
- **Test:** none.

## 2026-11-26 05:00: the reinstalled game opened windowed

- **What happened:** the first dailies live run stopped: the game had opened at 1291x726 after the reinstall.
- **Fix:** full screen set again (saved in the registry). No code change found.
- **Test:** none.

## 2026-11-26: 16.8 minutes on the title screen

- **What happened:** the dailies run sat on a title screen read as "unidentified on unknown", refusing "boot back"
  about every 10 s.
- **Cause (corrected 2026-12-13 from the run's 24 anomaly frames):** not the title screen. The title was tapped each
  time (`nav: tap_title: tap`); the game then showed Home with the side Menu open, in the windowed 1291x726 client.
  Scaled up, its "Scout" tab label scores 0.928 (the anchor wants 0.95) and the team-rank badge, now A1, 0.63, so Home
  read as unknown. Recovery's Escape on Home opened "Exit Game", which the registry didn't know; it was Escaped again
  and every later "boot back" was refused (2 Escapes without a known screen).
- **Fix (2026-12-13, E3):** a windowed Home anchor (`scout_tab_win`, rule in `config/screens.yaml`) and an `exit_game`
  dialog entry that taps Cancel (OK would close the game). [Change note](notes/changes/2026-12-13-e3-windowed-home-exit-game.md).
- **Test:** `tests/fixtures/screens/home/live-20261126-*.png` (three of the frames), `tests/fixtures/dialogs/exit_game/`,
  `tests/navigation/test_dialogs.py::test_exit_game_is_named_and_cancelled_never_confirmed`.

## Latent hazards found in review (no live incident yet)

The 2026-11-26 overnight review ([change note](notes/changes/2026-11-26-overnight-safety-fixes.md)): live commands
other than `run --live` didn't take the lock; the loop exited silently while waiting on a carat popup; a plugin tap
that timed out was followed by a mouse click too (two taps); a pause during a click let the tap fire after resume.
Their fixes are in the unreviewed `ccb6f6e` and the `studio/overnight-20261127-202442-6ff6` branch (E1).
