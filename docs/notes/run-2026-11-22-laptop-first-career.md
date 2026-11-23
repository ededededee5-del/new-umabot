---
date: 2026-11-22
type: run
machine: laptop (temporary main PC)
career: f27d227e2836
---
# First laptop career, all speed-ups on: 41 min, S 14,821

Kitasan Black, Grand Concert, live from the app. Speed-ups: packet facilities (CarrotBlender), skip_empty_lessons,
skill_visit_points 1000, reuse_obs_s 1.5, still_s 0.3; R1 on; Measuring on; Hachimi target_fps 690 (about 190 fps
drawn), game full screen 1920x1080. No same-machine baseline (owner: all on together); the main PC's 11-21 careers took
about 2 h each (S 14,566 and S+ 16,149 for Kitasan). Back to [Home](../../Home.md); roadmap:
[speed and rank](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md).

- **41.0 min** start to Career complete, including a Session Verification Error at turn 11 (an unknown dialog: the bot
  paused, the loop resumed once, recovery restarted the game in 34 s; about 1.5 min lost).
- **S 14,821**: stat score 9,066, residual 5,755, **SP left 23** (R1). Turns: Wit 42%, Speed 31%, other 28%.
  Fell behind at turn 48: Speed 795 < 900.
- Packets: the facility read came from the packets on every turn checked ("matches the packets").
- After the career the loop stopped on `follow_trainer` (a stop dialog: the owner answers).

## Where the time went (`umabot timing`)

**Waiting is 62%** (25.6 of 41.4 min, 1.6 s a step). Capture 11%, classify 11%, input 5%, the safety checks 5%, deciding
2.5%, reading 0.4%. The biggest screens: event text pages (154 steps, 7.4 min, 2.1 s of waiting each), the turn screen
(4.0), the skill list (3.8), race results (3.6), lessons (3.6), the restart's title screen (3.2).

## Steps by screen kind (936 steps, 41.4 min)

| Screen | Steps | Total min | Share | Mean s | p50 s | p95 s | capture | classify | read | decide | guard | input | wait | other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| event_dialogue | 154 | 7.4 | 17.8% | 2.88 | 2.40 | 5.81 | 0.24 | 0.30 | 0.00 | 0.00 | 0.02 | 0.17 | 2.10 | 0.04 |
| career_turn | 95 | 4.0 | 9.8% | 2.56 | 1.95 | 5.93 | 0.21 | 0.30 | 0.09 | 0.00 | 0.02 | 0.13 | 1.76 | 0.04 |
| skill_list | 223 | 3.8 | 9.3% | 1.03 | 1.03 | 1.10 | 0.09 | 0.09 | 0.00 | 0.10 | 0.02 | 0.11 | 0.61 | 0.01 |
| result | 68 | 3.6 | 8.8% | 3.21 | 2.46 | 6.73 | 0.26 | 0.46 | 0.00 | 0.00 | 0.02 | 0.14 | 2.27 | 0.07 |
| lessons | 67 | 3.6 | 8.8% | 3.26 | 3.72 | 4.97 | 0.25 | 0.39 | 0.00 | 0.33 | 0.02 | 0.15 | 2.08 | 0.05 |
| title | 3 | 3.2 | 7.6% | 63.26 | 22.35 | 151.69 | 32.46 | 1.17 | 0.00 | 0.00 | 0.02 | 0.13 | 18.58 | 10.90 |
| training_preview | 87 | 2.7 | 6.5% | 1.87 | 1.94 | 2.52 | 0.11 | 0.11 | 0.00 | 0.04 | 0.66 | 0.15 | 0.78 | 0.02 |
| dialog:lesson_confirm | 45 | 2.1 | 5.0% | 2.78 | 2.78 | 2.93 | 0.17 | 0.53 | 0.00 | 0.08 | 0.62 | 0.14 | 1.20 | 0.03 |
| event_choice | 23 | 1.8 | 4.3% | 4.67 | 4.60 | 7.00 | 0.33 | 0.42 | 0.00 | 0.25 | 0.52 | 0.15 | 2.94 | 0.06 |
| paddock | 16 | 1.2 | 2.8% | 4.42 | 4.79 | 5.23 | 0.33 | 0.33 | 0.00 | 0.00 | 0.02 | 0.14 | 3.56 | 0.05 |
| race_placing | 15 | 1.0 | 2.3% | 3.82 | 3.79 | 3.98 | 0.34 | 0.40 | 0.00 | 0.00 | 0.02 | 0.12 | 2.88 | 0.06 |
| race_day | 13 | 0.9 | 2.1% | 4.01 | 4.48 | 6.69 | 0.33 | 0.55 | 0.00 | 0.00 | 0.02 | 0.16 | 2.89 | 0.07 |
| dialog:race_entry | 16 | 0.6 | 1.6% | 2.43 | 2.43 | 2.51 | 0.17 | 0.51 | 0.00 | 0.00 | 0.37 | 0.15 | 1.20 | 0.03 |
| concert | 10 | 0.6 | 1.4% | 3.56 | 3.21 | 7.24 | 0.30 | 0.43 | 0.00 | 0.02 | 0.02 | 0.15 | 2.59 | 0.06 |
| dialog:goal_splash | 10 | 0.5 | 1.3% | 3.22 | 2.58 | 6.44 | 0.27 | 0.49 | 0.00 | 0.00 | 0.02 | 0.13 | 2.26 | 0.05 |
| dialog:skill_confirm | 11 | 0.5 | 1.1% | 2.58 | 2.52 | 2.94 | 0.17 | 0.49 | 0.00 | 0.13 | 0.41 | 0.14 | 1.20 | 0.03 |
| dialog:skills_learned | 11 | 0.4 | 1.1% | 2.44 | 2.46 | 2.51 | 0.21 | 0.45 | 0.00 | 0.00 | 0.02 | 0.15 | 1.57 | 0.05 |
| dialog:bonuses_updated | 5 | 0.4 | 1.1% | 5.35 | 5.61 | 8.92 | 0.43 | 0.78 | 0.00 | 0.00 | 0.02 | 0.16 | 3.87 | 0.10 |
| concert_live | 4 | 0.4 | 1.0% | 6.26 | 6.44 | 7.37 | 0.74 | 0.70 | 0.00 | 0.00 | 0.02 | 0.26 | 4.44 | 0.10 |
| race_list | 19 | 0.4 | 0.9% | 1.19 | 1.17 | 1.35 | 0.10 | 0.11 | 0.00 | 0.08 | 0.02 | 0.16 | 0.69 | 0.02 |
| home | 3 | 0.3 | 0.7% | 5.95 | 6.13 | 6.46 | 0.51 | 0.83 | 0.00 | 0.00 | 0.02 | 0.18 | 4.32 | 0.10 |
| dialog:connection_error | 1 | 0.3 | 0.6% | 15.76 | 15.76 | 15.76 | 1.49 | 0.26 | 0.00 | 0.00 | 0.02 | 0.09 | 13.84 | 0.07 |
| recovery back 1 | 1 | 0.3 | 0.6% | 15.62 | 15.62 | 15.62 | 1.23 | 2.28 | 0.00 | 0.00 | 0.00 | 0.13 | 11.63 | 0.35 |
| dialog:concert_start | 5 | 0.2 | 0.5% | 2.38 | 2.37 | 2.42 | 0.17 | 0.49 | 0.00 | 0.00 | 0.32 | 0.16 | 1.20 | 0.03 |
| dialog:inspiration_go | 2 | 0.1 | 0.3% | 4.13 | 4.13 | 4.15 | 0.34 | 0.54 | 0.00 | 0.00 | 0.02 | 0.15 | 3.01 | 0.08 |
| opening | 1 | 0.1 | 0.3% | 6.26 | 6.26 | 6.26 | 0.74 | 0.62 | 0.00 | 0.00 | 0.02 | 0.18 | 4.61 | 0.08 |
| dialog:rest_confirm | 2 | 0.1 | 0.2% | 2.86 | 2.86 | 2.87 | 0.21 | 0.54 | 0.00 | 0.00 | 0.35 | 0.16 | 1.50 | 0.10 |
| career_complete | 3 | 0.1 | 0.2% | 1.57 | 0.98 | 2.62 | 0.12 | 0.12 | 0.00 | 0.01 | 0.02 | 0.15 | 1.14 | 0.02 |
| dialog:epithet | 1 | 0.1 | 0.2% | 4.66 | 4.66 | 4.66 | 0.38 | 0.83 | 0.00 | 0.00 | 0.02 | 0.12 | 3.21 | 0.11 |
| dialog:career_summary | 1 | 0.1 | 0.2% | 4.04 | 4.04 | 4.04 | 0.34 | 0.35 | 0.00 | 0.00 | 0.02 | 0.16 | 3.12 | 0.05 |
| borrow_card | 2 | 0.1 | 0.2% | 1.96 | 1.96 | 2.68 | 0.11 | 0.13 | 0.00 | 0.87 | 0.02 | 0.12 | 0.60 | 0.11 |
| on_stage | 1 | 0.1 | 0.1% | 3.54 | 3.54 | 3.54 | 0.22 | 0.27 | 0.00 | 0.00 | 0.02 | 0.27 | 2.71 | 0.05 |
| dialog:concert_playback | 2 | 0.1 | 0.1% | 1.69 | 1.69 | 1.82 | 0.15 | 0.15 | 0.00 | 0.00 | 0.17 | 0.13 | 1.05 | 0.03 |
| dialog:career_start_confirm | 1 | 0.1 | 0.1% | 3.28 | 3.28 | 3.28 | 0.21 | 0.36 | 0.00 | 0.08 | 0.86 | 0.19 | 1.50 | 0.09 |
| continue_career | 3 | 0.0 | 0.1% | 0.95 | 0.96 | 0.98 | 0.09 | 0.08 | 0.00 | 0.00 | 0.02 | 0.15 | 0.60 | 0.01 |
| dialog:infirmary_confirm | 1 | 0.0 | 0.1% | 2.79 | 2.79 | 2.79 | 0.21 | 0.54 | 0.00 | 0.00 | 0.34 | 0.10 | 1.51 | 0.10 |
| dialog:skip_scene_confirm | 1 | 0.0 | 0.1% | 2.67 | 2.67 | 2.67 | 0.22 | 0.36 | 0.00 | 0.00 | 0.40 | 0.10 | 1.51 | 0.09 |
| sparks | 1 | 0.0 | 0.1% | 2.59 | 2.59 | 2.59 | 0.21 | 0.46 | 0.00 | 0.00 | 0.02 | 0.16 | 1.71 | 0.04 |
| dialog:sparks_keep | 1 | 0.0 | 0.1% | 2.56 | 2.56 | 2.56 | 0.17 | 0.54 | 0.00 | 0.00 | 0.53 | 0.08 | 1.20 | 0.03 |
| dialog:complete_career_confirm | 1 | 0.0 | 0.1% | 2.51 | 2.51 | 2.51 | 0.17 | 0.51 | 0.00 | 0.00 | 0.45 | 0.14 | 1.20 | 0.03 |
| dialog:insufficient_fans | 1 | 0.0 | 0.1% | 1.69 | 1.69 | 1.69 | 0.15 | 0.28 | 0.00 | 0.00 | 0.00 | 0.13 | 1.10 | 0.03 |
| dialog:race_recommendations | 1 | 0.0 | 0.0% | 1.22 | 1.22 | 1.22 | 0.12 | 0.19 | 0.00 | 0.00 | 0.00 | 0.09 | 0.80 | 0.02 |
| dialog:quick_mode | 1 | 0.0 | 0.0% | 1.12 | 1.12 | 1.12 | 0.10 | 0.15 | 0.00 | 0.00 | 0.02 | 0.12 | 0.70 | 0.02 |
| support_formation | 1 | 0.0 | 0.0% | 1.08 | 1.08 | 1.08 | 0.10 | 0.08 | 0.00 | 0.05 | 0.02 | 0.22 | 0.60 | 0.01 |
| dialog:career_menu | 1 | 0.0 | 0.0% | 1.00 | 1.00 | 1.00 | 0.10 | 0.19 | 0.00 | 0.00 | 0.00 | 0.09 | 0.60 | 0.01 |
| dialog:consecutive_races | 1 | 0.0 | 0.0% | 0.99 | 0.99 | 0.99 | 0.10 | 0.17 | 0.00 | 0.00 | 0.00 | 0.10 | 0.60 | 0.01 |
| rewards | 1 | 0.0 | 0.0% | 0.93 | 0.93 | 0.93 | 0.09 | 0.08 | 0.00 | 0.00 | 0.02 | 0.12 | 0.60 | 0.01 |

## By phase

| Phase | Total min | Share | Mean s/step |
|---|---|---|---|
| wait | 25.6 | 61.9% | 1.64 |
| capture | 4.7 | 11.3% | 0.30 |
| classify | 4.5 | 10.9% | 0.29 |
| input | 2.2 | 5.3% | 0.14 |
| guard | 2.1 | 5.1% | 0.14 |
| other | 1.1 | 2.7% | 0.07 |
| decide | 1.0 | 2.5% | 0.07 |
| read | 0.1 | 0.4% | 0.01 |

## Next career's changes (owner: "cut the waits")

- Hachimi `ui_animation_scale` 1.0 -> **1.5** (game-side; the earlier config is `hachimi/config.json.before-animscale`).
- App switch "Seconds between looks at the screen" (`nav.poll_s`) 0.1 -> **0.05** (S10; passes the replay gate with
  no faults, an unknown screen and popup, and a slow game).
- Everything else as above; the next timing table is compared with this one.

## Second career: animations 1.5, polling 0.05 (career 71d326f11115)

Kitasan Black again, the same speed-ups plus Hachimi `ui_animation_scale` 1.5 and `nav.poll_s` 0.05. **S+ 16,138**
(stat score 9,963, residual 6,175, **SP left 4**); fell behind at turn 24: Speed 380 < 400. Two pauses, each fixed and
resumed: Lessons at turn 11 (Da '23' read at 0.88: the totals now use the cross-checked bar, 986edc6) and the Grand
Concert finale's confirm (unverified: paused once to record it, then verified, dee26b6). On resume the finale ticked
"Skip the Grand Concert cutscene": ON STAGE! to the result in 3 s (the live used to be held about 2 minutes).

Run DB: 50.1 min wall, of which about 13 min sat paused for those fixes. Bot time (`umabot timing`, three run
folders): **36.9 min, 1,029 steps**.

| | Career 1 | Career 2 |
|---|---|---|
| Bot time | 41.4 min (incl. a 3.2 min game restart) | 36.9 min |
| Seconds per step | 2.65 | 2.15 (-19%) |
| Waiting per step | 1.64 s | 1.08 s (-34%) |
| Waiting total | 25.6 min (62%) | 18.6 min (50%) |
| Classify total | 4.5 min | 6.4 min (twice the looks) |

Biggest screens now: event text pages 6.6 min (139 pages), the skill list 5.0 min (304 steps), the turn screen 3.7,
Lessons 3.4. Next cuts: event text hurrying (S5), and cheaper classify per look now that there are twice as many.
