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
These came from windowed frames; confirm on full-screen frames before relying on them.
