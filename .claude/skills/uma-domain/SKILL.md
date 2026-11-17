---
name: uma-domain
description: Umamusume Pretty Derby (Global) game knowledge for UmaBot. Use whenever writing, reviewing or debugging game logic — training choices, events, races, skills, scenarios, Champions Meeting, career rank, legacy/sparks — or when a game term or rule is unclear.
---

# Umamusume domain knowledge (UmaBot)

## Rules of evidence
1. Priority of truth: our own run logs (run DB) > versioned catalogs in `data/catalog/<date>/` (scraped from GameTora) > this file. If they disagree, fix this file.
2. Target is the **Global (English)** server. JP mechanics often differ or arrive later; never assume JP behavior without a Global source.
3. Never hardcode game data (stats, events, skills, races, cards) in code. Missing data → extend the scraper/catalog, then use it.
4. Anything marked (verify) must be confirmed against a source or logs before code depends on it.

## Career basics
- Three years (Junior, Classic, Senior) + scenario finale; roughly 70–78 turns depending on scenario. Always read the turn/date from screen; never count turns yourself.
- Turn actions: Train (Speed, Stamina, Power, Guts, Wit), Rest, Recreation, Infirmary, Race, plus scenario actions.
- Mood (Awful → Great) multiplies training gains. Energy drives failure %, which the game shows on each training — read it, don't compute it.
- Conditions: good (e.g., Charming, Fast Learner) and bad (e.g., Night Owl, Slacker, Migraine). Bad conditions are cured at the Infirmary; treat them as costly.
- Goals: mandatory race/fan objectives per trainee; failing a goal ends the career. Alarm clocks retry a lost race.
- Summer camp turns (Classic and Senior summer) give boosted training; plan energy to arrive full.

## Support cards & training
- Card types: Speed, Stamina, Power, Guts, Wit, Friend, Group. Deck = 6 cards (5 own + 1 borrowed friend/guest card).
- Cards appear on facilities each turn; specialty priority biases them toward their own facility.
- Bond gauge: blue → green → orange → max. Friendship (rainbow) training triggers when an orange+ card is on its own specialty facility (bond ≥ 80) (verify thresholds against logs).
- Hint "!" on a card = skill hint (discount levels) + extra bond.
- The game shows each training's stat gains before you pick: OCR these as the primary signal; formulas are only for simulation/lookahead.
- Stat caps vary by scenario (e.g., 1200 per stat in Unity Cup). In races, stat above 1200 has reduced (halved) effect (verify current Global rule).

## Skills
- Skill points (SP) come from training, races and events. Hint levels discount cost.
- White skills; gold skills require their white version first; ○ → ◎ upgrade chains; single-circle skills can't be re-bought. Unique skill comes with the trainee; inherited uniques come from parents' green sparks.
- Skill value depends on track (distance, corners, slopes), running style and timing — value via the race simulator (`sim/`), not intuition.

## Aptitudes & legacy
- Aptitudes graded G → S for surface (Turf/Dirt), distance (Sprint/Mile/Medium/Long) and style (Front Runner/Pace Chaser/Late Surger/End Closer). Race only at A+ unless config allows.
- Legacy: 2 parents (+ their parents). Sparks: blue = stats, pink = aptitudes, green = unique skill, white = skills/races/scenario. Inspiration events fire at fixed points.

## Racing
- In-career races auto-play; the bot chooses races, skips animations, reads results and decides on alarm-clock retries.
- Consecutive races carry penalty risk (verify current Global behavior); the race scheduler must account for it.

## Scenarios on Global (verify the current list on GameTora before each milestone)
- URA Finale, Unity Cup (Aoharu), Make a New Track (MANT), Our Grand Concert (Grand Live). Next expected: Grand Masters.
- Each scenario plugin lives in `policy/scenarios/<name>/` and owns its extra state and actions.

## Champions Meeting (CM)
- Tournament vs other trainers' 3-uma teams; only one of your 3 needs to win a race. Rounds → finals (one race decides rewards).
- League (Open vs Grade) is chosen in the selection window and locks when Round 1 starts. Open League's rank limit changed in 2026 (A+ or lower) — re-read the current rule every CM.
- Track conditions per CM: course, surface, distance, direction, season, weather, ground. Fetch from GameTora's CM page; store as `CMSpec`.

## Career rank / rating
- Final rating = evaluation points from stats (non-linear per stat) + learned skills. Use the rank table in the catalog; never hand-code thresholds.
- Modes: `rating` maximizes evaluation points; `cm` maximizes simulated race performance on the CM track. Same engine, different utility weights.

## Glossary (code name → game term)
`bond` friendship gauge · `rainbow` friendship training · `hint` skill hint · `sp` skill points · `spark` legacy factor · `veteran` finished trainee · `deck` 6-card support set · `cm` Champions Meeting · `tp` training points.

## Sources
- GameTora (select the Global database): https://gametora.com/umamusume
- Umalator / VFalator race simulator (Global): https://kachi-dev.github.io/uma-tools/umalator-global/
- uma.guide, Game8 and Prydwen guides for scenario strategy.

## Owner's reference material (2026-11-13; index: `docs/reference/README.md`)
- **Per-trainee plans:** `data/trainee_guide.xlsx` (the owner edits it) → `data/trainee_plans.json` (`tools/trainee_guide_to_json.py`).
  - All 115 Global trainees for Grand Concert: style, distance, surface, stat targets, training priority, skills to buy and skip, deck, parents, extra races (hidden events, fan thresholds), notes.
  - Its "Grand Concert reference" sheet holds the stat caps, rating formula, rank thresholds, deck templates, the lesson and song plan, and stamina by distance.
  - "Use? (Y)": the owner said (2026-11-13) all 115 are fair game; only an N excludes a trainee.
- **Formulas and strategy:** `docs/reference/game-knowledge/`.
  - Training, failure and energy formulas.
  - The exact rating formula: `data/stat_score_table.csv`, `rank_thresholds.csv`, and `skill_rating_global.csv` (rating per SP).
  - Grand Concert and other scenario notes, turn-by-turn strategy, race mechanics, inheritance.
- **Grand Concert playbook:** `docs/reference/grand-concert-playbook.md`, built from 5 guide videos, 3 UG runs, the guide and the game knowledge. It has rule ids GC-*, confidences, checkpoint targets for S/S+, a conflicts table and the new screen readings M4 needs. Video notes are in `docs/reference/videos/`.
- **Community guide:** `docs/reference/umamusume-global-reference-document.txt` (Erzzy's Global reference, CC BY-NC). Strategy, required stamina, racing styles, skills, uma-specific tips. Its banner and tier sections are dated.
- **Knowledge bases (2026-11-17):** `docs/reference/knowledge-base-2026-11-17/`.
  - A holds rules plus master.mdb data appendices D1–D14 (search by `## D<n>`). B holds creator rules, including
    the Grand Masters playbook.
  - Its README lists what already matches the repo and the known errors (D4 rest rows, B's summer rest, D10
    affinity).
- Treat all of these as (verify) evidence under the rules of evidence above. The game's data (master.mdb) and our own logs win. Formulas may be JP-tuned.
- The simulator source that came with the game-knowledge zip is AGPL/GPL and lives in `C:\Users\edede\uma_ref\D\game-knowledge-2026-11-03\`: ideas only.
