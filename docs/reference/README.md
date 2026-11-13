# Reference material from the owner (2026-11-13)

Read-only knowledge for building and tuning the bot's decisions (M4 onwards). Nothing here is code the bot runs.

| What | Where | Use it for |
|---|---|---|
| **Trainee guide**, filled by the owner: all 115 Global trainees with running style, distance, surface, stat targets, training priority, skills to buy and skip, deck (main, budget and alternates), parents and sparks, extra races, notes with hidden events, and a "Grand Concert reference" sheet (stat caps, rating formula, rank thresholds, deck templates, lesson and song plan, stamina by distance, sources) | `data/trainee_guide.xlsx`; machine-readable copy `data/trainee_plans.json` (`tools/trainee_guide_to_json.py`) | The per-trainee plan M4 follows. The owner chose (2026-11-13) to treat all 115 as fair game: a blank "Use? (Y)" means yes, and only N excludes one. |
| **Game knowledge** (compiled 2026-11-03, Global client about 1.35.3): training, failure and energy formulas, scenarios (Grand Concert tokens and songs, Unity, Trackblazer, Grand Masters), the exact rating formula and rank thresholds, turn-by-turn career strategy, race mechanics, inheritance and skills, and a prioritised improvement list | `docs/reference/game-knowledge/` (10 notes plus `data/`: stat score table, rank thresholds, skill rating per SP for 742 Global skills, base training tables) | The M4 value function (score actions by rating gain), the failure and gain formulas, energy and race planning, skill buying. |
| **Umamusume Reference Document, Global Edition** by Erzzy (terms with Kireina), CC BY-NC | `docs/reference/umamusume-global-reference-document.txt` | Community strategy and mechanics: training strategy, required stamina, racing styles, skills, support cards, uma-specific tips, Team Trials and Champions Meeting. Banner reviews and tier lists in it are dated. |

## Cautions
- **Licences.** The game-knowledge zip also held AGPL-3 source (mee1080/umasim, Kotlin) and GPL-3 data (UmaTools), plus a master.mdb export script. They are kept outside the project, in the read-only reference library at `C:\Users\edede\uma_ref\D\game-knowledge-2026-11-03\`. CLAUDE.md's rule stands: GPL and AGPL code is ideas only, never copied. Note 07's remark that AGPL is "fine for a private bot" is not this project's rule unless the owner changes it.
- **Numbers.** These are community reverse-engineering and may be JP-tuned (umasim). Confirm against master.mdb or what the bot reads on screen before relying on them. The game's own data wins over any guide.
- **Old bot.** The game-knowledge notes refer to the owner's old UmaBot (`uma-data`, `rules v7`, `RunPlan`). Those names don't exist in this build; read them as ideas.
