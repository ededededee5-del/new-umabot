# M4.1 live shakedown: the first full career (2026-11-14)

Career `d1151ae07d59`, [Gilded Shrine to Glory] Kitasan Black, Grand Concert, Steam Global 1920x1080, live input.
Driven by `career.sh` (idle gate, Discord minimised, `dry_run` restored after every session), recorder `dev-m4a` on.

## Result

| | |
|---|---|
| Finished | yes: turn 1 to Career Rank, Grand Concert **GREAT SUCCESS** (4 songs), 400,997 fans |
| Rank / rating | **B+ / 9,560** (stat score 8,049, residual 1,511) |
| Final stats | Speed B+ 727, Stamina SS 1,079, Power E 298, Guts B+ 710, Wit B 619 |
| Skill points at the end | about 2,150 **lost**: the career-end skill visit failed (below), so no skills were bought |
| Carats spent | 0 (two trophy rewards gave +130) |

The rating is far below the M4 bar (S = 12,100+). The two big causes are both fixed now but untested live:
no skills bought (about 2,000 SP), and Power 298 (goal-aimed training was merged at turn ~47).

## Speed

Clean stretches, session time only: turns 5-9 ~1.5 min/turn (before the speed-ups), 9-25 ~1.1, 25-43 ~0.85.
Wall time was dominated by stops: the career ran 04:47-18:39, of which ~5 h was one tutorial loop (overnight)
and most of the rest was fix-and-resume cycles and waiting for the owner's PC to be idle.

## Stops, in order, and what fixed each

| Turn | Stop | Fix (commit) |
|---|---|---|
| 0 | no flow for the skill list on start | Back out of Skills / Lessons (8a68aab) |
| 1 | `--resume` re-paused on confirm_commits forever | resume approves the stopped commit (1710aad) |
| 1-4 | Quick tap ended events; Effects tap on a tutorial | never tap Quick or a missing Effects (e772355) |
| 4 | Grand Concert tutorial looped ~5 h, 6,378 taps | 600-step stop; alternate top/last; read row labels + old UmaBot leave phrases (0fd8279, 065deff, 56de7e3) |
| 4 | Session Error (inactivity) | tap Title Screen and go on (56de7e3) |
| 9 | Skip x2 jumped an event before the tap; recovery restarted the game | unsent edge is decided again (008d319) |
| 25, 43 | View Results locked (no trophy yet) | watch the race: Portrait playback, skip; TROPHY WON! as a reward (2133fdf). Two races walked by hand meanwhile |
| 47 | a choice led straight to race day | choice edges may arrive on race day (075693b) |
| 47-48 | recovery bounced race day <-> race list; restart came back past the race-day screen | race day is "home" for recovery, go() fails fast (704de00); paddock counts as a race day (e73892c); one race_day event added to the run DB by hand for turn 48 |
| 48 | Learn confirm points read at OCR 0.84 | points-left bar 0.6, cross-checked (e73892c) |
| 71 | Grand Concert "Confirm Playback" (unregistered); walked by hand | **open**: register the concert playback dialog (Portrait, OK) and tap ON STAGE! |
| 73 | finale turn screen still shows Performance Points | allowed in the finale (cdca953) |
| 73 | URA Finale race-day button (chibi over it) | template bar 0.7 (edbf19a) |
| 73-78 | skill '+' tick missed (one-digit point change), re-send double-ticked | digit region, bar 0.4, no re-send (0e64828, 41d6af3, this commit) |
| 75, 47 | failsafe corner tripped during game restarts (cursor moved by the game) | software cursor moves are not a stop (41d6af3) |
| 78 | Career complete not recognised (chibi over Complete Career) | template bar 0.75 (3aab177) |
| 78 | career-end skill list: Back not found (no bottom bar) -> restart -> finished without skills | Back search widened (this commit) |

Restarts used: 19 today (the 3-per-hour budget stopped the run three times).

## Ported from other bots today (all with tests and source comments)

From the owner's old UmaBot v3.3.62: menu leave phrases, Skip x2, steady settle, goal race picking + back-out
guard, turn rules, goal-ready training floors, lesson pick, skill buying (knapsack), career-end spending order.
From AkiraVD/uma-autoplay (MIT): confirmation of the Session Error walk and the repeating-menu rule.
From uma-auto-plus (GPL): ideas only ("Yep!" confirms).

## Decisions logged (this career)

gate 174, planner 107, value 64, override 1, default 609 (about 600 of them the tutorial loop).

## Still open before the M4 benchmark

1. Grand Concert final: register "Confirm Playback" (Portrait + OK) and the ON STAGE! tap; the concert live.
2. Career end after Finish: Sparks (Confirm, never Reroll), "Keep this set?", trainee summary, Epithet dialog
   (frames exist in dev-d; no rules yet). This run ended at Career Rank, so these were not met.
3. Lost goal race / alarm-clock retry: still a pause (no frame yet).
4. Career starter (old UmaBot launch.py) so the bot can run the 10-career benchmark unattended.
5. The race playback setting is now Portrait (the game remembers the last choice); "Do not show again" untouched.
