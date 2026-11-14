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
"GO!", Race Recommendations) is `unknown`. Event lines follow the tap the game waits for (settled after round 5, see
"Event-frame convention and fixes after round 5"): a still, opaque text box with its line drawn and the advance arrow
under its right end is `event_dialogue` whatever the Career header, event banner or its label are doing (they fade in
over the first line; an Inspiration's chrome hides before its statue line); the Lessons screen's TECHNIQUE/SONG LEARNED
splashes (no arrow; back to Lessons by themselves), a splash or pop still moving, text still typing, and a dimmed scene
with a greyed box are `transition`. A splash fully drawn and still over an event's effects line is `event_dialogue`,
like the effects line without it. The bot never acts on `transition` or `unknown`; it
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

## Perception fixes after round 4 (dev only)

Made on dev (dev-a, golden-b, golden-c, dev-d, golden-d, golden-e; 2,753 frames) in a worktree; golden-f was not
opened, printed or benched. Rulings in the M2 ledger; the URA Finale reads in ADR 0007.

1. **Bonds under a hint badge (d02d8c, the wrong value).** A card's '!' badge bounces (its match 16-37 px below the
   slot's hint search top on dev); at the top of the bounce it hides the right end of the gauge above. The reader found
   no gauge there and skipped the card. Now: badge pixels in a gauge (one is enough; dev fills are hue 17-19, 40-42,
   99-103, the badge 165-172) end the part in view 3 px before them; the gauge is read there if at least two dividers
   show and the fill stops 3 px short of the badge, else Unsure (the fill could run on under it). A slot with no
   readable gauge is skipped only when nothing says one is there: badge pixels over its gauge rows, or any three
   segments of a gauge in view (two segments showed on 243 of the 2,686 empty dev slots, three only on d02d8c), make
   the card Unsure. d02d8c reads blue (~20 %), orange. Occlusion test: the badge cut from d02d8c pasted over the gauge
   above every read card at every px of its bounce (x 910 and 912) on all 530 settled dev frames: 0 placements read
   anything but the frame's own bonds and fills (Unsure otherwise). The first version of the fix failed it: with two
   badge pixels per column needed, the badge's rim dipping into the middle rows read as fill (orange 94 % -> 100 %).
   Also: only the card column is converted to HSV (read_bonds on golden-b ff83e5: 14.6 -> 5.7 ms, same reads).
2. **Uncatalogued screens called known screens.** The Login Bonus pages (b7197c, 73804f) carry the concert's
   fast-forward button: concert_live now also needs `concert_title` ("Con" of "<n> Concert": 0.811-1.0 on the 10
   concert_live frames, at most 0.394 anywhere else; threshold 0.70, sparkles cross the letters). The Uma Outing bonus
   (d41f8c) shows TAP where a race placing does: race_placing now also needs `placing_tabs` (the dimmed race result's
   Attribute / Skills tabs: 0.989-1.0 on the 14 race_placing frames, below 0.55 on the outing). All three are
   `unknown`. No `Screen` member added. Transition frames called a screen: 167 -> 165.
3. **Event frames refused: not fixed.** Each one's anchors are those of dev frames labelled `transition`, so a rule
   for it would call them event_dialogue: 06ad31 (training-result line, text box and advance arrow, no banner): golden-c
   e9501c (the same line), 558532, 036a9b and dev-d 3d3207 look the same and are `transition` (arrow 0.89-0.99, text
   box 0.73-0.77); febd44 (SONG LEARNED over the text box): 7 older dev frames with that splash and a white text box
   are `transition` (golden-e's convention calls the splash event_dialogue, the older sessions did not); d7023a
   ("Trainee Event" label faded, 0.576): golden-b be2918, a transition with the text box drawn, scores 0.585. The labels
   disagree with each other, not the classifier with the labels; the owner should settle them (ledger).
4. **URA Finale turns.** dev-d has five (Qualifier ×2, Semifinal ×2, Finals; "Finale Underway", FINISHED); they were
   labelled career_turn with no fields and are now labelled by eye (stats, caps, skill points, mood GREAT, 1 turn left,
   performance, concert_in None, turn 73/75/77). The reader reads "Finale Underway" (year senior, no month) and
   FINISHED (no countdown, the performance panel still read; FINISHED with a month is Unsure) by OCR, and takes the
   turn from the goal race: master.mdb puts the Qualifier, Semifinal and Finals on turns 74, 76, 78 for every trainee,
   so turn = race turn - turns left, as Make Debut (turn 12) before the debut. A Finale goal not read clearly leaves
   the turn, and so the read, Unsure: `TurnState.turn` stays required (no change to core/state.py).

`umabot bench-perception --split dev`, at the base (0c3d25e, 14:44) and on this branch (15:37), game running:

| Measure | Base | This branch |
|---|---|---|
| Screens (2,011 labelled frames) | 2,005 (99.70 %) | 2,008 (99.85 %; the 3 event frames above) |
| Uncatalogued screens called a known screen | 3 | 0 |
| Transition frames called a screen (742) | 167 | 165 |
| Turn reader, every field | 286 labelled frames, 286 exact | 291 (the 5 Finale frames labelled), 291 exact |
| Training, every field (530 settled) | bonds 529 exact, **1 wrong** | 530 exact, 0 wrong |
| Mid-animation training frames read | 0 / 54 | 0 / 54 |
| Latency p50 / p95: classify, turn, training | 53.5 / 76.8, 146.6 / 202.1, 71.7 / 125.0 ms | 15.1 / 28.1, 42.8 / 67.6, 22.7 / 42.2 ms |

The latency columns are one run each under different machine load (the base ran beside other scans): they don't
measure this change; the classifier gained two small template searches, and read_bonds got cheaper.

## Round 5 — golden-f (2026-11-13, 11:57–12:36; measured 15:59)

Recorded while Claude played the Kitasan Black career from Senior Year Late January into the URA Finale. It covers:
- Osaka Hai 1st;
- Tenno Sho Spring 3rd, with the landscape race view again;
- Takarazuka Kinen 1st and the 4th Concert;
- Senior summer camp;
- Tenno Sho Autumn 1st, Japan Cup 1st and Arima Kinen 1st, which completed all 11 goals;
- the Grand Concert (ON STAGE!, the landscape concert and its skip confirm);
- URA Finale Qualifier and Semifinal 1st.

511 frames, labelled by eye before the bench ran: 180 screen corrections; turn 41 (34 checked reads, 7 Finale frames by eye); training 87 (79 checked reads, 8 moving). Fixes between rounds 4 and 5 were made on dev only and never opened golden-f.

`umabot bench-perception --split golden --session golden-f` at the round-4 fix merge (run 20261113-155939, game
idle, CPU ~1 %; `bench-golden-f-round5.json`):

| Measure | Round 4 | Round 5 | Target |
|---|---|---|---|
| Screens | 98.4 % | **98.5 %** (331/336) | ≥ 99.5 % |
| Turn reader, every field | 100 % | **100 %** (41/41, incl. the URA Finale turns) | ≥ 99 % |
| Training, every field incl. bonds | 98.8 % (1 wrong bond) | **100 %** (79/79) | ≥ 99 % |
| Mid-animation training frames read | 0 / 11 | 0 / 8 | 0 |
| Wrong values, any field | 1 | **0** | 0 |
| Latency p95 classify / turn / training | 39 / 102 / 88 ms | **24 / 92 / 47 ms** | 50 / 300 / 200 ms |

Every target is met except screens.

- **4 of the 5 screen misses are event frames refused (`unknown`):** 98ce0a, 947c5f, ed8c85 and fd9121. They were labelled `event_dialogue` by the golden-d/e convention, which counts a still text box with its advance arrow, a banner-less training-result line, and splashes waiting for a tap as event_dialogue. Older sessions label the same looks `transition`; the round-4 agent found the conflict and left these unknown rather than call transitions a screen.
- **1 is the landscape Grand Concert skip confirm (42633c), called `dialog`.** It is labelled unknown because the recorder crops the landscape view. It is a real Cancel/OK dialog.

No refusal or misread here can make the bot act wrongly: it waits on `unknown`, and the dialog is one the registry would cancel. The gap is a labelling convention to settle on dev, then a round 6 on a new golden session.

golden-f is now dev.

## Event-frame convention and fixes after round 5 (dev only)

Made on dev (dev-a, golden-b, golden-c, dev-d, golden-d, golden-e, golden-f; 3,264 labelled frames) in a worktree.
golden-g (the round-6 golden session) and dev-m3 (recorded today, not labelled) were not opened, labelled or benched;
every script named its sessions. Ruling in the M2 ledger.

**The convention, decided by what the bot does.** The bot taps to advance text only on a still `event_dialogue` and
waits on `transition` and `unknown`. The game's own cue that a line waits for its tap is the **advance arrow**, the
green or orange triangle under the text box's right end, drawn once the line is fully shown. So:

- A still, opaque text box with its line drawn and the arrow is `event_dialogue`, whatever the Career header, the event
  banner or its type label are doing. They fade in over the first line, and the line already takes the tap. Examples:
  - pre-race events: golden-f 98ce0a ("Before the Tenno Sho (Spring)", no header, banner without its label); golden-e
    d7023a (the label faded); golden-f 947c5f (the Race List header still ghosted, banner empty);
  - the practice-review line after training: golden-e 06ad31 and golden-c e9501c (no header, no banner; the next line
    shows the header);
  - the Inspiration statue line, whose chrome hides before the GO! screen: golden-b 43f8e5, golden-c eb0725, golden-e
    e3a5f2, golden-f e59198.

  Waiting on these would leave the bot stuck until the M3 timeout whenever the chrome rests that way.
- `transition`:
  - the Lessons screen's TECHNIQUE/SONG LEARNED splashes (golden-e febd44). Their result box has no arrow, all 32 on dev
    went back to Lessons 1.0-2.5 s later, and r-m2-data.md records them going on by themselves;
  - a dimmed scene with a greyed box after a choice (golden-f ed8c85);
  - text still typing (golden-b 7cbd92);
  - a splash, pop or sparkle still moving (golden-b 8d34d3, golden-c 188765 and 4357f6).
- A splash fully drawn and still over an event's effects line is `event_dialogue`, like the effects line without it:
  golden-b 7e62b1 (HINT Lvl UP), golden-c a71f7c (INSPIRATION COMPLETE), golden-e 5831b1 (TRAINING Lvl UP). Effects
  lines ("Speed went up by 2.") carry no arrow; they have been `event_dialogue` in every session.
- Not an event frame: golden-b be2918 is the GOAL COMPLETE splash fading (it only shared one anchor score with
  d7023a). It stays `transition`.

**Relabels.** Each was made with append-only `Dataset.label` and is listed with its reason in the session's
`screen_corrections.txt`:

| Session | Frames | To |
|---|---|---|
| dev-a | 3918b3 | `event_dialogue` |
| dev-d | 35f8a2, 3d3207 | `event_dialogue` |
| golden-b | 43f8e5, 7e62b1 | `event_dialogue` |
| golden-c | 558532, 036a9b, e9501c, eb0725, a71f7c | `event_dialogue` |
| golden-d | f838e6 | `event_dialogue` |
| golden-e | e3a5f2 | `event_dialogue` |
| golden-e | febd44 | `transition` |
| golden-f | e59198 | `event_dialogue` |
| golden-f | ed8c85 | `transition` |
| golden-f | 42633c | `dialog` |

That is 16 in all: 13 to `event_dialogue`, 2 to `transition`, 1 to `dialog`. golden-f 42633c, the landscape "skip the
concert?" confirm, is whole and still in the frame with Cancel and OK. That makes it a modal with Cancel, so `dialog`,
which the classifier already called it.

Five disputed golden-d/e/f frames keep their `event_dialogue` label: 98ce0a, 947c5f, d7023a, 06ad31, and fd9121, the
Grand Concert finale's effects box (still, with its song title).

**Classifier.** A new colour feature, `advance_arrow`:
- It takes the bright green or orange blob under the box's right end and opens it, which drops the box's thin coloured
  border.
- It scores the blob by its overlap (IoU) with the downward triangle of its bounding box, and gives 0 if no blob of
  arrow size sits there.
- A bright fill separates the arrow from grass of the same hue (d7023a).

The new rule `event_dialogue: need [dialogue_box, advance_arrow]` sits after the other event rules, with threshold 0.6.
On dev the feature scores 0.68-0.84 on the arrows of 159 event_dialogue frames. On every frame of every other screen it
scores 0, except one Home frame (0.48).

Tests:
- four arrow lines are `event_dialogue`; with the arrow painted out they are `unknown`;
- the two settled transition looks stay `unknown`;
- no other screen's fixture shows an arrow;
- the two older "banner label painted out" tests now paint the arrow out too.

Dev screens (the bench's scoring, run over the seven named sessions):

| | Base code, old labels | Base code, new labels | This branch |
|---|---|---|---|
| Screens | 2,339 / 2,347 (99.66 %) | 2,342 / 2,356 (99.41 %) | **2,355 / 2,356 (99.96 %)** |
| Transition frames called a screen | 234 of 917 | 230 of 908 | **230 of 908** |

- The new rule changed the screen of 13 frames, all now labelled `event_dialogue`. It changed no transition frame's
  screen.
- The drop from 234 to 230 comes from relabels: 3918b3, 35f8a2, 7e62b1 and a71f7c were already called
  `event_dialogue`.
- golden-f alone: 331/336 before, 335/336 now.

**Left:**
- golden-f fd9121 is refused (`unknown`). It is the only dev example of the finale's effects box, and it has no header,
  banner or arrow. The look-alike dev-d frames of the same moment have pops moving and are `transition`. No anchor is
  safe from one frame.
- The Lessons splash ruling rests on timing and the dev-a note. If a live M3 run ever waits on one for its whole
  timeout, the label and the rule are wrong.
- golden-g measures round 6.
