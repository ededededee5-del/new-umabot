# 03 · Career rating and rank: how the score works, and every known way to raise it

## 1. The formula (exact, confirmed by GameWith, umax-tools, UmaTools and UmaAi)
```
rating = Σ over 5 stats  stat_score[min(stat, scenario_cap)]          # data/stat_score_table.csv (0–2500, exact table)
       + unique_skill_level × (170 if uma is 3★+ else 120)            # Lv6 on 5★ = 1020
       + Σ over learned skills  grade_value × aptitude_multiplier      # data/skill_rating_global.csv (official grade_value, Global v1.35.3)
```
- Race wins, fans and goals give **no rating**. Only stats, the unique level and skills count.
- **Aptitude multiplier** for skills tied to a running style or distance (surface doesn't count): S/A ×1.1 · B/C ×0.9 · D/E/F ×0.8 · G ×0.7. "OR" conditions use the best aptitude, and "AND" conditions multiply (A+A = ×1.21).
- **○ → ◎ and white → gold:** only the higher version's score counts. If you already own ○, ◎ adds only the difference (example: Medium Straightaways ○ 217 → ◎ 262 adds 45).
- **Evolved skills** (scenario evolutions such as Singularity 461 → Laplace's Demon 508) add score for free.
- **Negative (purple/×) skills subtract** (−129 for most ×-skills, −174/−262 for worse ones). Removing one costs ~40 SP, which works out to about **+3.2 rating per SP**, better than almost any purchase.

## 2. Stat score: each point is worth more the higher the stat
| Range | Rating per stat point |
|---|---|
| 300→400 | 2.3 |
| 500→600 | 3.0 |
| 700→800 | 3.5 |
| 900→1000 | 4.3 |
| 1000→1100 | 5.4 |
| 1100→1200 | 6.7 |
| 1200→1300 | 8.5 |
| 1300→1400 | 9.8 |
| 1400→1500 | 11.1 |
| 1500→1600 | 12.4 |
| 1700→1800 | 15.0 |
Milestones: 600 = 1143, 1000 = 2635, 1100 = 3171, 1200 = 3841, 1500 = 6773, 1800 = 10884.
- **Rating does NOT halve stats above 1200**; races do. So above 1200, points are worth the most for rank and the least for racing. Where the scenario cap allows (Unity Wit 1800; Grand Concert Speed 1600 and Guts 1500; Grand Masters Speed and Power 1500), pushing past 1200 is the fastest rating gain in the game.
- Since the score is convex, **specialising beats spreading**: 3 stats at 1200 and 2 at 600 (≈ 13.8k) beats 5 at ~960 (≈ 12.3k).
- Stats above the scenario cap are wasted. Training past a cap gives nothing.

## 3. Skill points: what an SP is worth
- `data/skill_rating_global.csv` gives every Global skill's grade_value, base cost and rating/SP.
  White skills: median grade 180 for cost 160 → **~1.2 rating per SP** at full price (~1.3 with A aptitude).
  Gold skills: median 508 for 160, but you must also buy the white version, so roughly 1.6–3.0 per SP.
- Hint discounts: Lv1 10 %, Lv2 20 %, Lv3 30 %, Lv4 35 %, Lv5 40 %. Fast Learner (切れ者) adds 10 % (max 50 %). `cost = floor(base × (1 − discount))`.
  A Lv5-hinted white with Fast Learner is ~2.4 rating/SP.
- UmaAi (built for JP rating-maximisation) values **1 SP ≈ 2.0 rating** (2.2 with Fast Learner) as an average over a realistic shop. That's a good default.
- Compare with stats: +10 Speed at 1100 is about +67 rating, while +10 SP is about +20. **For rank, stat gains are worth 3–6× more than the same number of SP.**
  Exception: late-career SP that can only be spent on skills.
- Best SP sinks, in order:
  1. Remove ×/purple skills (~3.2/SP).
  2. Heavily hinted skills that match S/A aptitude.
  3. Cheap golds whose white you already own.
  4. Anything matching S/A aptitude.
  Avoid skills with a mismatched style or distance (×0.7–0.9). Some skills are bad value even at A. Studious has base 85 (94 at A) for 120 SP, about 0.7–0.8 rating/SP (video 3; confirmed in `data/skill_rating_global.csv`). Many cheap whites beat one expensive gold (Game8 example: 3 × 120 SP whites over one 360 SP gold).
- **When to buy:** after the last Inspiration (early April Senior) or at career end, so hints keep stacking and a late Fast Learner applies.
  Exception: *hint trimming*. Buy a hinted skill early so the same card can't hint it again, which steers its future hints to new skills (video 2).
  Also buy before a hard goal race if the career depends on it.

## 4. Unique skill level (170 per level at 3★+)
- Start level = stars (5★ = Lv5 and can reach Lv6). Level-ups come from fan checkpoints (60k early Feb, 70k plus green Akikawa bond early Apr, 120k late Dec Senior; dirt umas 40k/60k/80k) or scenario events (Trackblazer: Uma of the Year events with Akikawa bond and fan checkpoints).
- Inherited green sparks don't add level, but a parent's unique counts as a learned skill.

## 5. Rank thresholds (`data/rank_thresholds.csv`)
G 0 · G+ 300 · F 600 · F+ 900 · E 1300 · E+ 1800 · D 2300 · D+ 2900 · C 3500 · C+ 4900 · B 6500 · B+ 8200 · A 10000 · A+ 12100 · S 14500 · S+ 15900 · SS 17500 · SS+ 19200 ·
**UG 19600** (UG1 20000 … UG9 23400) · **UF 23900** · UE 28800 · UD 34400 · UC 40700 · UB 47600 · UA 55200 · US 63400 · Legend tiers from 76000 (LG).
White/green spark star odds also improve with rating: B–SS 45/50/5 % (1/2/3★), SS–UE 20/70/10 %, UE+ 17.5/70/12.5 % (uma.guide).

## 6. What a UG/UF run looks like (numbers from guides and videos)
- **Game8 UG recipe:** Speed 1200+, Power 1200+, Wit 1200+, Stamina ~600, Guts 600+; many skills matching style and distance; unique Lv6; a 2 Speed / 2 Wit deck; Power and Wit sparks; parents with many white skills.
- **MrDrPancakes "first UF" (Grand Concert):** pick a trainee with 20 % Speed growth plus Power or Wit growth (Power is better because Wit is easy from cards and Power gives more rating). The easy UF line is max Speed plus 1200+ Power (or 1200 Wit, but then Stamina and Guts must be higher).
  Checkpoints: end of Junior Speed 400+, Wit 250–300, Speed and Wit facilities Lv2–3. Classic summer Speed 600+, Wit 450–500, Power similar. End of Classic Speed 900, Power and Wit 600. Senior summer start ~1200 Speed, 800 Wit, 800 Power.
  Use off-stat clicks in summer and techniques for Stamina and Guts, since low Stamina and Guts cost rating. **4 songs fell short of UF; more songs and techniques would have reached it.**
- **mintyfreshbreath "SS → UG" (Trackblazer):** two ways in. (a) Brute-force stats: 3 maxed stats and many golds with 34–36 races. (b) 40+ races for the SP; 40 races is what turned SS19 into UG2.
  Checkpoints: before debut all stats ~200, one ~300. End of Junior ~300/300/300, one 400. End of Classic summer 600/600/600. End of Classic 700/700/700. Start of Senior summer 800 in three stats. End of Senior ~1000/950/950. The Twinkle Climax with 3 Master hammers gives about +70 each race.
  Race bonus must be ≥ 50 %. Run **every G1 the uma can**, including 5 in a row at the end of a year (the streak penalty resets at year end).
  Skip a G1 only for a rainbow worth ≥ 80 stats with items. Use the first shop: megaphone, carrots, energy. Pick sparks to fix *baseline* stats for the growth profile (e.g. 9★ Power when the deck has no Power).
  Look up top players' UG runs on uma.moe for the same uma and copy their race list, deck and sparks.
- **Tordil "Unity Cup rating" (video 4):** always race the 1st or 2nd team option (higher team rank → +50 all stats at top-5 league rank, +30 above 10th). Avoid races with ≥ 3 △/× aptitudes. Restart if you lose the first Unity race.
  Prioritise Spirit Bursts in Junior and Classic, Wit bonds first, then Riko to green. Use Riko recreation instead of Rest. Fix the team before Zenith (+9 all stats, +70 SP on a win).
- **TopCutTactics "Grand Concert to its limits" (video 2):** 2 Speed cards at 20 % Speed growth, 3 at 0 %. Click hinted cards early (+12 bond). Click Light Hello early for guaranteed mood. Prioritise the friendship songs and the SP-bonus songs. Keep the tokens the next priority song needs and carry tokens over. Don't buy energy songs early. Spend all tokens before the end of Senior (each technique = +5 SP). Use hint trimming. Result: UG8.
- **Erzzy:** each mood step is about ×1.16 on gains, so raising mood pays off if ~6 good turns follow. A G1 win at 35 % race bonus ≈ 13 stats + 60 SP for 15 energy.

## 7. Scenario-specific rank levers
| Scenario | Biggest rank levers |
|---|---|
| URA | Rainbows, facility levels via 4-use leveling, the 3 URA races, fan checkpoints for unique Lv6, Aoi fan reward |
| Unity Cup | Spirit and Extreme bursts (13+ → gold Lv3 hint, +40 stats, +40 SP), team rank → Lv5 facilities early, beat strengthened Zenith, Wit cap 1800 → push Wit past 1200 |
| Trackblazer | 35–40 races, race bonus ≥ 50 %, epithets, shop stat items (Scrolls/Manuals), 3 Master hammers in the Climax, megaphones and ankle weights on summer rainbows, Scholar's Hat late is often worse than hammers |
| Grand Concert | ≥ 3 songs per concert (Great Success +10 all), 18+ songs before GIRLS' LEGEND U, SP songs early, friendship songs, spend all tokens before the end (+5 SP per technique, +25 per song), Speed cap 1600 and Guts 1500 → push past 1200 |
| Grand Masters | Goddess Wisdom levels (≥ 3 each → hint; 12 total → Lv3 hint), win GUR/WBC/SWBC (+10/15/20 all, SP), Turk bursts make every card rainbow, Darley bursts push facilities above Lv5 |

## 8. Before the run starts
- **Trainee:** 5★ (unique Lv6 possible) with high growth in the stats your deck covers. Speed 20 % plus Power or Wit 10–20 % is ideal.
- **Deck:** standard is 2–3 Speed and 2 Wit plus the scenario Pal or link card. Race-bonus cards in Trackblazer. A Guts card helps the highest UG tiers (Game8). Cards with big *initial stats* matter in Trackblazer (SSR Fukukitaru gives +30 all).
- **Parents:** blue sparks for the stats the deck lacks (start stats and Inspiration stats); many white skill sparks (they hand out skills = rating); ◎ affinity (+3 per shared G1 win); the scenario spark.
- Borrowed parents give ≈ +63 at start vs ≈ +15 for your own (Erzzy).

## 9. How UmaBot should use this
1. **End-of-career skill buy = multiple-choice knapsack on `grade_value × aptitude_mult`** with hint and Fast Learner discounts, ○/◎ and gold groups, and ×-skill removal as items. Already implemented, so swap UmaTools values for the official `grade_value` from `data/skill_rating_global.csv`, or straight from master.mdb.
2. **Value function for training and events:** `Δrating ≈ Σ (stat_score[new] − stat_score[old]) + 2.0 × ΔSP` (2.2 with Fast Learner), capped at the scenario caps. Feed it the projected *end-of-career* stat, not the current one. A point that will land at 1150–1200 is worth ~6.7, and one at 700 only ~3.5.
3. **Goal "rank" vs goal "race":** the rating rewards stats past 1200 and any matching skill. Racing rewards Stamina to the requirement, Speed, then Power, and is halved past 1200. Keep a `plan.goal` switch (UmaBot already has `goal="parent"`; add `goal="rank"`).
4. Track the unique-level checkpoints (fans and Akikawa bond) as explicit sub-goals. Each level is +170.
