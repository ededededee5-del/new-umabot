# 06 · Inheritance (sparks, parents) and skill buying for races

## Sparks (uma.guide, umareference, Erzzy)
Sparks proc at career start and at the two **Inspiration events (early April, Classic and Senior)**.

**Base proc chance at 0 affinity** (1★/2★/3★): Blue (stats) 70/80/90 % · Pink (aptitude) 1/3/5 % · Green (unique) 5/10/15 % · Race white 1/2/3 % · Skill/scenario white 3/6/9 %.
`chance = base × (1 + affinity/100)`. Grandparents are roughly halved.
- Blue stat gain at an Inspiration: 1★ 1–10, 2★ 1–16, 3★ 1–28. At start: own parent ≈ +15, borrowed ≈ +63 (Erzzy).
- In Grand Concert, blue sparks also raise stat caps: 1★ +4, 2★ +9, 3★ +16 (max +48).
- Pink: before the run, raise an aptitude up to 4 steps (not to S). At an Inspiration, A → S is possible.
- Green: the parent's unique is learned at start (it counts as a skill for rating). A grandparent's needs an Inspiration proc.

**Affinity:** ◎ > 150, ○ 50–150, △ < 50. Base pair values, plus +3 for each G1 won by both. GameTora calculator: gametora.com/umamusume/compatibility.

**What a finished career generates:**
- Blue star odds by that stat's value: < 600 → 90/10/0 %; 600–1100 → 45/50/5 %; > 1100 → 20/70/10 %. Which stat is random; a high stat doesn't make it more likely.
- Pink: from A/S aptitudes, 20/70/10 %.
- White skill sparks: one per learned white skill (white version only), 20 % base +2.5 % per ancestor with it (◎ skills 25 %, gold 40 % +5 %).
- Race sparks: from G1 wins. Scenario spark: from the URA final win, any Unity race, or a Twinkle Climax win.
- Star odds for whites and greens improve with rating (B–SS 45/50/5; SS–UE 20/70/10; UE+ 17.5/70/12.5).
- You can reroll the sparks at the end of a run for TP (Erzzy).

**Second source (KB-B Part G, creators, 2026-11-17; `docs/reference/knowledge-base-2026-11-17/`):**
- Blue odds by final stat: < 600 → 90/10/0 %; **600–1099 → 50/45/5 %** (the line above has 45/50/5); ≥ 1100 →
  20/70/10 %.
- Each stat has about a 20% chance of being the one that sparks.
- So for parent farming, push the target stat to ≥ 600, ideally ≥ 1100.
- Pink: about 25% per A-aptitude, and about 20% for an A-affinity spark. Keep unwanted aptitudes below A in parents.
- White: about 20% per learned skill or G1 win, ◎ about 25%, a gold about 40% for its white. Skills shared across the
  lineage roll more often (about 20% → 35%).
- Blue start bonus per spark: 1★ +5, 2★ +12, 3★ +21 (KB-A Part 5).

**For a bot:** parent runs (`goal=parent`) want one 1100+ stat for a 3★ blue chance, A aptitudes in the target distance and style, many cheap white skills learned (each is a spark roll), G1 wins shared with the planned partner (affinity) and the scenario spark.
UmaBot's `game/parent.py` already covers most of this. Add the "> 1100 → 10 % 3★" rule and the white-skill count.

## Skill buying for racing strength (not rank)
- Pick one distance and one style with ≥ A aptitude. Style- or distance-tagged skills do nothing outside that condition.
- Gold recovery tiers for consistency (Erzzy):
  - Best: Swinging Maestro, Gourmand, Race Planner, Miraculous Step, Restless, Go-Home Specialist, Keen Eye.
  - Good: Indomitable, Sleeping Lion, Calm and Collected.
  - Usable: Breath of Fresh Air, Cooldown, Trackblazer, Serenity, Iron Will, Unruffled.
  - Too late: Adrenaline Rush, Relax.
- Team Trials "always activates" list: Corner Recovery ○, Straightaway Recovery, Triple 7s, Corner Adept ○, Homestretch Haste, Straightaway Adept, Corner Acceleration ○, Straightaway Acceleration, Prudent Positioning, distance savvy and corner/straight ○ skills.
  "Good": Shake It Out, Slipstream, Tail Held High, Groundwork, Playtime's Over, Highlander.
  Principle: quantity of skills that actually fire beats a few conditional ones.
- Skill tier list (TT/CM) with Score/SP: https://www.umareference.com/skills-spreadsheet and the Google Sheet https://docs.google.com/spreadsheets/d/1oB3eTvKqREtJDWJL0q80O_VjBcpOmRl5xE0z5fZKgFY.
  Top picks: Speed: Tail Held High, Uma Stan / Super Stan, Slipstream, Playtime's Over!. Accel: Slick Surge, On Your Left!, Head-On (Pace). Stamina: Corner Recovery, Swinging Maestro.
- Green (stat-boost) skills add about +40 (Lv1) or +60 (Lv2) to a stat in matching conditions. Usually low priority, but cheap rating.
- Recovery consistency vs Wit (Erzzy; e.g. at 600 Wit, 1 gold = 85 %, 2 of 3 gold = 93.9 %): see `05_race_mechanics.md` for the activation formula.
- Hidden guaranteed post-race skill hints: https://docs.google.com/spreadsheets/d/1RnkYfATh3-I9Y_HK_GK7-LEbk1wlvuGDtwDhBaCNZfY
- UmaTools acceleration-skill compatibility per character: `reference/umatools/` (the accel_skills data is in the UmaTools repo; daftuyda.moe/accel).
