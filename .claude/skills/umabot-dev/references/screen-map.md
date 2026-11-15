# Screen map (1920×1080 reference frame)

Source of truth for templates: `assets/templates/templates.toml`. This page explains them.

## Templates

| Template | Box (x, y, w, h) | Found on | Notes |
|---|---|---|---|
| `hdr_career` | 152, 4, 95, 24 | career_turn, event_choice, event_dialogue | header label "Career"; weakest true match 0.894 (event screens) |
| `hdr_training` | 152, 4, 95, 24 | training_preview | header "Training" |
| `hdr_learn` | 152, 4, 95, 24 | skill_list | header "Learn" (false matches up to 0.768) |
| `hdr_lessons` | 152, 4, 95, 24 | lessons | Grand Concert Lessons |
| `rest_button` | 290, 800, 120, 80 | career_turn | Rest button art, constant |
| `effects_button` | 725, 820, 108, 36 | event_choice | "Effects" on the dialogue box, only when a choice is offered |
| `event_banner` | 245, 172, 155, 22 | event_choice, event_dialogue | "Support Card Event" label only (other event types need their own) |
| `close_button` | 436, 968, 234, 58 | carat_dialog, popup | search = whole game view (dialogs vary in height) |
| `carat_icon` | 288, 118, 72, 72 | carat_dialog | Recover TP "Carats" row icon; search = whole game view |
| `continue_career_title` | 466, 258, 174, 32 | continue_career | dialog title |
| `home_team_rank` | 276, 22, 94, 24 | home | "TEAM RANK" label |

## Detection order (`umabot/screens/detect.py`)

CARAT_DIALOG → CONTINUE_CAREER → POPUP → EVENT_CHOICE → TRAINING_PREVIEW → SKILL_LIST → LESSONS → CAREER_TURN
→ EVENT_DIALOGUE → HOME → UNKNOWN. The carat check stays first.

## Known regions

| Region | Box | Read with |
|---|---|---|
| Game view | 150, 0, 810, 1080 | carat OCR fallback (multiline) |
| Choices panel options | 1060, 290, 580, 340 | `read_text(..., multiline=True)` |
| Speed value | 310, 722, 52, 36 | `read_int(..., 0, 2000)` |
| Skill Pts | 762, 724, 66, 36 | `read_int(..., 0, 9999)` |
| Stats row (labels, values, caps) | 270, 700, 570, 70 | multiline gives Speed/Stamina/Power/Guts/Wit, values, "/cap" |

## Career turn screen buttons (approximate centres, reference frame)

Rest ≈ (350, 840), Training ≈ (555, 840), Skills ≈ (757, 840), Infirmary ≈ (345, 960), Recreation ≈ (483, 960),
Lessons (Grand Concert) ≈ (622, 960), Races ≈ (762, 960), Skip ≈ (565, 1052), Quick ≈ (703, 1052), menu ≈ (893, 1040).
Measured on full-screen dev frames (2026-11-13): the label centres are Training (555, 856), Skills (756, 856),
Recreation (483, 977), Infirmary (343, 975), Lessons (623, 974), Races (761, 978). Summer camp has a 3-button lower
row: Infirmary, Lessons (x ≈ 552) and Races (x ≈ 713), and "Rest & Recreation" where Rest is. The trainee's chibi
sits on the Training and Races buttons, so their templates are the labels only (Races: the label's lower part).

## Screen graph buttons (M3 Task 6, `config/graph.yaml`)

Every edge of the graph taps one template, a fixed point or a training facility. The templates (label text, cut from
full-screen dev frames; numbers in `templates.toml`):

| Template | Box (x, y, w, h) | Screen (edge) | Notes |
|---|---|---|---|
| `career_button` | 688, 913, 134, 30 | home (`open_career`) | "CAREER" while a career is in progress; Home after a career ended draws a smaller one (not found) |
| `resume_button` | 645, 761, 86, 28 | continue_career (`resume_career`) | not found while Resume is pressed (sparkles) |
| `training_button` | 498, 842, 114, 28 | career_turn (`open_training`) | |
| `skills_button` | 718, 842, 76, 28 | career_turn (`open_skills`), race_day (`race_day_skills`, x 314 y 920) | one search box over both |
| `lessons_button` | 574, 960, 98, 28 | career_turn (`open_lessons`) | also summer camp (x 503) and race day (x 704); the locked "?" before the debut is not found |
| `recreation_button` | 427, 963, 112, 28 | career_turn (`recreation`) | none in summer camp |
| `infirmary_button` | 300, 961, 86, 28 | career_turn (`infirmary`) | matches the greyed button too: the edge has guard `infirmary_active` |
| `races_button` | 726, 966, 70, 24 | career_turn (`open_races`) | threshold 0.80 (summer camp 0.83); matches the locked button too |
| `race_day_race` | 507, 924, 86, 24 | race_day (`race_day`) | the middle of "Race!" ("URA Finale" overlaps its top) |
| `race_list_race` | 522, 898, 62, 30 | race_list (`enter_race`) | opens the race-entry dialog (its own Race is `race_button`) |
| `skills_confirm` | 508, 898, 92, 30 | skill_list (`open_skill_confirm`) | greyed and inert until skills are picked |
| `lesson_cost` | 282, 368, 126, 22 | lessons (`pick_lesson`, top) | "Performance Point Cost" on each card, 230 px apart; threshold 0.80 |
| `choice_row` | 274, 618, 44, 46 | event_choice (`choose_top`, top) | each choice's left end; choices 111 px apart |
| `concert_button` | 622, 920, 122, 34 | concert (`concert_start`) | |
| `grand_concert_button` | 592, 918, 176, 30 | concert (`grand_concert_start`) | the finale only |
| `concert_lessons` | 370, 920, 106, 34 | concert (`concert_lessons`) | |

Watching a race whose View Results is locked (live 2026-11-14; dev-m4a): the paddock's padlock `lock_view_results`
(378, 952, 22, 25) makes the race flow take `watch_race` (`paddock_race`, 612, 975, 62, 30) instead of `view_results`
(whose `unlocked` guard refuses the locked button); Race Playback (registry `race_playback`: `playback_portrait`
620, 433, 128, 50, its radio 50 px to the left, selected before OK; "Do not show again" left unticked); the runner
list `race_lineup` (`lineup_race`, 522, 975, 64, 26: `start_race`); the portrait race `race_view` (anchor `race_photo`
728, 1008, 42, 50; `race_skip` 806, 1016, 38, 36 tapped until the result, hidden while the gate opens); TROPHY WON!
(`trophy_won` 470, 236, 210, 52), a reward popup that GIVES carats: registry kind `reward`, Close only.

The Grand Concert finale (live 2026-11-14, turn 72; dev-m4a 17:09-17:18, golden-c, golden-f): the concert confirm
(`concert_start`, with a "Skip the Grand Concert cutscene" box left as it is) `opens` Confirm Playback (registry
`concert_playback`, named by `confirm_playback_title` 456, 331, 196, 34 because its title band sits under the dimmed
Confirmation's; `concert_portrait` 620, 587, 128, 50, radio at (590, 612), selected before OK; the Race Playback
template scores 0.76 there). A short cutscene, then `on_stage` (`on_stage_button` 472, 572, 156, 90; its Back returns
to the dialog and is never tapped), a loading screen, `grand_live` (anchor `live_photo` 805, 1005, 46, 48; ANIMATED;
no skip: the policy holds ~2 min), GREAT SUCCESS (`concert_great_success` 272, 258, 212, 70) with Next.

After Finish (dev-d, the Career Rank to Home): Career Rank (result) Next; `sparks` (`reroll_sparks` 348, 966, 150, 32,
never tapped; `sparks_confirm` 636, 976, 94, 34: `keep_sparks`) -> "Keep this set of Sparks?" (registry `sparks_keep`,
its Confirm at the same place) -> the trainee summary popup (`career_summary`, `summary_tabs` 505, 450, 285, 30;
Close) -> the trainee's scene -> Epithet (`epithet`, on an unknown frame: title "Epithet" + `epithet_confirm` 504,
979, 100, 34; box unticked, then Confirm!) -> the rank page (result) Next -> REWARDS pages (`rewards_title` 350, 18,
395, 70: `rewards` while the counters run, no Next; `rewards_next` taps (555, 995) after two holds) -> Rewards
Collected (Close) -> Event Reward (Next) -> Career Complete (Close; never Edit Team) -> Story Unlocked (Close) ->
loading -> Home (Done).

The skill list (M4.3, `umabot/perception/readers/skills.py`, `SkillsFlow`): `skill_plus` (782, 618, 32, 34; `min_mean`
140 leaves out the dimmed '+' of a row the points can't pay for) is tapped by `skill_plus_1..4` (n-th from the top,
a '+' cut by the list's top edge counts); `skill_obtained` (712, 474, 62, 17) marks learned and ticked rows (ticked:
the '-' beside it is lit). Rows are 156 px apart; name line 42 px above the '+' box, cost (712, +0, 64, 34), "Hint
Lvl N" (692, -42 from the name, 105, 19). Skill Points (690, 336, 140, 38). Scrollbar thumb x 838-842 on a track
y 404-866 (top: thumb starts at 404; bottom: it ends at >= 853). Confirm label (508, 898, 92, 30) mean grey: dim 113,
lit 180+. `skill_scroll_down` / `skill_scroll_up` are drags (520, 760) <-> (520, 470), ~2 rows. The confirm lists the
ticked skills on slots 153 px apart from y 116 (Learn button at y 983).

Older templates the graph also taps: `rest_button`, `rest_rec_button`, `menu_button`, `back_button` (training, skills,
lessons, race list), `predictions`, `view_results`, `tap_prompt`, `next_button` and `next_chibi` (two Next buttons on
`result`), `concert_ff`. Fixed points: the title (555, 700); event text (555, 905), inside the text box on 293/296 dev
event frames and, if a tap falls through, between the turn screen's buttons (never on Rest, Recreation or Infirmary).
Turn-screen templates are also found behind a Rest/Recreation dialog (dimmed): harmless, the navigator only taps on
the edge's own screen.
