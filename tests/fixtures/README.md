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

## Dialog fixtures (`dialogs/<dialog id>/`, M3 Task 5)

One frame per verified entry of `config/dialogs.yaml`, named `<session>-<frame id>.png` (PNG copies of labelled dev
frames, full-screen 1920x1080; `fields.dialog` in the dataset holds the same id). `rest_confirm` has two: golden-b
`f5af51ef2ada` with "Do not show again" ticked (green tick) and `6930fb7db822` unticked (grey tick, OK being pressed),
fact D1. `carat` and `career_menu` are copies of the windowed `screens/carat_dialog` and `screens/popup` frames.
`session_error` (golden-c `ba91f04f3c5c`) is the "Returning to Title screen due to inactivity." dialog.

## Button fixtures (`buttons/<screen>/`, M3 Task 6)

Frames of a screen state the classifier fixtures in `screens/` don't show, used only by
`tests/navigation/test_graph_catalogue.py` to find a graph edge's button on the screen it leaves. `concert/golden-c-8303e288a55a.png`
is the Grand Concert finale's concert screen ("Grand Concert" instead of "Concert": `grand_concert_button`).

`golden-d-*` come from golden round 3 (golden-d, a new Kitasan Black career, retired to dev 2026-11-13), added for
what it missed: two career-setup pages (`unknown`: Scenario Select with Next, Support Formation with Start Career!;
they carry the Home tab bar), the white Downloading screen and a small Now Loading over a dimmed screen (`loading`),
a tutorial event choice with no Effects button (`event_choice`); in `readers/turn`, turns 2 and 4 with "?" in the
concert box (no countdown, no performance panel yet) and turn 5, the first with the countdown; in
`readers/training`, the performance "+6" (Composure) the old `gain_small` cut refused.

Career start (`umabot run --new-career`, 2026-11-14): golden-d's two setup pages moved from `unknown` to their own
screens, plus the rest of the owner's Kitasan Black start: `screens/scenario_select`, `trainee_select`,
`legacy_select` (empty 284267, filled 99ca08), `support_formation` (Friends slot empty 19cfa3, Light Hello borrowed
6f3b6e), `borrow_card` (f2eeef, 4ff61d), `opening` (the opening scene, 7689a8, f159b3); `dialogs/new_scenario`,
`legacy_auto_select`, `deck_auto_select`, `career_start_confirm` (11aff0; 6a3a42 with the loading mark over its TP),
`skip_scene_confirm`, `quick_mode`. No frame yet: the Recover TP confirm (Toughness 30, OK/Cancel) and its "Used 1
Toughness 30" result, another scenario's Scenario Select page, a Trainee Select showing a trainee not in the plan.

`golden-e-*` come from golden round 4 (golden-e, the Kitasan Black career, retired to dev 2026-11-13): in
`screens/unknown`, the two Login Bonus pages (they carry the concert's fast-forward button) and the Uma Outing bonus (TAP
where a race placing shows it); in `readers/training`, d02d8c, where card 2's hint badge bounces up over card 1's bond
gauge. In `readers/turn`, `dev-d-57e0f4c3b94e`, `dev-d-ecb9de25aad7` and `dev-d-702b10e09db8` are URA Finale turns
("Finale Underway", FINISHED; Qualifier, Semifinal, Finals) from the owner's Maruzensky career.

`overlays/connecting`: golden-c 038486924a92 (lesson confirm with the Connecting badge), the template's source (M4 Task 7).

`readers/race_list` (M4.1 Task 11): the race list reader's frames, 12 of the 50 labelled in the dataset (`fans`, `race`, `grade`, `rows`, `goal`,
`locked`; the Kyoto list, golden-b 51f5615aca40, stays in `screens/race_list`, with dev-a 864c3dbbe5eb and cc43e16e06dd). They cover a Goal
ribbon with the other row greyed (dev-a bb57f3f73eda), the URA Finale (dev-d, golden-f 7e19e770a6d9), a dirt row, a long race, a second row selected
(golden-d 3782439cfc25) and three frames the reader must refuse: an "Enter race?" dialog fading in (golden-b b9a1debc061d, `settled: 0`), a list fading in
(golden-c ff17396b50dc, `settled: 0`) and confetti over a fan count (golden-b 560c30ef610b).

## End of the career and concert results (M4.1 Task 12)

All from the owner's Maruzensky career (dev-d) unless noted. `screens/career_complete/`: dev-d `a46490c89878` (Skill Pts 197)
and `eddeaf7e0af5` (Skill Pts 37, after the skills were bought), the Career complete screen: Skills, Complete Career
and Lessons under the Career Profile. `dialogs/complete_career_confirm/dev-d-ccb81a3eb878.png` is its Finish confirm
("Finish this Career playthrough?", Cancel and Finish, no checkbox, no carat). `readers/career_rank/dev-d-494168f9d1fc.png`
is the Career Rank screen (A, rating 11,416); it is also in `screens/result/` (its Next button makes it a result).
Two plain SUCCESS concert banners (golden-c `2c571e23b288`, golden-d `856fac7df25a`) are in `screens/result/`; no recorded
frame shows GREAT SUCCESS, so the great-success template is not cut yet.

## Grand Concert lessons (M4.2, R2)

`readers/lessons/`: PNG copies of 11 of the 74 labelled dev Lessons frames. dev-d `54bb0aba32e1` -> (Learn, the
confirm `readers/lesson_confirm/dev-d-eadb6e7e45e8.png`) -> `c8b3def58c13` is one recorded purchase at the end of the
owner's Maruzensky career (Composure Training Advanced Class, 24 Composure); dev-d `e0c13fcd235d` has two greyed cards;
dev-a `198d8963160d` three songs none affordable; golden-b `0223f81048b4` two learnable songs; golden-b `74ecd6027777`
every "Learnable!" mid-shimmer; golden-b `6cc3fa789449` an unaffordable card that is not greyed; golden-c `b858f11c1b22`
Precious Treasure Box. Three the reader must refuse: cards fading in (dev-a `adf16619b1a8`), cards dimmed under an
incoming confirm (golden-c `9b9c5feb83ad`), a confirm fading out (golden-c `49ad37f2e61d`).
`readers/lesson_confirm/`: a technique, a song (dev-a `4aa9a49f7f93`), an energy lesson (golden-b `ca5197fb0567`) and a
confirm still sliding in (dev-a `ee5b9c3abc43`, refused). Not recorded yet: the "Schedule this song?" dialog (the bot
taps only Learnable cards, so it should never open it) and a GREAT SUCCESS banner.


## menu_events/

Main-scenario menu events (no Effects button, no event banner), kept out of `screens/event_choice` so the per-screen template checks do not expect those. `dev-m4a-tutorial-menu.png`: the Grand Concert tutorial menu (live 2026-11-14); its last row, "That's all", leads to `dev-m4a-tutorial-are-you-sure.png`, where the top row ("Yep!") ends the event.

## A race watched because View Results is locked (dev-m4a, 2026-11-14 15:20-15:24)

The owner's walk after the live pause at turn 25 (G3 Shinzan Kinen; View Results locked until the account has the
race's trophy): `screens/paddock/dev-m4a-b3d589efdc81.png` and `golden-f-5562b32d101d.png` (locked View Results, padlock
at its left); `dialogs/unlock_requirements/` (what the locked button opens); `dialogs/race_playback/dev-m4a-3253e1c4aa5b.png`
(Landscape selected, "Do not show again" unticked, as it opens); `screens/loading/dev-m4a-3624f6cbaab7.png` (Tazuna's
Advice with Downloading); `screens/race_lineup/` (the runner list, Race!); `screens/race_view/` (title card, paddock
intro, the gate opening with the skip button hidden `bd070fae770e`, the race, the finish "1st"); `dialogs/trophy_won/`
(TROPHY WON!, First Win: Carats 30, Close: a reward, never a carat dialog; kept out of `screens/` because the carat
icon shows on it); `screens/popup/dev-m4a-0d846d81adfd.png` (Unlock Requirements); `screens/result/dev-m4a-37396715d681.png`
(the placings after the watched race).
`race_watch/`: frames only specific tests use: `dev-m4a-dd25db042860.png`, Race Playback fading out after OK with
Portrait selected (the radio read); `dev-m4a-75e1a1947b35.png`, TROPHY WON! with its Close being pressed (sparkles hide
the button; still named trophy_won).

## The skill list (M4.3, 2026-11-14)

`readers/skill_list/`: PNG copies of 10 of the 130 recorded skill-list frames. dev-d (Maruzensky) holds the owner's
three purchases: on race day before the URA Finale Qualifier, `db2e869aa7a5` (top of the list, 664 points) ->
`eccd05afa54b` (three rows for sale) -> `16c9f6823897` (Leader's Pride ticked: 502, Confirm lit) -> `331d72f93573`
(Moxie and Triple 7s ticked too: 162) -> the confirm `readers/skill_confirm/dev-d-956719f43c9e.png` -> Skills Learned
-> `cc384abd089e` (the three learned, Confirm dim); at Career complete, `9a1920273813` (197, no Skip/Quick bar) ->
`abf92f7af2f4` (Speed Eater ticked, 37 left, Pressure's '+' dimmed) -> `readers/skill_confirm/dev-d-968263176a47.png`.
golden-b `9e2e3857a83e` (Corner Adept ○ priced 162, Corner Recovery ○ ticked); golden-e (Kitasan Black)
`100cce6370bf` (top, her unique learned, a hint level 2 row) and `a7059865c350` (the bottom: the gold Lie in Wait sold
with its white, 126 + 180 = 306). `readers/skill_confirm/`: also golden-b `1602c34c5fe2` and golden-c `63dfe62d63b8`
(two and three skills).

## Recreation's partner picker (2026-11-14)

Recreation with a friend support card in the deck opens a partner list before the "Go on a fun outing?" confirm.
`screens/recreation_picker/`: the owner's frames golden-e `13f4abc196b8` (Kitasan Black: Riko Kashimoto and Light Hello
rows, 0 chevrons each, the trainee's row) and golden-f `9681b18c5ff2` (Light Hello at 1 chevron), and two frames copied
from AkiraVD/uma-autoplay (MIT, Copyright 2026 AkiraVD) `tests/fixtures/recreation/`: `akiravd-panel_riko_step3.png`
(one friend row, 3 of 5 chevrons) and `akiravd-panel_light_hello_complete.png` (a spent chain: greyed row, "Event
Complete!", takes no taps). Same Steam Global 1920x1080 layout. `dialogs/recreation_confirm/golden-e-e102fdb57aae.png`:
the confirm the owner's row tap opened, over the picker, its OK being pressed (sparkles hide OK; the checkbox shows).


## The Grand Concert finale (live 2026-11-14, turn 72; dev-m4a 17:09-17:18)

The live run paused on Confirm Playback (unregistered); the owner walked the rest. `dialogs/concert_playback/`:
`dev-m4a-34ce90a9f2c6.png` (Landscape selected, as it first opened), `dev-m4a-1dd386743fbe.png` (Portrait selected, the
second try: the game remembers it; also in `screens/dialog/`), `golden-c-cfb520457362.png` (an earlier finale,
Landscape). `screens/on_stage/` (ON STAGE!, Back bottom left: dev-m4a `72d5744ea662`, `f6b94a5a1d5f`; golden-c
`32155eef673e`, another costume). `screens/grand_live/` (the live in portrait, Photo and the menu only: `889a657982f6`
the stage, `641fbec9cbdc` a close-up, `f79979ff690e` the white outro, confidence 0.34). `screens/result/dev-m4a-78a7eb045195.png`
(GREAT SUCCESS, Next).

## After Finish (dev-d, the owner's walk from the Career Rank to Home)

`screens/sparks/dev-d-2b9653a7a158.png` (Sparks: Reroll Sparks, Confirm); `dialogs/sparks_keep/` and `screens/dialog/`
`dev-d-8bfee3ed1309.png` ("Keep this set of Sparks?"); `dialogs/career_summary/` and `screens/popup/` `dev-d-6f4ea5823c07.png`
(the trainee summary, Close); `dialogs/epithet/` and `screens/unknown/` `dev-d-57cb98bff1cf.png` (Epithet over the
trainee's scene: "Do not show again" reads unticked, Confirm!); `screens/result/dev-d-db7e45f37c6a.png` (the rank page,
Next), `dev-d-f2b74a481daf.png` (REWARDS with Next), `dev-d-05b5ce57f11c.png` (Event Reward, Next); `screens/rewards/`
(REWARDS pages with no Next yet: `7fa15e4ec27d` support cards, `ec8be9df4ee9` event points, `cdfd864c20ee` the last);
`dialogs/rewards_collected/`, `dialogs/career_complete_popup/` (Close, Edit Team), `dialogs/story_unlocked/` (all also
in `screens/popup/`); `screens/home/dev-d-cf304957c001.png` (Home after the career).

2026-11-20, live full-screen (run 20261120-142416-929b5803, career 6's afternoon resume): `dialogs/login_bonus/`
(the daily Login Bonus page after a game restart past the daily reset, and its next page) and
`dialogs/all_rewards_earned/` (the "ALL REWARDS EARNED!" popup after a story event's last Event Point reward, Close).

2026-11-26, live windowed (dailies run 20261126-045346-b42d618e, client 1291x726, scaled up to the reference frame
with `to_reference` as the bot does): `screens/home/live-20261126-045419.png`, `-050309`, `-051619` (Home with the side
Menu open, three different banners; the run read them as unknown, master prompt E3) and `dialogs/exit_game/` (Escape on
Home: "Exit Game", Cancel / OK).

2026-12-13 (E4): `screens/carat_dialog/live-20261115-225917.png` is a copy of `dialogs/recover_tp_list/`'s full-screen
Recover TP list (its Carats row and Use button): the carat guard's first full-screen real frame. A real carat-cost
confirm (OK/Cancel with a carat price) has still never been recorded; `dialogs/carat/` holds only the synthetic one.

## Other fixture folders

- [Event pages](event_pages/README.md)
- [Infirmary](infirmary/README.md)
- [Stillness](stillness/README.md)
