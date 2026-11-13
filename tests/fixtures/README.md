# Screen fixtures

Captured 2026-11-12 with `python -m umabot capture <label>` from the Steam Global client,
**windowed** (client area 1291x726, upscaled to the 1920x1080 reference frame), Grand Concert
Career, Maruzensky [Hot☆Summer Night], Junior Year Pre-Debut.

| Folder | Screen |
|---|---|
| home | Home screen with the PC side Menu open |
| career_turn | Career main turn screen (Rest / Training / Skills / Infirmary / Recreation / Lessons / Races) |
| training_preview | Training facility selection (Speed / Stamina / Power / Guts / Wit) |
| event_dialogue | Event story text with Skip / Quick buttons |
| event_choice | Event with two choices; one frame with the Log panel, one with the Choices effects panel |
| skill_list | Skill learning list |
| lessons | Grand Concert Lessons (technique / song selection) |
| popup | In-Career Menu dialog (Save & Exit / Give Up / Career / Options) |
| loading | "Now Loading" screen with Tazuna's Advice |
| carat_dialog | Recover TP dialog: Carats row and Toughness 30 row, each with a Use button |

Full-screen frames (`fs-*.png`, 2026-11-12 19:51): career_turn, training_preview, skill_list, lessons, captured at the
owner's real setup, 1920x1080 borderless full-screen (Unity `Fullscreen mode` = 1).

Missing (add when they come up): race_list (Races is locked before the debut), race_result, full-screen frames of
the other screens.

Recorded frames (`<session>-<frame id>.png`): PNG copies of labelled dataset frames, full-screen 1920x1080.
`dev-a-*` come from data session A; `golden-b-*` from golden round 1 (golden-b, retired to dev 2026-11-13), added for
the screens it missed: summer-camp turn, Grand Concert race result (Watch Concert), race list and Trainee Event
before the header label is drawn, glowing Race Day banner, half-faded TAP, Inspiration event, events over dark
scenes and over the Training header. Two folders hold frames that must classify as UNKNOWN: `unknown` (screens not
catalogued: the Inspiration "GO!" screen, the Race Recommendations dialog) and `transition` (a "Concert in N turns"
splash, a Race List header over an undrawn list); any template may match a `transition` frame half-drawn.

`golden-d-*` come from golden round 3 (golden-d, a new Kitasan Black career, retired to dev 2026-11-13), added for
what it missed: two career-setup pages (`unknown`: Scenario Select with Next, Support Formation with Start Career!;
they carry the Home tab bar), the white Downloading screen and a small Now Loading over a dimmed screen (`loading`),
a tutorial event choice with no Effects button (`event_choice`); in `readers/turn`, turns 2 and 4 with "?" in the
concert box (no countdown, no performance panel yet) and turn 5, the first with the countdown; in
`readers/training`, the performance "+6" (Composure) the old `gain_small` cut refused.
