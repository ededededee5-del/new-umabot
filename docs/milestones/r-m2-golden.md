# Restart M2: golden rounds

Targets (plan Global Constraints, measured on a golden session only): screens ≥ 99.5 %; exact match ≥ 99 % on each
of stats, caps, skill points, failure %, turn; training reader (gains, failure, bonds) ≥ 99 % per field; latency p95
classify ≤ 50 ms, turn read ≤ 300 ms, facility read ≤ 200 ms. A miss is fixed on dev data only, then a **new** golden
session re-measures and the old one becomes dev.

## Round 1 — golden-b (2026-11-13, 01:41–02:30)

Recorded with `umabot record golden-b --split golden` while Claude played the owner's Grand Concert career
(Maruzensky) from Classic Year Early January to Early December: Spring Stakes (1st), Satsuki Sho (1st), NHK Mile Cup
(2nd), Japanese Derby (1st), the 2nd Concert, summer camp, lessons, skills, infirmary. 506 frames. Labels were set by
eye on contact sheets and crop sheets before the bench ran, with no template, glyph or threshold changed while
labelling. Screen corrections are kept in `datasets/golden-b/screen_corrections.txt`.

Labelled: 506 screens (110 `transition`, 6 `unknown`); 47 turn screens (7 summer-camp ones by eye); 127 training
screens (13 mid-animation, `settled = 0`; the rest gains, failure, performance, bonds and card hints by eye).
`hinted` (button badges) is not labelled on golden: it isn't a target.

`umabot bench-perception --split golden` (run 20261113-023304):

| Measure | Result | Target |
|---|---|---|
| Screens | 340/395 = 86.1 % (transition frames: 111, 20 called a screen) | ≥ 99.5 % |
| Turn reader, every field | 40/47 exact, 7 unsure, **0 wrong** (85.1 %) | ≥ 99 % |
| Training: gains, failure | 91/114 exact, 23 unsure, **0 wrong** (79.8 %) | ≥ 99 % |
| Training: bonds | 74/114 exact, 23 unsure, **17 wrong** | ≥ 99 % |
| Mid-animation training frames read | 0 of 13 | 0 |
| Latency p95: classify / turn / training | 199.5 / 855.2 / 276.1 ms | 50 / 300 / 200 ms |

Every miss except bonds is a refusal (Unsure / unknown), never a wrong value. The causes, from the misses:

1. **Bonds (17 wrong).** A maxed bond shows a gold "MAX" badge instead of the gauge (fact C3, settled here); the
   reader skipped those cards and called a full orange gauge "max". Also a card's red "!" overlapping the gauge above
   it counted as fill (85b586).
2. **Screens.** New layouts never seen in dev-a: summer-camp turn screen (8), Goal Complete / concert schedule results
   (7), event dialogue and choices of scenario and Inspiration events (31), race list and race day variants (4),
   popups (2), race placing (2).
3. **Turn reader.** Summer camp: the Rest & Recreation button and the purple Infirmary differ; the reader refuses.
4. **Training reader.** Failure ≥ 21 % shows an orange bubble (the reader looked for blue only: 13 frames); OCR could
   not read 5 gains cleanly.
5. **Latency.** OCR per field (turn 20 fields, training ~12 crops) and template matching over large search boxes.

golden-b is now dev (`Dataset.retire_golden`). Fixes are made on dev-a + golden-b; round 2 needs a new golden session.

## Labelling convention (fixed before round 2)

A frame is labelled with a screen only when that screen is drawn and still: its header, banner, buttons and text box
are all in place. A frame caught while the screen draws in or out is `transition`: fades, slides, a header or banner
not drawn yet, a button fading in, a text box greyed while a choice panel arrives or between two lines, a tap ripple
over the button just tapped, "Lvl UP!" splashes. A screen that is drawn and still but not catalogued yet (Inspiration
intro, Inspiration "GO!", Race Recommendations) is `unknown`. The bot never acts on `transition` or `unknown`; it
waits for the next frame or, after a timeout, recovers (M3). After round 1, 11 golden-b frames (now dev) were brought
in line with this convention (listed at the end of `datasets/golden-b/screen_corrections.txt`): 10 to `transition`, 1
to `unknown`. dev-a already followed it.

## Round 2 — golden-c (2026-11-13, 06:10–07:00; measured 08:12)

Recorded the same way while Claude played the owner's career from Classic Year Early December through the Senior
Year Grand Concert (Arima Kinen, Osaka Hai 1st, Yasuda Kinen 1st, Tenno Sho Autumn 1st, 3rd and 4th Concerts, summer
camp, a "Session Error" that sent the game to the title screen and back). 513 frames, all labelled by eye before the
bench ran (labels built from a clean checkout of bd87755 so no in-flight change could shape them; corrections in
`datasets/golden-c/screen_corrections.txt`). Fixes between rounds were made on dev only (dev-a + golden-b).

`umabot bench-perception --split golden` (run 20261113-081229, game running in the background, CPU ~68 %):

| Measure | Round 1 | Round 2 | Target |
|---|---|---|---|
| Screens | 86.1 % | **97.6 %** (373/382; all 9 misses → unknown) | ≥ 99.5 % |
| Turn reader, every field | 85.1 % | **100 %** (48/48) | ≥ 99 % |
| Training: gains, failure, bonds | 79.8 % / bonds 17 wrong | **94.4 %** (119/126, 7 refused, **0 wrong**) | ≥ 99 % |
| Mid-animation training frames read | 0 / 13 | 0 / 7 | 0 |
| Wrong values, any field | 17 | **0** | 0 |
| Latency p95 classify / turn / training | 200 / 855 / 276 ms | 93 / 964 / 403 ms | 50 / 300 / 200 ms |

Misses (all refusals):
1. Training (7 frames): a "↑" chevron drawn before a large gain ("⋀+37") shifts the number off its column centre (4);
   the performance digit in "+30" scored 3 0.90 vs 8 0.77, below the font's margin (3).
2. Screens (9 frames): the Racing Carnival home screen (2), Now Loading variants (3), event dialogue variants (3),
   a race result (1).
3. Latency: the game itself keeps the CPU at ~60-70 %; the turn reader falls back to OCR for four-digit stats (speed
   passed 1,000 in this session) which the glyph boxes don't cover yet.

golden-c is now dev; fixes go on dev; round 3 needs a new golden session.

## Perception fixes after round 2 (dev only)

Made on dev (dev-a, golden-b, golden-c) before golden-d was looked at; details and evidence in ADR 0007.

1. Boosted gains ("︽+37", gold behind a chevron): the `gain` font has the chevron and gold variants; the chevron
   counts as the start of the number for the column-centre check (a lost digit or chevron stays Unsure).
2. Performance "+30": `gain` and `gain_small` re-cut from all dev sessions; the 3 frames read.
3. Four-digit stats: the turn fonts re-cut (golden-c's placements of 4-digit numbers, the cap '8'); performance
   boxes widened for three-digit points (100-188 in golden-c). No number on a dev turn frame goes to OCR.
4. Latency: one BLAS thread for the process (its small matrix products stalled behind the game and ONNX Runtime);
   a confident glyph-read gain skips the OCR cross-check (ruling in ADR 0007); turns left, mood and the concert
   countdown read by glyphs (a turn read is two recognition runs: the date and the goal); ONNX Runtime's spinning
   off.

`umabot bench-perception --split dev` (1,746 frames), the round-2 code (d70d310) against these fixes (243efa8),
interleaved twice with only the game running:

| Measure | d70d310 | 243efa8 | Target |
|---|---|---|---|
| Turn reader, every field (143 frames) | 143 exact | 143 exact | ≥ 99 % |
| Training, every field (337 settled) | 330 exact, 7 unsure, 0 wrong | 337 exact, 0 wrong | ≥ 99 % |
| Mid-animation training frames read | 0 / 34 | 0 / 34 | 0 |
| Turn read p50 / p95 | 210 / 522, 228 / 480 ms | 113 / 145, 116 / 164 ms | p95 ≤ 300 |
| Facility read p50 / p95 | 89 / 209, 92 / 230 ms | 35 / 72, 35 / 67 ms | p95 ≤ 200 |

On dev only: the golden numbers come from round 3 (golden-d).

## Round 3 — golden-d (2026-11-13, 08:14–09:05; measured 10:46)

Recorded while Claude played a new Kitasan Black career (Our Grand Concert) from career setup through Classic Year
Late February: Make Debut 1st, Chukyo Junior Stakes 1st, Sapporo Junior Stakes (G3) 1st, the fans goal, the 1st
Concert (success). 505 frames, all labelled by eye before the bench ran, from a clean worktree at d70d310 (screens:
132 corrections in `datasets/golden-d/screen_corrections.txt`; turn: 67 checked reads, 6 by eye, 1 to transition;
training: 103 checked reads, 4 by eye, 9 moving, in `training_review.txt`). The labelling rulings are in the M2 ledger:
a bobbing failure bubble is settled; Grand Concert guest cards have no bond bar; early turns show "?" in the concert
box. Fixes between rounds were made on dev only (dev-a, golden-b, golden-c, dev-d); golden-d was not opened by them.

`umabot bench-perception --split golden` at 91cfaca (run 20261113-104633, game running, CPU ~77 % at the start;
`bench-golden-d-round3.json`):

| Measure | Round 2 | Round 3 | Target |
|---|---|---|---|
| Screens | 97.6 % | **96.7 %** (376/389) | ≥ 99.5 % |
| Turn reader, every field | 100 % (48/48) | **91.8 %** (67/73, 6 refused) | ≥ 99 % |
| Training: every field | 94.4 % | **99.1 %** (106/107, 1 refused) | ≥ 99 % |
| Mid-animation training frames read | 0 / 7 | 0 / 9 | 0 |
| Wrong values, any field | 0 | **0** | 0 |
| Latency p95 classify / turn / training | 93 / 964 / 403 ms | **42 / 330 / 76 ms** | 50 / 300 / 200 ms |

Met: training, no wrong value, no mid-animation read, classify and training latency. Missed (all refusals or
`unknown`-labelled frames, never a wrong number):
1. Screens (13): the career-setup pages (scenario, trainee, legacy and deck select; 9 frames) carry the Home header and
   tab bar, so they are called `home` (6) or, with their big Next button, `result` (3); the "Downloading" white screen
   and a small "Now Loading" over a dimmed screen are `unknown` instead of `loading` (2); an early-career event choice
   and a support-card event line are `unknown` (2). 34 of 116 transition frames are called a screen (not a target).
2. Turn reader (6 frames): before turn 5 the concert box shows "?" and there is no performance panel; the reader
   refuses the whole frame instead of reporting no countdown (turn follows from the Make Debut goal there).
3. Training (1 frame): the performance digit in "+6" scored 6 0.87 vs 3 0.75, below the font's margin.
4. Turn latency: p95 330 ms (p50 114 ms); the date and goal lines still go through OCR on every read.

golden-d is now dev; fixes go on dev; round 4 needs a new golden session (the Kitasan career continues from Classic
Year Late February).

## Perception fixes after round 3 (dev only)

Made on dev (dev-a, golden-b, golden-c, dev-d, golden-d; 2,251 frames) in a worktree while golden-e was being recorded;
golden-e and the reserve golden-f were not opened. Details and evidence in ADR 0007 (fourth pass) and the M2 ledger.

1. Career-setup pages (scenario, trainee, legacy and deck select; 9 golden-d frames): every `home` and `result` rule
   now forbids their own Back button (`setup_back`, bottom left: 1.0 on those pages, at most 0.39 on any dev home or
   result frame), so they come out `unknown`. No new `Screen` member.
2. Loading: the white "Downloading NN%" screen (`downloading`) and a small "Now Loading" over a dimmed screen with the
   Quick and menu buttons over its ends (`now_loading_dim`, the clear "Loadin" part). Both now `loading`.
3. Events: a choice without an Effects button (the tutorial event 4db37a) is `event_choice` by the icons of its last
   two choice bars (every dev choice has both; the 13 dev frames with one bar are labelled `transition`).
   **Not fixed:** 01b99f (labelled `event_dialogue`: a support event, text box greyed, no choice). Its anchors are
   those of 14 dev frames labelled `transition` ("text box greyed between two lines"); a rule for it would call all
   14 `event_dialogue`. By the labelling convention it looks like a transition frame. It stays `unknown`; the label
   was not changed (ledger).
4. Turn reader before the Grand Concert starts (turns 1-4: "?" in the concert box, no performance panel; 6 frames):
   the "?" is a glyph (`concert_mark`); the reading has `concert_in` None and `performance` None, and the turn comes
   from the Make Debut goal, due on turn 12 (turn = 12 - turns left; all 37 Pre-Debut dev frames of two careers agree,
   31 of them by the countdown too; ruling in the ledger). A countdown blended over the "?" (15 % or more) or a box
   faded half way is Unsure.
5. The performance "+6" (08816e): `gain_small` re-cut from every dev session; a new swap grid over that 6 passes, as
   do the gain and failure grids.
6. Latency: the date line by glyphs (`turn_date`, one glyph per word, read on the line's brightest channel) and the
   mood NORMAL by glyph (`turn_mood` re-cut). A turn read is one recognition run (the goal) unless a glyph refuses.
7. Transition frames called a screen (not a target): golden-d 34 -> 33 (a setup page in a fade). The rest have their
   anchors fully drawn mid-animation (12 dialogs fading, 9 training screens, 4 event lines, 2 turn screens, 2 race
   lists, 1 each of concert, event choice, lessons, result) and were left as they are.

`umabot bench-perception --split dev`, at the base (d2135ec, 11:06) and on this branch (14:13), game running:

| Measure | Base | This branch |
|---|---|---|
| Screens (1,646 labelled frames) | 1,633 (99.21 %) | 1,645 (99.94 %; 01b99f) |
| Transition frames called a screen (605) | 123 | 122 |
| Turn reader, every field (216 labelled frames) | 210 exact, 6 unsure | 216 exact |
| Training, every field (444 settled frames) | 443 exact, 1 unsure | 444 exact |
| Mid-animation training frames read | 0 / 43 | 0 / 43 |
| Wrong values, any field | 0 | 0 |
| Latency p50 / p95: classify, turn, training | 57.5 / 94.3, 197.6 / 317.8, 75.2 / 150.9 ms | 41.0 / 82.3, 108.7 / 212.9, 52.4 / 124.1 ms |

Latency, base and branch interleaved twice (full dev bench, 13:10-13:34; the machine's load varied run to run):

| | Base | This branch | Target |
|---|---|---|---|
| Turn read p50 / p95 | 210 / 307, 158 / 303 ms | 129 / 192, 107 / 204 ms | p95 ≤ 300 |
| Facility read p50 / p95 | 77 / 156, 60 / 127 ms | 61 / 107, 56 / 120 ms | p95 ≤ 200 |
| Classify p50 / p95 | 59 / 92, 49 / 94 ms | 50 / 68, 46 / 86 ms | p95 ≤ 50 |

Paired in one process (each turn frame read A B B A): date and NORMAL by OCR p50 / p95 207 / 280 ms, by glyphs
162 / 216 ms; the same turn on every frame.

Left: 01b99f (above); the classifier's p95 on dev under this load is over its 50 ms target (it met it on golden-d,
42 ms); a new career raises refusals until its frames are cut (a date word or a mood not seen yet goes to OCR, as a URA
finale date line does). Round 4 is measured on golden-e.

## Round 4 — golden-e (2026-11-13, 10:58–11:20; measured 14:40)

Recorded while Claude played the Kitasan Black career from Classic Year Late February to Senior Year Late January:
the daily reset mid-turn (Date Changed → Login Bonus → Home → Continue Career), lessons and songs, the 2nd and 3rd
Concerts, summer camp, St. Lite Kinen 1st, Kikuka Sho 2nd (a G1 with View Results locked: the Race Playback dialog
and the landscape race view, first seen here), Arima Kinen 1st. 502 frames, labelled by eye before the bench ran
(161 screen corrections; turn 70, all reads checked right; training 97: 85 checked reads, 1 bonds fixed, 11 moving).
Fixes between rounds 3 and 4 were made on dev only and never opened golden-e.

`umabot bench-perception --split golden --session golden-e` at 7d21887 (run 20261113-144057, game running, CPU ~29 %;
`bench-golden-e-round4.json`):

| Measure | Round 3 | Round 4 | Target |
|---|---|---|---|
| Screens | 96.7 % | **98.4 %** (360/366) | ≥ 99.5 % |
| Turn reader, every field | 91.8 % | **100 %** (70/70) | ≥ 99 % |
| Training: every field but bonds | 99.1 % | **100 %** (86/86) | ≥ 99 % |
| Training: bonds | 99.1 % | 98.8 % (85/86, **1 wrong**) | ≥ 99 %, 0 wrong |
| Mid-animation training frames read | 0 / 9 | 0 / 11 | 0 |
| Latency p95 classify / turn / training | 42 / 330 / 76 ms | **39 / 102 / 88 ms** | 50 / 300 / 200 ms |

Met: the turn reader, training gains/failure/level/performance/hints, no mid-animation read, all three latency
targets. Missed:
1. Bonds (1 wrong): d02d8c — card 2's hint '!' badge bounces up over card 1's gauge; the reader reads card 1 as
   absent and returns `orange` for `blue,orange`. The first wrong value since round 1: a gauge partly covered by a
   badge must be read under the badge or refused.
2. Screens (6): two Login Bonus pages called `concert_live` and the Uma Outing bonus (TAP) called `race_placing`
   (labelled `unknown`: not catalogued) — known screens called on uncatalogued ones, the riskier kind; three event
   frames refused (`unknown`): a training-result line with no banner, a SONG LEARNED splash over the text box, a
   trainee event before a race.

golden-e is now dev; fixes go on dev; round 5 is golden-f (recorded and labelled 11:57–13:00, never opened).
