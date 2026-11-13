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
