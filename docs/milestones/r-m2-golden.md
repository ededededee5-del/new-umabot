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
