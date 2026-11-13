# Restart M2: data session A (dev)

Date: 2026-11-12. Claude played the owner's Grand Concert career (Maruzensky [Hot☆Summer Night]) by hand through
computer use while `umabot record dev-a --split dev` saved a frame whenever the screen changed. Game at 1920×1080
full-screen. Carat rule respected: no carat cost appeared on any tapped screen.

## What was played

Junior Year Pre-Debut (4 turns to debut) → Make Debut (1st) → 10 turns → Asahi Hai Futurity Stakes (G1, 2nd; goal
"top 5" met) → Lessons (Dance Step Basics, Group Lesson Basics, the song "Full Speed Ahead! Umadol Power") → 1st
Concert (2 songs, Success) → Classic Year Early January. Training every turn after previewing all five facilities,
two Rests, one Recreation, several events (support card, trainee, scenario/Director), Skills and Race List visits.

## Dataset

`datasets/dev-a/`: 398 lossless frames (305 MB), every frame's screen label verified by eye on contact sheets.

| Label | Frames | | Label | Frames |
|---|---|---|---|---|
| training_preview | 112 | | result | 8 |
| transition | 81 | | title | 7 |
| event_dialogue | 64 | | paddock | 7 |
| career_turn | 50 | | concert | 6 |
| dialog | 18 | | loading, event_choice, race_day, skill_list | 5 each |
| lessons | 8 | | home, race_list | 4 each |
| continue_career, concert_live, popup, unknown | 2 each | | race_placing | 1 |

`unknown` (true label) = the one-time "Race Recommendations" dialog (no rule; it has only a Confirm button).

## Screen catalogue added

New templates (all cut from dev-a frames, search boxes and thresholds in `assets/templates/templates.toml`):
`choices_title`, `menu_button`, `race_day` (threshold 0.75: the banner glows; real frames scored 0.76–0.83),
`cancel_button`, `hdr_race_list`, `view_results`, `next_button`, `hdr_concert`, `concert_ff`, `title_criware`,
`now_loading`, `tap_prompt`, `back_button`. New feature: `dialogue_box` (white strip inside the event text box; events
0.76–0.77, every other Career-header screen ≤ 0.47; threshold 0.65).

New screens: `dialog`, `race_day`, `race_list`, `paddock`, `race_placing`, `result`, `concert`, `concert_live`,
`title`, `loading`; `event_choice` also by the side panel's Choices title; `event_dialogue` by the text box (any event
type, and training result text); `training_preview` now also needs the Back button (training animations keep the
header). Classifier vs verified labels on dev-a: 394/398; the 4 misses are fade frames called a screen
(confidence doesn't separate them).

## Facts seen on screen

- Wit training: "Energy recovered by 5" (fact 3 confirmed).
- Lessons/song confirmation text: "Attribute gains over 1,200 will be halved." (fact C1: the game halves gains above
  1,200; whether the printed number is already halved is still to check on a stat above 1,200).
- Rest: +50 energy observed once ("Energy recovered by 50").
- Performance-point caps went up by 50 after the 1st Concert (200 → 250), matching the research.
- Rest and Recreation open a confirmation dialog with "Do not show again" ticked by default (left unticked by us, so
  the owner's setting is unchanged). The game needs a click squarely on the checkbox; nearby clicks do nothing.
- Escape closes dialogs / goes back (closed the Race Recommendations dialog without saving it).
- Skip in an event jumps straight to the choices; the Choices panel opens by itself with each option's effects.
- The 1st Concert first downloaded data ("Downloading" + "Now Loading").
- The race placing splash ("1st"/"2nd") blinks "TAP"; it needs a tap to continue.
- One selected facility is shown on arrival at the training screen; which one varies.

## Still unknown (seen fewer than 3 times)

Race Recommendations dialog; "TECHNIQUE/SONG LEARNED!" and "HINT Lvl UP!" splashes (labelled `transition`; they
went on by themselves); goal banner "N Turns to Reach Goal" (transition).

## Training screen (Task 8)

All 112 dev-a `training_preview` frames carry verified field labels (facility, level, the six gains, failure,
Grand Concert performance gain, bond colours, card hints, hinted facilities, and `settled`). Values were checked by
eye on review sheets; three settled frames that OCR can't read cleanly were labelled by eye.

- **Fact C3 (bond colours), settled as far as dev-a reaches:** the bar under each support card is a 5-segment gauge.
  Blue up to 52 % full was seen, green from 58 % (3 segments) to 74 %; the colour changes at the 3rd segment, i.e.
  blue < 60, green 60–79. Orange (80+) and a full bar ("max") were not reached in this early Career; the reader
  allows them by the game's known order and the golden session must confirm their hue (marked *verify* in the
  reader). An empty bar is slate grey and counts as blue at 0 %.
- The Grand Concert character with brown twin-tails and a purple bow shows up on facilities with no bond bar; she is
  not a support card and has no bond. Portraits without a bar are skipped.
- Each Grand Concert training adds points to exactly one performance type (one "+N" on the performance panel in all
  98 settled frames).
- A red "!" on a facility button means a card there has a skill hint; the same "!" sits on that card's portrait when
  the facility is selected (seen on 2 frames; every other frame agrees: no badge, no card hint). The same badge also
  appears on the Lessons button (race_day fixture).
- Failure was 0 % on most frames and 2 % on four Power/Guts frames; 3 % was seen once on a bubble that was still
  moving.
- **Animations:** after a facility is picked, the "Failure N%" bubble bounces (its top moves between rows 757 and
  790) and slides/fades between facilities, and the stat panel slides up into place. The banner and gains can
  switch before the bubble arrives (b7d838: banner Speed, bubble still over Power). 14 of 112 frames were caught
  mid-animation; the reader refuses all of them.

Reader accuracy on dev-a (labelled frames): 0 wrong values; 98 settled frames, 95 read in full, 3 refused (a gain
OCR couldn't read cleanly: "+5" read "+52" at 0.89, "+9" at 0.85, "+7" vs "+77"); gains read exactly 454 of 457
(99.3 %), the other 3 refused. A digit-glyph matcher is left for Task 9 to decide, as planned.
