# UMAMUSUME: PRETTY DERBY — COMPLETE BOT KNOWLEDGE BASE (Global server)

Version: 2026-11-17 · Target: Global/Steam client (current scenario era: **Our Grand Concert**) · Goal: fully automated careers that score **UG (≥19,600) or higher**, plus Champions Meeting–ready builds.

This file has two halves:

- **Parts 0–9 (the brain):** game mechanics, exact formulas, scoring math, scenario playbooks, and a turn-by-turn decision algorithm written so a bot can implement it.
- **Part D (the data):** machine-readable tables pulled from the Global `master.mdb` (snapshot 2026-09-07) and current community datasets (2026-11-08 to 11-17): every rank threshold, scenario cap, base training value, race on the career calendar, trainee (aptitudes, growth, unique skill, career goals), support card (effects for each limit break, unique effect, hint skills), skill (cost, rating value, activation condition), epithet, affinity data, Trackblazer shop item, Grand Concert lesson, course geometry, and training-event choice outcomes.

**Size note for the reading agent:** this file is ~930 KB (~250k tokens). Read Parts 0–10 in full (the first ~480 lines). Treat Part D as a database: search it by section header (`## D1` … `## D14`), by trainee name, card id, skill id or race name instead of loading it all at once, or parse it programmatically into the bot.

Conventions: "Spd/Sta/Pow/Gut/Wit" = Speed/Stamina/Power/Guts/Wit (JP: 賢さ/Wisdom/Int). Turns are numbered 1–78 (Part D1). "Rainbow" = friendship training. "LB" = limit break, "MLB" = max limit break (LB4). "SP" = skill points. Styles: Front (逃げ/Nige), Pace (先行/Senko), Late (差し/Sashi), End (追込/Oikomi). Distance classes: Sprint ≤1400 m, Mile 1401–1800, Medium 1801–2400, Long ≥2401.

---

## PART 0 — HOW THE BOT SHOULD USE THIS FILE

1. **Prefer live data over this file.** The UmaBot setup already has Hachimi Edge + CarrotBlender (packet capture). The server's career responses contain the full state the bot needs: turn, energy, mood, stats, SP, facility levels, each card's placement and bond, hint flags, failure rates, conditions, fans, and scenario-specific state. Use packet data as the ground truth and use this file for the *meaning* of that data and for *decisions*.
2. **Use the local master.mdb for anything newer than this file.** Windows path: `%USERPROFILE%\AppData\LocalLow\Cygames\Umamusume\master\master.mdb` (SQLite, read-only). Key tables (all used to build Part D):
   - `card_data` (trainee: `talent_speed/stamina/pow/guts/wiz` = growth %, `running_style`), `card_rarity_data` (per-star base stats + aptitudes; 1=G … 7=A, 8=S), `available_skill_set` (awakening skills).
   - `skill_data` (`grade_value` = rating points, `rarity`, `condition_1/2`, `ability_type_*`, `float_ability_value_*`, `tag_id`), `single_mode_skill_need_point` (SP cost), `text_data` (category 47 = skill name, 48 = description, 4/5 = trainee card name, 6 = character name, 75 = support name, 28 = race-instance name, 130/131 = epithets).
   - `support_card_data`, `support_card_effect_table` (per-level values; `-1` = unchanged, interpolate linearly between breakpoints), `support_card_unique_effect`, `single_mode_hint_gain` (hint skill pool per card).
   - `single_mode_training_effect` (base training gains per scenario, command 101 Spd / 105 Sta / 102 Pow / 103 Gut / 106 Wit; 601–605 = summer camp), `single_mode_training` (`failure_rate` base constants), `single_mode_scenario` (cap increases over 1200), `single_mode_rank` (rank thresholds), `single_mode_turn` (turn calendar).
   - `single_mode_program` + `race_instance` + `race` + `race_course_set` (career race calendar), `single_mode_fan_count` (fans by placing), `single_mode_route` + `single_mode_route_race` + `single_mode_race_group` (career objectives).
   - `succession_relation` + `succession_relation_member` (affinity), `succession_factor` + `succession_factor_effect` (spark effects).
   - Scenario tables: `single_mode_free_*` (Trackblazer), `single_mode_live_*` (Grand Concert), `single_mode_aoharu_*`/`single_mode_team_*` (Unity Cup).
3. **Read the failure rate and stat gains from the game, don't recompute them.** The client shows the exact predicted gains and failure % per facility, so take them from the packet/UI. The formulas in Part 4 are for planning (lookahead, deck choice, simulation), not for replacing displayed numbers.
4. **Score everything in one currency: expected final rating points (Part 2) and a "must-win" constraint (career objectives).** A career that misses an objective ends early and scores badly, so objectives are hard constraints and rating is the objective function.

---

## PART 1 — GLOBAL SERVER STATE (as of 2026-11-17)

| Scenario | Global release | Stat caps Spd/Sta/Pow/Gut/Wit | Scenario spark (inheritance) | Notes |
|---|---|---|---|---|
| URA Finale | Launch; reworked 2026-07-01 | 1400 / 1400 / 1400 / 1400 / 1400 | Spd + Sta | Buffed base training values; **Happy Meek duels** (+4 cap, stat, 30 SP, +4 max energy per win) |
| Unity Cup (Aoharu) | 2025-11-06; overhauled 2026-07-01 | 1300 / 1300 / 1300 / 1300 / 1800 | Pow + Wit | Team races at turns 24/36/48/60, finals turn 72; Spirit Bursts; facility level = team rank |
| Trackblazer (MANT) | 2026-03-12 | 1200 / 1900 / 1200 / 1200 / 1500 | Sta + Gut | No race objectives except Grade-Point goals; shop items; rivals; Twinkle Star Climax |
| **Our Grand Concert (Grand Live)** | **2026-07-22 (current)** | **1600 / 1300 / 1300 / 1500 / 1300** | Spd + Gut | Performance tokens → lessons/songs; concerts every 6 months; scenario link: Silence Suzuka, Agnes Tachyon, Smart Falcon, Mihono Bourbon, Light Hello |
| Grand Masters (JP 2023-02) | Not yet on Global; the community expected it around Nov 2026 | JP: 1500 / 1400 / 1500 / 1300 / 1300 | Spd + Pow | Goddess fragments → Wisdom; GUR/WBC/SWBC year-end races (see Part 6.5) |

- Caps are `1200 + single_mode_scenario.max_*` (Part D3). **Every stat point gained above 1200 is halved** (floored) when added, and stats above 1200 are halved again inside the race simulation (1600 Speed races like 1400).
- Newest trainees in the data: Mejiro Ryan, Ines Fujin (Part D6 has all 115 Global outfits). Newest supports: Marvelous Sunday, Biko Pegasus, Hishi Akebono. Global features present: Independent Training (auto mode, since 1.5 anniversary), Spot Struggle / Dueling / Runaway race mechanics (since 2025-11-11), Stamina Limit Break (stamina >1200 bonus on races over 2100 m), Happy Meek duels.
- **Best scenario for rating right now: Grand Concert.** It has the highest Speed/Guts caps, a large SP income (every lesson gives SP, plus concert SP), +10 all-stat Great Success concerts and stat-cap uncaps from sparks. Trackblazer is second (huge Stamina/Wit overflow and item-driven stat spikes, but it needs heavy racing and its race RNG is high). Unity Cup is strong for Wit-heavy builds (1800 Wit cap). URA Finale is the easiest and safest but has the lowest ceiling. Most UG examples on Global today come from Grand Concert or Trackblazer.

---

## PART 2 — FINAL CAREER RATING ("evaluation points") — EXACT MATH

**Total rating = Σ stat_score(stat_i) + unique_bonus + Σ skill_rating.** Race wins, fans, titles and sparks add **nothing** directly. They matter only through the stats, SP and unique level they produce.

### 2.1 Rank thresholds (exact, `single_mode_rank`)

G 0 · G+ 300 · F 600 · F+ 900 · E 1300 · E+ 1800 · D 2300 · D+ 2900 · C 3500 · C+ 4900 · B 6500 · B+ 8200 · **A 10000** · A+ 12100 · **S 14500** · S+ 15900 · SS 17500 · SS+ 19200 · **UG 19600** · UG1 20000 · UG2 20400 · UG3 20800 · UG4 21200 · UG5 21600 · UG6 22100 · UG7 22500 · UG8 23000 · UG9 23400 · **UF 23900** · UF1 24300 … UF9 28300 · **UE 28800** … UD 34400 … UC 40700 … UB 47600 … UA 55200 … US 63400 … US9 71400. The full list is in Part D2.

### 2.2 Stat score (per stat, summed over 5 stats)

Piecewise-linear lookup. Within 0–1200 the rate is constant inside each 50-point block, and above 1200 it is constant inside each 10-point block, so linear interpolation between these anchors is accurate to about ±1:

| Stat | Score | Stat | Score | Stat | Score | Stat | Score |
|---|---|---|---|---|---|---|---|
| 0 | 0 | 550 | 993 | 1100 | 3171 | 1650 | 8681 |
| 50 | 25 | 600 | 1143 | 1150 | 3501 | 1700 | 9383 |
| 100 | 66 | 650 | 1298 | **1200** | **3841** | 1750 | 10117 |
| 150 | 116 | 700 | 1463 | 1250 | 4249 | 1800 | 10884 |
| 200 | 181 | 750 | 1633 | 1300 | 4688 | 1850 | 11684 |
| 250 | 261 | 800 | 1808 | 1350 | 5160 | 1900 | 12516 |
| 300 | 352 | 850 | 2004 | 1400 | 5665 | 1950 | 13382 |
| 350 | 457 | 900 | 2209 | 1450 | 6203 | 2000 | 14280 |
| 400 | 577 | 950 | 2419 | 1500 | 6773 | | |
| 450 | 707 | 1000 | 2635 | 1550 | 7377 | | |
| 500 | 847 | 1050 | 2895 | 1600 | 8013 | | |

**Marginal rating per displayed stat point:** 0.5 (at 0) · 1.6 (200) · 2.6 (400) · 3.1 (600) · 3.9 (800) · 4.2 (900) · 5.2 (1000) · 6.6 (1100) · **8.2 (1200)** · 9.4 (1300) · 10.8 (1400) · 12.1 (1500) · 13.4 (1600) · 16.0 (1800).
Above 1200 a *trained* point is worth half of that (gains are halved). Example: at 1300, one raw training point = 0.5 displayed = 4.7 rating, which is still more than a raw point on a stat sitting at 700 (3.4).

**Consequence (the core UG insight):** the score curve is convex, so **concentrate**. Pushing one or two stats deep past 1200 beats spreading evenly, *as long as* the race objectives are still met. All five stats at 1200 = 19,205 (SS+), and that is the classic "all-SS" path.

```python
STAT_ANCHORS = {0:0,50:25,100:66,150:116,200:181,250:261,300:352,350:457,400:577,450:707,500:847,
 550:993,600:1143,650:1298,700:1463,750:1633,800:1808,850:2004,900:2209,950:2419,1000:2635,1050:2895,
 1100:3171,1150:3501,1200:3841,1250:4249,1300:4688,1350:5160,1400:5665,1450:6203,1500:6773,1550:7377,
 1600:8013,1650:8681,1700:9383,1750:10117,1800:10884,1850:11684,1900:12516,1950:13382,2000:14280}
def stat_score(x):
    x = max(0, min(2000, int(x))); lo = (x // 50) * 50; hi = min(2000, lo + 50)
    a, b = STAT_ANCHORS[lo], STAT_ANCHORS[hi]
    return a + (b - a) * (x - lo) / 50 if hi != lo else a
def marginal_rating_per_raw_point(x):          # value of +1 raw training point on a stat at x
    disp = 0.5 if x >= 1200 else 1.0
    return (stat_score(x + 10) - stat_score(x)) / 10 * disp
```

### 2.3 Unique skill bonus

`unique_bonus = unique_level × (170 if trainee is ★3+ else 120)`. Unique level starts at 1 (★3), 2 (★4) or 3 (★5), and up to **+3** more comes from in-career level-up events. Max: ★3 → Lv4, ★4 → Lv5, ★5 → Lv6 (= 1,020 points). **Use ★5 (fully awakened) trainees for UG attempts.** That is +510 points versus ★3 before the career even starts. An *inherited* unique skill (from a parent's green spark) is scored like a normal white skill, which is low, so don't buy it for rating unless it's cheap or needed in races.

Unique level-up events by scenario:
- **URA / Unity Cup / Grand Concert / Grand Masters:** fan checks at Senior Early Feb (60,000), Senior Early Apr (70,000), and Senior year-end (120,000). High-dirt/low-turf trainees such as Haru Urara and Smart Falcon need 40k/60k/80k instead. URA, Grand Concert and Grand Masters also need a 3-bar (green) bond with Chairman Akikawa (Yayoi) for the April check. Unity has no Akikawa requirement.
- **Trackblazer:** "Umamusume of the Year" selection each late December (Junior, Classic, Senior), based on Akikawa bond (Junior: blue 1 bar, Classic: blue 2 bars, Senior: green 3 bars) plus fans and wins. Each selection gives +1 unique level and a Glittering Star hint.

### 2.4 Skill rating

Each learned skill adds `grade_value` (Part D8 "Grade"):
- Typical white skill ≈ 174–217 (median 180). Typical gold ≈ 334–633 (median ≈ 508). Gold rating *replaces* its white prerequisite's rating (you pay for both, but the white's value is absorbed), so judge the gold by `gold − white`.
- **Aptitude multiplier** for skills with a distance/style condition (tag 101–104 or 201–204): your aptitude in that category gives ×1.1 for S/A, ×0.9 for B/C, ×0.8 for D/E/F, ×0.7 for G. Skills without such a condition use ×1.0. So **always buy distance/style skills that match your trainee's A-rank categories**, because you get 10% extra rating even if they never fire.
- Negative ("purple") skills subtract: −129 / −174 / −262 (some −500). Clear them whenever the cost is low (curing cost is in SP).
- SP cost after hints: `floor(base_cost × (1 − hint_discount − fast_learner))`. Hint discount by hint level: Lv1 10%, Lv2 20%, Lv3 30%, Lv4 35%, Lv5 40%. Fast Learner (切れ者) adds another 10%.
- **Rating per SP:** white ≈ 180 rating / 110–170 SP ≈ 1.1–1.6 rating per SP (≈ 1.5–2.4 with a Lv3+ hint). Gold ≈ (508 rating) / (gold + white cost ≈ 300–360) ≈ 1.5–1.9 rating per SP. With hints, golds and matched-aptitude whites usually lead.
- **End-of-career skill purchase = grouped knapsack (exact DP).** Groups: a gold and its white (buy none / white only / white + gold); ○ → ◎ upgrades (none / ○ / ○+◎, pay both, count only the ◎); standalone skills (take or skip). Maximize Σ rating × aptitude multiplier subject to SP. (UmaTools uses this algorithm.) Run it once in the final skill shop after the last race. During the career, buy only race-critical skills (Part 8.4).

### 2.5 UG budget worked examples (stat score only, then what skills must cover)

| Build | Spd | Sta | Pow | Gut | Wit | Stat score | Unique ★5 Lv6 | Skills needed for UG 19,600 |
|---|---|---|---|---|---|---|---|---|
| Grand Concert sprint/mile | 1450 | 600 | 1100 | 1000 | 1150 | 16,653 | 1,020 | ≈ 1,930 (≈ 4 gold + 1–2 white) |
| Grand Concert medium | 1400 | 900 | 1100 | 1000 | 1100 | 16,851 | 1,020 | ≈ 1,730 |
| Grand Concert long | 1300 | 1150 | 1050 | 1000 | 1000 | 16,354 | 1,020 | ≈ 2,230 |
| Trackblazer guts | 1200 | 1100 | 1000 | 1200 | 1200 | 17,329 | 1,020 | ≈ 1,250 |
| Unity Cup wit | 1250 | 700 | 1050 | 600 | 1500 | 16,523 | 1,020 | ≈ 2,060 |
| URA Finale | 1300 | 900 | 1100 | 700 | 1100 | 14,702 | 1,020 | ≈ 3,880 (hard) |
| "All SS" | 1200 ×5 | | | | | 19,205 | 1,020 | already UG at 19,600+ with 1 white |

**Rule of thumb for UG:** reach a stat score of ≥ 16,500, have a unique skill at Lv5–6, and end with ≥ 1,600–2,000 SP worth of buyable skills (or spend SP during the run on skills you keep). A typical UG Grand Concert career ends with roughly 2,500–4,000 total SP earned.

---

## PART 3 — STATS, APTITUDES AND RACE MECHANICS (what each stat *does*)

### 3.1 Aptitude multipliers (exact)

| Grade | S | A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|---|---|
| Distance → speed (target speed) | 1.05 | 1.0 | 0.9 | 0.8 | 0.6 | 0.4 | 0.2 | 0.1 |
| Distance → acceleration | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.6 | 0.5 | 0.4 |
| Surface → acceleration | 1.05 | 1.0 | 0.9 | 0.8 | 0.7 | 0.5 | 0.3 | 0.1 |
| Style → Wit (for Wit checks) | 1.1 | 1.0 | 0.85 | 0.75 | 0.6 | 0.4 | 0.2 | 0.1 |
| Skill rating multiplier | 1.1 | 1.1 | 0.9 | 0.9 | 0.8 | 0.8 | 0.8 | 0.7 |

**Never run a career objective on B or worse distance/surface without a plan.** B distance means −10% speed in the late race, and C means −20% (usually a loss in PvP, and risky in career). Pink sparks can upgrade aptitudes (Part 5).

### 3.2 Adjusted stats used in races

1. Raw stat → if > 1200: `1200 + (raw − 1200)/2`.
2. × mood: Great 1.04, Good 1.02, Normal 1.00, Bad 0.98, Awful 0.96.
3. + course threshold bonus on some courses: the average over the course's threshold stats of +5% (≤300), +10% (301–600), +15% (601–900), +20% (>900). Threshold stats per course are listed in Part D13.
4. Wit × style aptitude multiplier. Power is affected by ground condition (turf soft/heavy −50, dirt firm/soft/heavy −100, dirt good −50), and Speed is −50 on heavy ground.
5. **Career (single mode) races give every runner +400 to adjusted stats.** That is why career races feel easier than PvP, and why stamina targets for career objectives are lower than for Champions Meeting.

### 3.3 Core race formulas (community-verified; KuromiAK race mechanics doc)

- Course split into 24 sections. Phases: early (1–4), mid (5–16), late (17–20), last-spurt region (21–24). Late race begins at 2/3 of the distance. Tick 1/15 s.
- **Base speed** `V0 = 20.0 − (Distance − 2000)/1000` m/s (1200 m → 20.8, 2500 m → 19.5).
- **Target speed** early/mid: `V0 × style_phase_coef`. Late/spurt adds the Speed term `sqrt(500 × Spd) × dist_apt × 0.002`.
  - Style coefs (early/mid/late): Front 1.0/0.98/0.962 · Pace 0.978/0.991/0.975 · Late 0.938/0.998/0.994 · End 0.931/1.0/1.0 · Runaway (大逃げ) 1.063/0.962/0.95.
- **Last-spurt speed** `= (V0 × (late_coef + 0.01) + sqrt(500×Spd)×dist_apt×0.002) × 1.05 + sqrt(500×Spd)×dist_apt×0.002 + (450×Gut)^0.597 × 0.0001`. Speed dominates and Guts is a small additive.
- **Acceleration** `= 0.0006 × sqrt(500 × Pow) × style_accel × surface_apt × dist_apt_accel` (+24 m/s² start dash until 0.85 × V0). Style accel (early/mid/late): Front 1.0/1.0/0.996 · Pace 0.985/1.0/0.996 · Late 0.975/1.0/1.0 · End 0.945/1.0/0.997 · Runaway 1.17/0.94/0.956.
- **Max HP** `= Distance + 0.8 × style_sta_coef × Sta`. Style stamina coef: Front 0.95 · Pace 0.89 · Late 1.0 · End 0.995 · Runaway 0.86.
- **HP drain per second** `= 20 × (v − V0 + 12)² / 144 × condition_mult × ground_mult`, and in the late race × the Guts modifier `1 + 200/sqrt(600 × Gut)` (200 Gut → 1.577, 400 → 1.408, 600 → 1.333). Rushed (掛かり) ×1.6, Pace-down ×0.6, downhill-accel mode ×0.4. Soft/heavy ground ×1.01–1.02.
- **Last spurt:** at late-race start the runner computes the fastest speed it can hold to the finish with its remaining HP. If HP is short it spurts slower or later (the "stamina-out" loss). If HP hits 0 it drops toward minimum speed.
- **Stamina Limit Break (Global since 2025-11):** with base Stamina > 1200 on races ≥ 2101 m, extra target speed scaled by a distance factor (2101–2200: 0.5, 2201–2400: 1.0, 2401–2600: 1.5, 2601+: 1.8). Trackblazer's 1900 Stamina cap and Grand Concert long builds can exploit it.
- **Wit:**
  - Skill activation chance `= max(100 − 9000/Wit_base, 20)%` (300 → 70%, 600 → 85%, 900 → 90%, 1200 → 92.5%). Uses base Wit, not style-adjusted. Skills with `activate_lot = 0` (Wit check 0, e.g. most greens) always fire when their condition is met.
  - Rushed (掛かり) chance `= (6.5 / log10(0.1 × Wit + 1))² %` (300 → 19%, 600 → ~14%, 900 → ~12%, 1200 → ~10%). Self-Control/Restraint-type skills reduce it by 3 points.
  - Wit also shrinks per-section speed randomness and helps positioning and lane choice. Above 1200, Wit adds a small speed buff by style and phase.
- **Guts:** besides the HP modifier, it powers Dueling (追い比べ, final-straight side-by-side duel) and Spot Struggle (位置取り争い, early lead fight for Front/Runaway). Guts ≥ 1200 strengthens both, and the Nov 2025 Guts buff made 600–1000+ Guts worthwhile on Global.
- **Power:** acceleration, lane changes, uphill speed, and Power ≥ 1200 enables "conserve power" (足を貯める) for a late burst.
- **Position keeping (mid-race):** Front tries to stay ahead (speed-up ×1.04 within 4.5 m, overtake ×1.05). Others pace-up (×1.04) or pace-down (×0.945) to hold their band. Pace-down saves HP (×0.6 drain).
- **Skill level scaling** (unique skill levels 1–10): target-speed effects ×1.00/1.01/1.04/1.07/1.10/1.13/1.16/1.19/1.22/1.25; acceleration ×1.00/1.02/1.04/1.06/1.08/1.10/1.125/1.15/1.175/1.20.
- Skill effect encoding in Part D8: `type 27` = target speed (value in m/s, e.g. 0.15 = typical white, 0.35 = typical gold), `31` = acceleration, `9` = HP recovery as a fraction of max HP (white 0.015 = 1.5%, gold 0.055 = 5.5%), `21/22` = current speed, `1–5` = passive stat. Duration = `baseDuration/10000 × distance/1000` seconds.

### 3.4 Stamina targets (rules of thumb)

Career objectives benefit from the +400 single-mode bonus, so these are **career-safe** targets for Good+ mood with one white recovery skill. PvP/Champions Meeting targets are about +200–350 higher.

| Race length | Front | Pace | Late | End |
|---|---|---|---|---|
| 1200–1400 | 250–350 | 250–350 | 250–350 | 300–400 |
| 1600–1800 | 350–450 | 350–450 | 350–450 | 400–500 |
| 2000–2200 | 450–600 | 500–650 | 450–600 | 500–650 |
| 2400–2500 | 600–750 | 650–800 | 600–750 | 650–800 |
| 3000–3200 | 800–1000 | 850–1050 | 800–950 | 850–1000 |

Each gold recovery (≈5.5% HP) is worth ≈ 150–250 Stamina; each white recovery (≈1.5%) ≈ 50–80. Champions Meeting baselines (Game8, 1200 Spd/800 Pow/300 Gut/400 Wit, vs 2 debuffers, 2500m Leo Cup): 0 gold recovery → 1200 Sta; 1 gold → 1100–1200; 2 gold → 900–1000.

### 3.5 Recommended final stat shapes by distance (balanced for winning the objectives *and* rating)

- **Sprint:** Spd max · Pow 1000+ · Wit 1000+ · Gut 600–1000 · Sta 300–600. Trivial stamina, so it is the easiest UG category.
- **Mile:** Spd max · Pow 1000+ · Wit 900+ · Gut 600–1000 · Sta 450–700.
- **Medium:** Spd max · Sta 700–1000 · Pow 900–1100 · Gut 600–1000 · Wit 900+.
- **Long:** Spd max · Sta 1000–1300 (Stamina Limit Break) · Pow 800–1000 · Gut 700–1000 · Wit 800+.
- **Dirt:** like Mile/Medium, and Power is extra important (dirt ground power penalties).
- **For UG specifically:** Sprint and Mile trainees with an easy objective list are the best UG candidates (less stamina needed, so more points go into convex high stats). Short-distance trainees earn fewer fans per race, though, so plan extra G1 races for the unique level-ups.

---

## PART 4 — TRAINING MECHANICS

### 4.1 Turn structure

- 78 turns (Part D1). Junior pre-debut turns 1–12 (each half-month = 2 turns; no races except the Debut at turn 12). Normal turns 13–72 (one half-month each). Summer camps: turns **37–40** (Classic Jul–Aug) and **61–64** (Senior Jul–Aug). During summer camp all facilities act as Lv5 (commands 601–605), and rest becomes "rest + outing" (+40 energy, +1 mood). Turns 73–78 = scenario finale (URA: qualifier T74, semi T76, final T78, with training at T73/75/77).
- **Inheritance events:** Classic Early April (T31) and Senior Early April (T55).
- Each turn, pick one of: train one of 5 facilities, rest, outing (recreation), infirmary (only when a bad condition exists or when it's offered), race (any race the calendar offers that your fans allow), or a scenario command (lesson, shop, etc.). Scenario commands are often free actions that don't consume the turn.

### 4.2 Training gain formula (planning model)

For each stat the facility trains:

```
gain = floor( (base_lv + Σ_cards stat_bonus_c)
            × Π_{rainbow cards r} (1 + friendship_bonus_r)        # only cards in friendship state on their own-type facility
            × (1 + mood_coef × (1 + Σ_cards mood_effect_c))       # mood_coef: Great +0.2, Good +0.1, Normal 0, Bad −0.1, Awful −0.2
            × (1 + Σ_cards training_effectiveness_c)
            × (1 + 0.05 × n_cards_on_facility)                    # every support (and some NPCs) on the facility, rainbow or not
            × (1 + growth_rate_stat)                              # trainee growth % (Part D6)
            × scenario_multipliers )                              # e.g. Trackblazer megaphones/ankle weights, Grand Master Wisdom bonus
```
- If the stat > 1200, the gain is then halved. One training of one stat is capped at +100.
- `base_lv` = Part D4 base value plus roughly +1 per facility level for the main stat. In URA/Grand Concert/Trackblazer/Grand Masters, a facility levels up every **4 uses** (Lv1→Lv5). In Unity Cup the level is set by the team's rank in that stat instead.
- SP from training follows the same structure (base SP 2–5 per facility, +SP bonus cards).
- **Friendship (rainbow) training:** a card whose bond gauge is ≥ 80 (orange) trains on *its own type's* facility in friendship state. Its friendship bonus multiplies the gain, and several rainbows on one facility multiply each other. This is the single biggest stat source. Pal (friend) cards and scenario NPCs don't rainbow; Group cards rainbow on any facility.
- **Card distribution per turn:** each card is placed on exactly one facility or is absent. Community model of the weights: own-specialty facility weight `100 + specialty_priority`, each other facility 100, "absent" 50. High Specialty Priority makes rainbows land where you want them, and Pal cards ignore specialty.
- **Bond (friendship gauge 0–100):** training with a card gives about +7 bond (more with Charming ○ / bond effects, more for some Pal cards). A hint event gives +5 bond if the card has no hint left to give, and events give +5/+10. Initial Friendship Gauge effects start the gauge higher. **Getting every training card to 80 bond by roughly turn 24–30 is the #1 early-game priority.**
- **Hints:** a "!" on a card's portrait means training there gives a skill hint (one of the card's hint skills, + its Hint Levels) or a small stat/SP reward if it has none left. Hint Frequency raises the chance.

### 4.3 Energy, failure, mood, conditions

- Energy 0–100 (max can be raised: Meek wins +4, Energy Drink MAX items, some events, Grand Concert). Training costs ≈ 17–28 energy (Part D4). **Wit training *restores* +5 energy** (plus Wit Friendship Recovery on rainbows), which makes it the best training at low energy.
- **Failure rate:** 0 while energy is comfortably above the facility's threshold (`single_mode_training.failure_rate / 10` ≈ 52 Spd, 51 Sta, 52 Pow, 53 Gut, 32 Wit at Lv1, +0.4 per level). Below it, failure rises steeply (roughly quadratically) as energy drops. It is reduced by Failure Protection cards, Practice Perfect ○, and Trackblazer's Good-Luck Charm (0%). It is raised by Practice Poor. **Always use the in-game displayed %.** A failure costs stats (−5 to −10 in the trained stat, sometimes others), mood −1, and possibly a bad condition. Big failures also cost energy.
- **Default thresholds:** train if displayed failure ≤ 10%. Allow up to 15–20% only if the training is exceptional (2+ rainbows, or worth more than 2× the next option) and the energy alternative is bad. Never train above 25% except Wit at very low energy when Wit failure is still low.
- **Rest:** usually +50 energy (sometimes +70, or +30 with a chance of a negative condition). Summer: +40 & mood +1. **Outing (recreation):** mood +1 or +2 and a small energy gain. Pal-card outings (dates) give energy + mood + bond + stats and chain events, so they are much better than solo outings. **Infirmary:** cures conditions (+ some energy).
- **Mood (5 levels, Awful→Great):** training multiplier ±20% (×(1 + mood_effect)), race stats ±4%. Keep it at Great. Rule: if mood ≤ Good and no training is worth ≥ 1.3× an average turn, do an outing (prefer Pal dates). Don't let mood sit at Normal or below for more than 1–2 turns early. Late game, mood matters most before goal races and during summer.
- **Bad conditions** (cure at the infirmary ASAP; they compound): Night Owl (random energy loss), Skin Outbreak (random mood drops), Slacker (random skipped training), Overweight (Speed training reduced), Migraine (mood can't rise), Practice Poor (+failure). **Good conditions:** Charming ○ (bond gains up), Practice Perfect ○ (lower failure), Fast Learner (−10% skill cost), Hot Topic (more fans), plus scenario statuses.

### 4.4 Race participation in career

- Races give fans (Part D5 tables; +Fan Bonus %), SP, stat rewards scaled by **Race Bonus %** (sum over deck), skill hints (some races/rivals), and scenario resources (Trackblazer coins/GP, Grand Masters fragments, etc.). They also cost a turn and some energy.
- **Consecutive races:** racing 3+ turns in a row risks mood down or a bad condition, and 4+ in a row risks it even more. Spread extra races out unless the scenario rewards racing (Trackblazer).
- **Objectives:** placement requirements per trainee (Part D6). Failing one ends the career, unless you use an Alarm Clock to retry (keep 1–3 per career; the bot should retry on a failed objective/critical race).
- Debut at turn 12 is compulsory. Maiden races follow if the debut is lost.

---

## PART 5 — INHERITANCE, SPARKS, AFFINITY

- You pick 2 parents (veterans; your own or a friend's rental). Each parent brings its own sparks plus its two grandparents' sparks. Inheritance happens at career start (stat bonus) and at the two inheritance events (T31 and T55), where each spark rolls to trigger.
- **Spark types:** Blue = stat (Spd/Sta/Pow/Gut/Wit), Pink = aptitude (surface/distance/style), Green = unique skill hint (and in Grand Concert, stat-cap uncaps based on the source trainee's growth), White = skill hints / race / scenario sparks (scenario sparks give their scenario's stat pair: URA Spd+Sta, Unity Pow+Wit, Trackblazer Sta+Gut, Grand Concert Spd+Gut, Grand Masters Spd+Pow).
- **Blue start bonus** ≈ +5 / +12 / +21 for a 1★/2★/3★ spark, summed over all 6 lineage members. 9★ of one stat in one lineage ≈ +63, and 18★ (two full lineages) ≈ +126. Blue sparks also raise that stat at each triggered inheritance event.
- **Grand Concert cap uncaps:** blue 1★ +4, 2★ +9, 3★ +16 cap on the matching stat at career start (6★ +32, 9★ +48).
- **Pink sparks** upgrade aptitudes at inheritance events when triggered (higher ★ and more copies = higher chance). Get the trainee's objective distance and surface to A (S is better: +5% speed). Plan: if a trainee has B/C in an objective distance, bring ≥ 6★ of that pink across the lineage.
- **Affinity (相性):** sum of relation points over all relation groups that contain both characters (and triples for grandparents). ≤50 △, 51–150 ○, ≥151 ◎. Higher affinity → more spark triggers. The algorithm and raw data are in Part D10, so the bot can compute affinity for any pair or triple and auto-pick the best rental.
- **Rental strategy:** for UG runs, borrow a parent with 3★ blue in the main stat (Speed for Grand Concert), the needed pinks, and high affinity. Your own parent: farm 9★ Speed/Stamina lineages over time. Rental parents' sparks count fully.
- **Veteran spark generation:** a higher final rank and more skills/race wins increase how many and how good the sparks you get.

---

## PART 6 — SCENARIO PLAYBOOKS

### 6.1 URA Finale (reworked July 2026)

- Base values are buffed (Part D4: Speed Lv1 = +11 Spd +6 Pow +4 SP, −21 energy, etc.). Caps 1400.
- **Happy Meek duels:** she randomly appears on a facility; an orange "Duel" mark means training there triggers a duel. You pick one of 3 options (the first is always the facility's stat; the others are random stats or Energy), each with a shown success chance (✕ △ 〇 ◎). Win: +4 stat cap on that stat, +10–25 stat (scales with her level), +30 SP, +4 max energy, and a hint for the matching "Racing Spirit" skill. Loss: +5–15 stat and +5 SP. Five wins → Meek Lv MAX, then a powered-up Meek appears in the URA final. Beating her gives an event with a Past My Limits hint, +20 all stats and +150 SP, and raises the URA spark chance.
- **Bot policy:** always take a Duel facility if its failure is acceptable and the training value is ≥ 70% of the best alternative. Pick the option with the highest success symbol, tie-breaking toward the stat with the highest marginal rating.
- Fixed events: early Classic Nov "A Three-Legged Race" (needs 50,000 fans → Iron Will hint, +20 Wit, +20 SP); fans 100k by end of year 2 → +30 SP; 240k by end of year 3 → +30 SP; Akikawa "hot snack" +30 energy at the end of each summer camp.
- URA Finals: Qualifier T74, Semifinal T76, Final T78. The distance and surface follow your most-run category, so if you raced lots of Miles, the finals are Mile. Steer this by choosing extra races in the trainee's best distance.

### 6.2 Unity Cup (Aoharu, overhauled July 2026)

- Caps 1300/1300/1300/1300/**1800**. Base values Speed +8 Spd +4 Pow +4 SP.
- **Team:** your deck's supports (not Pals) + story members (Haru Urara, Rice Shower, Matikanefukukitaru, Taiki Shuttle) + random recruits after each team race. Team races at **T24, T36, T48, T60**, and the finals vs Riko Kashimoto's Team Zenith at **T72**. Win ≥ 3 of 5 races (Sprint/Mile/Medium/Long/Dirt groups of 3) to beat a team. Choose the opponent where Tazuna's indicator shows ≥ 3 circles total.
- **Facility level = team rank in that stat** (F/G → 1, D/E → 2, B/C → 3, A → 4, S → 5). Training with members raises their stats, so team stat growth drives your facility levels.
- **Unity Training:** members with a white flame on a facility join. 2+ flames give your trainee bonus stats/SP (table in the source: 5 flames on Spd/Sta/Pow = +10 main, +5 secondary, +7 SP). When a member's spirit gauge is full, their next Unity Training is a **Spirit Burst**: +15 main / +7 secondary / +5 SP to the trainee (scenario-linked: +20/+10/+10), a skill hint at hint level card bonus +2, and a Wit burst also restores +5 energy. You can save bursts for a better facility.
- **Extreme Spirit Burst** (new): once per member after their normal burst. Failure becomes 0%, the member's stat caps rise, it gives an Ignited Spirit skill hint, and trainee gains are +20/+10/+15 SP (linked +25/+15/+20).
- Team rank S → It's On! hint, and S+ → second hint. Elite team at the 4th race (needs league rank 10+, team rank A+, at least one Extreme Burst): beating it unlocks the strengthened Zenith in the finals for extra stats and "+" scenario sparks. Team Zenith Declares War (Senior late Nov) rewards by total bursts: 4–6 → +10 stats/+10 SP, 7–9 → +20, 10–12 → gold hint +30, 13+ → gold Lv3 hint +40.
- Team names (Junior late Sept): name the team after Taiki/Fukukitaru/Urara/Rice if that character is your trainee or a support, to get their gold skill (Mile Maven / Clairvoyance / Indomitable / Cooldown). Otherwise Team Carrot → No Stopping Me!.
- **Bot policy:** value flames like this: each white flame ≈ +3–4 effective stats now, plus burst progress. Prioritize facilities that are both rainbow and multi-flame, and trigger bursts on the facility you most need (Wit bursts at low energy). Wit-heavy builds exploit the 1800 cap: Speed + Wit main, Power second.

### 6.3 Trackblazer (Make a New Track / Climax)

- Caps 1200/**1900**/1200/1200/**1500**. Base values lower (SP only +2–3), so stats come from items, races and rainbows.
- **Objectives:** Debut, then Grade Points (GP) goals: ≥ 60 GP by Junior year-end, ≥ 300 GP during Classic, ≥ 300 GP during Senior. Low-turf/high-dirt trainees need 30/200 and some low-aptitude trainees need less. GP does not carry over between objectives. GP for a win: G1 100, G2 80, G3 60, OP 40, Pre-OP 20 (proportionally less for lower placings).
- **Shop Coins:** 1st 100, 2nd–3rd 60, 4th–5th 30, 6th+ 0, for any grade. The shop rotates every 6 turns, max 5 of each item, and sales give 10–20% off. Items and costs (exact effects in Part D11):
  - Stats: Notepad 10 (+3), Manual 15 (+7), Scroll 30 (+15).
  - Energy: Vita 20/40/65 (35/55/75 coins); Royal Kale Juice 70 (+100 energy, −1 mood); Energy Drink MAX 30 (+4 max energy, +5 energy); Energy Drink MAX EX 50 (+8 max energy).
  - Mood: Plain Cupcake 30 (+1), Berry Sweet Cupcake 55 (+2).
  - Bond: Yummy Cat Food 10 (Akikawa +5), Grilled Carrots 40 (all supports +5 bond).
  - Training: Coaching Megaphone 40 (+20% training, 4 turns), Motivating 55 (+40%, 3 turns), Empowering 70 (+60%, 2 turns); Ankle Weights 50 (that stat +50%, +20% energy cost, 1 turn); Good-Luck Charm 40 (failure 0%, 1 turn); Training Application 150 (permanent +1 facility level); Reset Whistle 20 (reshuffle card placement).
  - Races: Artisan Cleat Hammer 25 (+20% race bonus, 1 race), Master Cleat Hammer 40 (+35%); Glow Sticks 15 (+50% fans).
  - Conditions: cure items 15 each, Miracle Cure 40; good-condition items 150–280.
- **Rivals:** races marked VS. Win = 1st while beating the rival → a skill hint. Beating the rival without 1st = draw.
- **Twinkle Star Climax (T74/76/78):** a 3-race points league (1st 10, 2nd 8, 3rd 6, 4th 4, 5th–6th 3, 7th–9th 2, 10th–13th 1). Most points wins, and winning gives a Radiant Star hint. The distance and surface come from your most-raced category.
- Unique level-ups via "Umamusume of the Year" each December need Akikawa bond, so buy Cat Food early and train with Akikawa.
- **Epithets (titles) matter a lot in Trackblazer:** completing title conditions (Part D9) triggers Akikawa events with stat/hint rewards.
- **Bot policy:**
  - Race far more than in other scenarios. Target G1/G2 races in A-aptitude categories nearly every turn when energy allows, with rests and rainbow turns in between.
  - Buy priority: Megaphones (Empowering > Motivating > Coaching) for multi-rainbow turns, Ankle Weights on a 2+ rainbow facility, Vitas to keep racing and training, Cupcakes to hold Great mood, Scrolls/Manuals with spare coins, Training Applications early (on the main-stat facility), Hammers before G1s you might lose, Good-Luck Charm for one high-value training at high failure.
  - Stack the best boosts on the single best turn (Empowering Megaphone + Ankle Weights + Charm on a 3-rainbow Speed or Guts turn).
  - JP high-rank builds favor Guts here (altema: Guts training in MANT gives Spd/Pow/Gut, and the Guts cap is 1200, plus Stamina overflow to 1900).

### 6.4 Our Grand Concert (Grand Live) — CURRENT, best for UG

- Caps **1600**/1300/1300/**1500**/1300. Base Lv1: Speed +8 Spd +4 Pow +4 SP (−19); Stamina +8 Sta +6 Gut +4 SP; Power +4 Sta +9 Pow +4 SP; Guts +2 Spd +2 Pow +7 Gut +4 SP; Wit +2 Spd +6 Wit +5 SP (+5 energy). At Lv5: Speed +12/+6, Stamina +12/+8, Power +6/+13, Guts +3/+3/+11, Wit +4/+10.
- **Performance tokens (PP)** from each training: Dance, Passion, Vocal, Visual, Mental (Composure).
  - Facility → primary/secondary: Speed Dance/Visual · Stamina Passion/Vocal · Power Vocal/Mental · Guts Visual/Dance · Wit Mental/Passion. Drop chance 60% primary / 30% secondary / 10% others. Friendship training gives 2 types, the second usually your lowest type.
  - Amount `PP = floor((S + F) × 1.15^C + 2L)` with S = 9 (5 for Wit), F = facility level, C = supports on the facility, L = scenario-link cards there. The cap per type starts at 200 and each concert adds +50.
- **Lessons (shop of 3, refreshes when you buy one; you can reserve one you can't afford yet):**
  - *Techniques* (immediate): Energy +20/+30/+40 (25/30/35 random PP) — great, they replace rests; SP +5/+8/+12; one stat +5/+8/+12; stat+SP; 2 stats; skill hint +1/+2/+3 (low value). Bigger technique tiers unlock before the 4th concert and the Grand Concert.
  - *Songs:* a Mastery bonus (immediate) plus a Concert bonus that starts after the next concert and lasts for the rest of the career (Friendship +5/10%, Specialty +5, Support-event chance up). A song becomes offered after a set number of techniques: before the 1st concert pattern 1-2-3-4-4-2-3; before the 2nd–4th 2-2-2-4-5-2-2; before the Grand Concert 2-2-2-4-3-2-2. The count resets each concert.
  - Song priority (uma.guide): **High** Believe in Miracles! (Wit Training +1, Specialty +5), Run for Our Dream! (SP Bonus +2), Our Blue Bird Days (Speed Training +2), Grow Up and Shine! (SP Bonus +3), Precious Treasure Box (Speed +26, Friendship +10%), Fanfare for the Future! (Guts +26, Friendship +10%). **Great** Run n' Run! (SP +22), Full Speed Ahead! (Speed +22), Here Comes Our Time (Power +22), Seven Colors Scenery, Sunbeam Cheer, Present March♪, Dream Sky, The World's at Our Whim, Sky-Blue Spring. **Low** Ring Ring Diary, Getaway! Fallin' Love, Hey, Guess What!, Hoppity Sunny Days♪.
- **Concerts:** T24 (Junior late Dec), T36, T48, T60, and the **Grand Concert T72**. Learning 3 songs before a concert → Great Success (+10 all stats). Fewer → +3 all. A Great Success also raises caps. Each concert gives SP: +25 per song and +5 per technique learned since the last concert.
- **Big end rewards:**
  - 16+ songs by Senior early Nov → a lyric event that gives a gold hint if you pick a scenario-link character you're training or using as a support (Smart Falcon → Full Speed!, Mihono Bourbon → Concentration, Agnes Tachyon → Come What May, Silence Suzuka → Trackblazer; no link → Lane Legerdemain).
  - 18+ songs before Senior late Dec → special GIRLS' LEGEND U and a hint for the gold "I Wanna Win with You". All 22 → Lv3 hint.
  - 21 songs before the Grand Concert unlocks an extra technique.
- **Light Hello (scenario Pal):** energy + mood events, a "See Ya Later!" hint, and her Training Together event gives a 45% chance of +20 PP of your lowest type. Put her in every Grand Concert deck.
- **Decks (uma.guide):**
  - High budget: Kitasan Black, Agnes Tachyon, Maruzensky, Fine Motion, Mr. C.B., Light Hello.
  - Low budget: Agnes Tachyon, Curren Chan, Fine Motion, Daiwa Scarlet, Marvelous Sunday, Light Hello.
  - Stamina variant: Kitasan Black, Agnes Tachyon, El Condor Pasa, Fine Motion, Super Creek, Light Hello. Borrow an MLB Super Creek when stamina is short.
  - General rule: ≥ 2 Speed + ≥ 2 Wit + Light Hello + 1 flex.
- **Bot policy:**
  - Junior year: bond, bond, bond (rainbows also double PP). Buy immediate-mastery songs first, keep Friendship-bonus songs for later, get 3 songs before every concert, and train with Light Hello often.
  - Classic year: buy the SP-Bonus songs as soon as they appear. Cap at about 4 songs per concert period and bank PP for the next.
  - Senior year: hit 18 songs. Before the Grand Concert prefer mastery-stat songs, because concert bonuses after T72 only affect 3 turns.
  - Races give **no PP**, so only race for objectives, fan thresholds (unique level-ups) and secret events. Use energy techniques instead of rests whenever PP allows.
  - Save a song (don't buy before a concert) if its bonuses are weak; it still counts toward progression.
  - Target stats for UG: Spd 1400–1600, Gut 1000–1300 (Guts training also gives Spd/Pow), and the rest per distance.

### 6.5 Grand Masters (next likely Global scenario — prepare the bot)

- JP caps 1500/1400/1500/1300/1300 (Global may differ; read `single_mode_scenario`). Base Lv1: Speed +10 Spd +3 Pow +5 SP, Stamina +8 Sta +6 Gut, Power +4 Sta +9 Pow, Guts +2 Spd +3 Pow +9 Gut, Wit +2 Spd +8 Wit (all +5 SP).
- From turn 3, actions generate Knowledge **fragments** (3 goddess colors × 6 types). Friendship training always gives 2 (Wit rarely does), and objective races give 2. Fragments give +1 to related training, crystals +2/+3. 8 fragments → claim **Goddess' Wisdom** (manually, via "Obtain Wisdom"):
  - **Red (Darley Arabian):** one turn of +50 energy, max mood, facilities past Lv5, +35% race stats. Permanent: energy discount 10–23%, training +5–15%.
  - **Blue (Godolphin Barb):** one turn where every card gives a hint plus small stats. Permanent: hint rate, after-training events, training +5–15%.
  - **Yellow (Byerley Turk):** one turn where every card rainbows regardless of bond, type or facility. Permanent: support event effects, chain chance, training +5–15%.
- You get about 9–11 Wisdom levels per run. Year-end races GUR/WBC/SWBC give all stats +10/+15/+20 and SP 50/60/70 (plus goddess bonuses if her level ≥ the year), and the final gives +20 all / +80 SP. Hint event: goddess level 4+ → rare skill, and total level 12 → Lv3 hint.
- **Bot policy:** fire Yellow Wisdom when the facility with the most cards is the main stat (instant 4–5 rainbows). Use Red before summer or when energy is low and a great facility shows up. Level all three goddesses toward 4/4/4.

---
## PART 7 — TRAINING EVENTS: CHOICE POLICY

Exact choice outcomes for every Global trainee and about 1,088 support events are listed in Part D14 (match by event title; in-game titles carry the card's arrow/mark prefix). When an event isn't in the table, or its outcome depends on hidden state, use this policy:

1. **Score each option** = Σ (stat gain × current stat weight w_s, Part 8.2) + SP × w_SP + energy × w_E(energy) + mood × w_M + bond × w_B(turn) + hint_level × value(skill) − penalties (bad condition −40 equivalent, mood −1 ≈ −25 early and −15 late, failure risk).
2. **Random outcomes ("randomly either …"):** use the expected value. The good branch is usually ~50% unless stated otherwise.
3. **Energy-for-stats trades:** take energy when energy < 50 and the next turns have no rest planned. Otherwise take the stats.
4. **Chain events (support cards' 3-step "→ → →" chains):** the final step often gives a gold skill hint. When the choice is "stats vs continue/skill," take the skill if it's in your target list or has a gold rating (≥ 400), and is usable or matched in aptitude.
5. **Pal-card outings (dates):** always accept/continue. They give energy + mood + bond, and the last outing usually gives a big bonus or a skill.
6. **New Year (Senior early Jan, shrine visit):** Energy +30 if energy < 60, else "All stats +5" (≈ +25 stats), or SP +35 if SP-starved for a key skill.
7. **Akikawa / Tazuna / Etsuko / Aoi events:** prefer bond and the needed stat. Akikawa bond matters for unique level-ups in URA/Grand Concert/Trackblazer.
8. **Debut / race-result events:** after a loss, choose the option that keeps mood. "Guts training" type choices are fine.
9. **Never pick options that grant bad conditions** unless the EV is clearly positive (e.g., +40 stats vs a 10% chance of Night Owl).
10. **Secret events** (e.g., Triple Crown rewards, character-specific Runaway unlocks in URA/Unity/Grand Concert) require extra races. Pursue them only if the trainee's guide lists them and the rewards are stats/gold skills.

---

## PART 8 — THE DECISION ALGORITHM (implement this)

### 8.1 State the bot must track each turn

`turn, scenario, energy, max_energy, mood, stats[5], caps[5], sp, skills_owned, hints{skill: level}, facility_levels[5], for each facility: cards present (id, type, bond, rainbow?, hint?), failure%, predicted gains (from game), conditions, fans, objectives (next deadline + requirement), aptitudes, scenario state` (Grand Concert PP per type, lesson shop, songs learned; Unity flames/spirit/team ranks; Trackblazer coins/items/GP/shop timer; URA Meek duel flags).

### 8.2 Stat weights (dynamic)

Pick a **target build** at career start from Part 3.5 (by the trainee's objective distances and style) or a Part 2.5 UG template, then scale it to the scenario caps. Each turn:

```
for each stat s:
    need_s   = max(0, target_s - stat_s) / max(target_s, 1)              # 0..1, progress toward target
    rating_s = marginal_rating_per_raw_point(stat_s) / 8.0                 # Part 2.2, normalized (≈1 at 1200)
    cap_s    = 0 if stat_s >= cap_s - 5 else 1                             # don't waste gains past the cap
    race_s   = urgency bonus if an upcoming objective needs it (e.g. stamina for a 3200 m goal in < 8 turns)
    w_s = cap_s * (A*need_s + B*rating_s + race_s)                          # defaults A=1.0, B=0.6 (late game B=1.0)
w_SP ≈ 1.6 rating/SP ÷ 8 per point ≈ 0.2 per SP  (raise to 0.35 if key skills are unaffordable)
```
- Early (turns 1–24): add bond value. Each card below 80 bond on a facility adds `w_B = 6 × (80 − bond)/80` per card (≈ the future rainbow value of that bond).
- Hints: value = `rating_gain × 0.15 per level` for skills on the target list, else 2.

### 8.3 Value of each action

```
V(train f) = Σ_s w_s * gain_s(f) + w_SP * sp(f) + bond_value(f) + hint_value(f) + scenario_value(f)
            - fail%(f) * (Σ_s w_s * 8 + mood_penalty) - energy_cost(f) * w_E(energy)
V(rest)    = (energy_gain) * w_E(energy)                  # w_E large when energy < 40, ~0 when energy > 80
V(outing)  = mood_up * w_M(mood, turn) + small energy * w_E + (pal date bonuses)
V(race r)  = fans * w_fans + sp_gain * w_SP + Σ stat_reward * w_s + scenario_value(r) - energy_cost * w_E - fatigue_risk
V(infirmary) = condition_severity * k                      # always do it when a severe condition exists
```
- `scenario_value`:
  - Grand Concert: Σ PP gained × value_per_PP. ≈ 0.6 stat-equivalent per PP early, 0.3 late. Higher for the type you're short of for the next song.
  - Unity: flames/spirit progress and burst readiness.
  - Trackblazer: coins (≈ 0.25 stat per coin), GP progress toward the current objective (hard constraint).
  - URA: Meek duel (+4 cap, stats, 30 SP).
  - Grand Masters: fragments (≈ 2–3 stat-equivalent each) and Wisdom timing.
- `w_E(energy)`: piecewise. Energy < 30 → 1.2 per point; 30–50 → 0.6; 50–70 → 0.25; > 70 → 0.05. Summer camp is next → treat energy as worth +50%. During summer → only rest when failure > 20% everywhere.
- `w_M`: mood Great → 0. Good → 15 for +1. Normal → 30. Bad/Awful → 45. Halve late in Senior if no goal races remain.

**Pick argmax V**, subject to the hard constraints in 8.5. Tie-break toward Speed early and toward the stat with the highest `rating_s` late.

### 8.4 Mid-career skill buying (race safety only)

Before each objective race, estimate win/placement risk. Buy mid-career only if:
- (a) the race is an objective or needed fan/GP, and
- (b) a skill materially improves that race. Typical cases: a gold/white recovery for long races when stamina is below the Part 3.4 target, a distance/style gold accel/speed skill matched to the race, or "Corner Recovery ○"-type staples.

Otherwise hoard SP. Hints can arrive later (cheaper), and the final knapsack is optimal. Exception: in Grand Concert and Trackblazer SP is abundant, so buy core race skills by Classic summer to stop losing races.

### 8.5 Hard constraints & safety rules

1. **Objectives:** compute the turns remaining before each deadline. If an objective needs fans, schedule races early enough, with slack for losses. If it needs a placing, make sure the target stat lines (speed and stamina for that distance) will be met by then, and raise those weights as the deadline approaches.
2. **Debut:** turn 12. Use pre-debut turns to build bond and Speed/Wit.
3. **Before summer camps (T37, T61):** go in with energy ≥ 70 (rest or Wit train at T35–36). Summer = all Lv5 facilities, so prioritize multi-rainbow facilities.
4. **Failure caps:** see 4.3 (≤ 10% default; ≤ 20% only for exceptional turns; Wit allowed higher).
5. **Mood:** keep it at Great before summer camps and before each objective race.
6. **Alarm Clocks:** retry any lost objective race (and the finale races). Keep at least 1.
7. **Racing streaks:** avoid 3+ consecutive races except in Trackblazer (watch the warning dialog; the bot should parse it).
8. **Unique level-ups:** check the fan thresholds (Part 2.3). If fans are behind schedule by Senior January, add G1 races in A-aptitude categories.
9. **End of career:** spend SP with the knapsack (Part 2.4). Make sure there's no leftover SP ≥ the cheapest positive-rating skill.

### 8.6 Deck selection (automatic)

For each owned card at its current LB, estimate its *expected stat contribution per career*:
```
p_own   = (100 + specialty_priority) / (550 + specialty_priority)          # chance it's on its own facility
rainbow_turns ≈ p_own * (turns after bond≥80)                              # bond speed depends on initial gauge & training-together
per-turn value when rainbow ≈ base_facility_gain * friendship_bonus * (1+TE) * mood_term
plus: stat_bonus (+1 per present training), SP bonus, race_bonus% * expected_races * avg_race_reward,
      hint skills' rating value * p(hint) , initial stats, unique effect.
```
- **Composition rules:** 2–4 cards of the main stat (Speed nearly always), 1–2 Wit, a Stamina card for Long, Guts/Power for those builds, and the scenario Pal (Light Hello in Grand Concert, Riko in Unity, etc.). For a single-type stack, rainbow stacking on one facility is multiplicative, so 3–4 Speed SSRs on Speed training is the classic high-rating approach.
- **Friend (borrowed) card:** pick the strongest MLB card you lack (typically Kitasan Black/Speed SSR or Super Creek/Stamina).
- Race Bonus target: ≥ 35% in Trackblazer (race-heavy). Elsewhere ~15–25% is fine.
- Avoid R cards and low-LB SSRs where a higher-LB SR outperforms them. Use the effect tables in Part D7 at the card's actual LB.

### 8.7 Trainee selection for UG

Prefer:
- (1) ★5 awakened (unique Lv up to 6);
- (2) growth bonuses on the planned main stats (e.g. Spd/Wit 10–20%);
- (3) A or S aptitude in every objective's distance and surface;
- (4) an "easy" objective list (few hard G1 wins, Sprint/Mile objectives);
- (5) a useful unique skill for objective races;
- (6) scenario-link trainees in that scenario (Grand Concert: Silence Suzuka, Agnes Tachyon, Smart Falcon, Mihono Bourbon) for extra events/hints.

The objective lists in Part D6 let the bot score difficulty automatically: Σ over objectives of (grade weight × placing strictness × distance aptitude penalty).

---

## PART 9 — CHAMPIONS MEETING / TEAM TRIALS NOTES (for building race-ready aces)

- A CM build is **not** a rating build. It needs the course-specific stamina (Part 3.4, PvP column ≈ career +250), 1200+ Speed, Power 1000–1200, Guts 600–1200, Wit 900–1200, S-rank distance via pinks, and the right gold skills for that course's corners/straights/slopes (Part D13 geometry; skill conditions in D8).
- Use the uma-tools/Umalator simulator logic (open source; the same condition DSL as Part D8) to compare skills on the exact course.
- Team Trials scoring: win = 10,000 base + opponent rank bonus; placement points 1st 10,000 / 2nd 8,000 …; up to +2,000 per runner for beating standard course time. Very close or very one-sided races score best.
- In Grand Concert, Team Trials runners are best trained until most of your roster is UF+ (uma.guide).

---

## PART 10 — QUICK REFERENCE CHECKLIST FOR A UG CAREER (Grand Concert)

1. ★5 trainee with Spd/Gut or Spd/Wit growth, Sprint/Mile/Medium A, easy objectives.
2. Parents: 6–9★ Speed blue (Grand Concert cap uncaps!), the needed pinks, ◎ affinity, Grand Concert scenario spark if possible.
3. Deck: Light Hello + 2–3 Speed SSR + 1–2 Wit SSR + flex (Stamina for Medium/Long). Borrow an MLB Kitasan Black or another top Speed card.
4. Junior: train where the most cards are (bond), 3 songs before T24, Speed/Wit priority, no extra races.
5. Classic: SP-bonus songs ASAP; 3+ songs per concert (T36/T48); summer camp T37–40 at high energy on rainbow stacks; inheritance T31.
6. Senior: ≥ 18 songs; fans for unique Lv (60k Feb / 70k Apr + Akikawa green / 120k Dec); summer T61–64; push Speed toward 1500–1600 and Guts 1000–1300.
7. Grand Concert T72, then 3 finale turns. Final skill knapsack: target ≥ 2,000 skill rating (4–6 golds + matched whites).
8. Expected outcome with a decent deck: SS+ to UG2. With an MLB-heavy deck and good sparks: UG5–UF.

---

## DATA PROVENANCE & ACCURACY NOTES

- Exact (from Global master.mdb 2026-09-07): rank thresholds, scenario caps, base training values, failure constants, race calendar, fan tables, career objectives, support card effect tables/unique effects/hint pools, skill costs and rating values, epithets, affinity groups, Trackblazer shop and Grand Concert lessons.
- Exact (uma-tools Global 2026-11-08, UmaTools 2026-11-17): roster/aptitudes/awakening skills, skill conditions/effects, course geometry, growth rates for trainees newer than the dump, and event choice outcomes.
- Community-derived (very well established): stat-score table, skill aptitude multipliers (UmaTools), race formulas and constants (KuromiAK race mechanics doc), unique-skill bonus formula, hint discounts.
- Scenario mechanics: GameTora and uma.guide pages (Grand Concert, Trackblazer, Unity Cup July-2026 update, URA July-2026 update, Grand Masters JP).
- Heuristics (tune with logs): Part 8 weights, stamina rules of thumb, deck-value model, card-distribution weights, failure-curve shape. The bot should log (state, action, outcome) and refit these.
- Support cards released after 2026-09-07 aren't in D7. Read them from your local master.mdb with the same schema. Trainee events marked "(❯)", "(❯❯)" etc. are chain-event steps.

---

# PART D — DATA APPENDICES
## D1. Turn calendar (78 turns, identical for all 4 Global scenarios)

`period`: 1 = pre-debut (turns 1-12, each half-month spans 2 turns), 0 = normal, 2 = summer camp (all facilities forced to Lv5, separate command IDs 601-605), 3 = finals.

| Turn | Label | Period |
|---|---|---|
| 1 | Junior Early Apr | 1 |
| 2 | Junior Early Apr | 1 |
| 3 | Junior Late Apr | 1 |
| 4 | Junior Late Apr | 1 |
| 5 | Junior Early May | 1 |
| 6 | Junior Early May | 1 |
| 7 | Junior Late May | 1 |
| 8 | Junior Late May | 1 |
| 9 | Junior Early Jun | 1 |
| 10 | Junior Early Jun | 1 |
| 11 | Junior Late Jun | 1 |
| 12 | Junior Late Jun | 1 |
| 13 | Junior Early Jul | 0 |
| 14 | Junior Late Jul | 0 |
| 15 | Junior Early Aug | 0 |
| 16 | Junior Late Aug | 0 |
| 17 | Junior Early Sep | 0 |
| 18 | Junior Late Sep | 0 |
| 19 | Junior Early Oct | 0 |
| 20 | Junior Late Oct | 0 |
| 21 | Junior Early Nov | 0 |
| 22 | Junior Late Nov | 0 |
| 23 | Junior Early Dec | 0 |
| 24 | Junior Late Dec | 0 |
| 25 | Classic Early Jan | 0 |
| 26 | Classic Late Jan | 0 |
| 27 | Classic Early Feb | 0 |
| 28 | Classic Late Feb | 0 |
| 29 | Classic Early Mar | 0 |
| 30 | Classic Late Mar | 0 |
| 31 | Classic Early Apr | 0 |
| 32 | Classic Late Apr | 0 |
| 33 | Classic Early May | 0 |
| 34 | Classic Late May | 0 |
| 35 | Classic Early Jun | 0 |
| 36 | Classic Late Jun | 0 |
| 37 | Classic Early Jul | 2 |
| 38 | Classic Late Jul | 2 |
| 39 | Classic Early Aug | 2 |
| 40 | Classic Late Aug | 2 |
| 41 | Classic Early Sep | 0 |
| 42 | Classic Late Sep | 0 |
| 43 | Classic Early Oct | 0 |
| 44 | Classic Late Oct | 0 |
| 45 | Classic Early Nov | 0 |
| 46 | Classic Late Nov | 0 |
| 47 | Classic Early Dec | 0 |
| 48 | Classic Late Dec | 0 |
| 49 | Senior Early Jan | 0 |
| 50 | Senior Late Jan | 0 |
| 51 | Senior Early Feb | 0 |
| 52 | Senior Late Feb | 0 |
| 53 | Senior Early Mar | 0 |
| 54 | Senior Late Mar | 0 |
| 55 | Senior Early Apr | 0 |
| 56 | Senior Late Apr | 0 |
| 57 | Senior Early May | 0 |
| 58 | Senior Late May | 0 |
| 59 | Senior Early Jun | 0 |
| 60 | Senior Late Jun | 0 |
| 61 | Senior Early Jul | 2 |
| 62 | Senior Late Jul | 2 |
| 63 | Senior Early Aug | 2 |
| 64 | Senior Late Aug | 2 |
| 65 | Senior Early Sep | 0 |
| 66 | Senior Late Sep | 0 |
| 67 | Senior Early Oct | 0 |
| 68 | Senior Late Oct | 0 |
| 69 | Senior Early Nov | 0 |
| 70 | Senior Late Nov | 0 |
| 71 | Senior Early Dec | 0 |
| 72 | Senior Late Dec | 0 |
| 73 | Finals Early Jan | 3 |
| 74 | Finals Late Jan | 3 |
| 75 | Finals Late Jan | 3 |
| 76 | Finals Late Jan | 3 |
| 77 | Finals Late Jan | 3 |
| 78 | Finals Late Jan | 3 |

## D2. Career evaluation rank thresholds (single_mode_rank, exact)

| Rank | Min score | Max score |
|---|---|---|
| G | 0 | 299 |
| G+ | 300 | 599 |
| F | 600 | 899 |
| F+ | 900 | 1299 |
| E | 1300 | 1799 |
| E+ | 1800 | 2299 |
| D | 2300 | 2899 |
| D+ | 2900 | 3499 |
| C | 3500 | 4899 |
| C+ | 4900 | 6499 |
| B | 6500 | 8199 |
| B+ | 8200 | 9999 |
| A | 10000 | 12099 |
| A+ | 12100 | 14499 |
| S | 14500 | 15899 |
| S+ | 15900 | 17499 |
| SS | 17500 | 19199 |
| SS+ | 19200 | 19599 |
| UG | 19600 | 19999 |
| UG1 | 20000 | 20399 |
| UG2 | 20400 | 20799 |
| UG3 | 20800 | 21199 |
| UG4 | 21200 | 21599 |
| UG5 | 21600 | 22099 |
| UG6 | 22100 | 22499 |
| UG7 | 22500 | 22999 |
| UG8 | 23000 | 23399 |
| UG9 | 23400 | 23899 |
| UF | 23900 | 24299 |
| UF1 | 24300 | 24799 |
| UF2 | 24800 | 25299 |
| UF3 | 25300 | 25799 |
| UF4 | 25800 | 26299 |
| UF5 | 26300 | 26799 |
| UF6 | 26800 | 27299 |
| UF7 | 27300 | 27799 |
| UF8 | 27800 | 28299 |
| UF9 | 28300 | 28799 |
| UE | 28800 | 29399 |
| UE1 | 29400 | 29899 |
| UE2 | 29900 | 30399 |
| UE3 | 30400 | 30999 |
| UE4 | 31000 | 31499 |
| UE5 | 31500 | 32099 |
| UE6 | 32100 | 32699 |
| UE7 | 32700 | 33199 |
| UE8 | 33200 | 33799 |
| UE9 | 33800 | 34399 |
| UD | 34400 | 34999 |
| UD1 | 35000 | 35599 |
| UD2 | 35600 | 36199 |
| UD3 | 36200 | 36799 |
| UD4 | 36800 | 37499 |
| UD5 | 37500 | 38099 |
| UD6 | 38100 | 38699 |
| UD7 | 38700 | 39399 |
| UD8 | 39400 | 39999 |
| UD9 | 40000 | 40699 |
| UC | 40700 | 41299 |
| UC1 | 41300 | 41999 |
| UC2 | 42000 | 42699 |
| UC3 | 42700 | 43399 |
| UC4 | 43400 | 43999 |
| UC5 | 44000 | 44699 |
| UC6 | 44700 | 45399 |
| UC7 | 45400 | 46199 |
| UC8 | 46200 | 46899 |
| UC9 | 46900 | 47599 |
| UB | 47600 | 48299 |
| UB1 | 48300 | 48999 |
| UB2 | 49000 | 49799 |
| UB3 | 49800 | 50499 |
| UB4 | 50500 | 51299 |
| UB5 | 51300 | 51999 |
| UB6 | 52000 | 52799 |
| UB7 | 52800 | 53599 |
| UB8 | 53600 | 54399 |
| UB9 | 54400 | 55199 |
| UA | 55200 | 55899 |
| UA1 | 55900 | 56699 |
| UA2 | 56700 | 57499 |
| UA3 | 57500 | 58399 |
| UA4 | 58400 | 59199 |
| UA5 | 59200 | 59999 |
| UA6 | 60000 | 60799 |
| UA7 | 60800 | 61699 |
| UA8 | 61700 | 62499 |
| UA9 | 62500 | 63399 |
| US | 63400 | 64199 |
| US1 | 64200 | 65099 |
| US2 | 65100 | 65999 |
| US3 | 66000 | 66799 |
| US4 | 66800 | 67699 |
| US5 | 67700 | 68599 |
| US6 | 68600 | 69499 |
| US7 | 69500 | 70399 |
| US8 | 70400 | 71399 |
| US9 | 71400 | 99999 |

## D3. Scenario stat caps (base 1200 + single_mode_scenario.max_*)

| Scenario | Spd | Sta | Pow | Gut | Wit |
|---|---|---|---|---|---|
| URA Finale | 1400 | 1400 | 1400 | 1400 | 1400 |
| Unity Cup | 1300 | 1300 | 1300 | 1300 | 1800 |
| Grand Concert | 1600 | 1300 | 1300 | 1500 | 1300 |
| Trackblazer | 1200 | 1900 | 1200 | 1200 | 1500 |

Gains above 1200 are halved (floored). Caps can be raised further by blue/green spark uncaps (Grand Concert), Meek duel wins (URA, +4 per win), Extreme Spirit Bursts (Unity Cup), and Grand Concert Great-Success concerts.

## D4. Base training values per scenario (single_mode_training_effect, Lv1 unless noted; no supports, no growth)

Facility Lv2-5 add roughly +1 main stat per level (summer rows show Lv5). Failure-rate base constants (single_mode_training.failure_rate): Speed 520→536, Stamina 507→523, Power 516→532, Guts 532→548, Wit 320→324 (Lv1→Lv5, +4/level).

| Scenario | Command | Sub | Effect |
|---|---|---|---|
| URA Finale | Speed | 1 | Spd +11, Pow +6, SP +4, Energy -21 |
| URA Finale | Power | 1 | Sta +6, Pow +9, SP +4, Energy -20 |
| URA Finale | Guts | 1 | Spd +5, Pow +5, Gut +8, SP +4, Energy -22 |
| URA Finale | Stamina | 1 | Sta +10, Gut +6, SP +4, Energy -19 |
| URA Finale | Wit | 1 | Spd +2, Wit +10, SP +5, Energy +5 |
| URA Finale | Outing (alone) | 1 | Energy +10, Mood +1 |
| URA Finale | Outing (alt) | 1 | Mood +2 |
| URA Finale | Rest (sub1/2/3 = random outcome) | 1 | Energy +30, Mood +1 |
| URA Finale | Rest (sub1/2/3 = random outcome) | 2 | Energy +20, Mood +1 |
| URA Finale | Rest (sub1/2/3 = random outcome) | 3 | Energy +10, Mood +1 |
| URA Finale | Summer rest | 1 | Energy +40, Mood +1, 101 +0 |
| URA Finale | Speed(summer Lv5) | 1 | Spd +15, Pow +8, SP +4, Energy -27 |
| URA Finale | Stamina(summer Lv5) | 1 | Sta +14, Gut +8, SP +4, Energy -25 |
| URA Finale | Power(summer Lv5) | 1 | Sta +8, Pow +13, SP +4, Energy -26 |
| URA Finale | Guts(summer Lv5) | 1 | Spd +6, Pow +5, Gut +13, SP +4, Energy -28 |
| URA Finale | Wit(summer Lv5) | 1 | Energy +5, Spd +4, Wit +14, SP +5 |
| Unity Cup | Speed | 1 | Spd +8, Pow +4, SP +4, Energy -19 |
| Unity Cup | Power | 1 | Sta +4, Pow +9, SP +4, Energy -20 |
| Unity Cup | Guts | 1 | Spd +3, Pow +3, Gut +6, SP +4, Energy -20 |
| Unity Cup | Stamina | 1 | Sta +8, Gut +6, SP +4, Energy -20 |
| Unity Cup | Wit | 1 | Spd +2, Wit +6, SP +5, Energy +5 |
| Unity Cup | Outing (alone) | 1 | Energy +10, Mood +1 |
| Unity Cup | Outing (alt) | 1 | Mood +2 |
| Unity Cup | Rest (sub1/2/3 = random outcome) | 1 | Energy +30, Mood +1 |
| Unity Cup | Rest (sub1/2/3 = random outcome) | 2 | Energy +20, Mood +1 |
| Unity Cup | Rest (sub1/2/3 = random outcome) | 3 | Energy +10, Mood +1 |
| Unity Cup | Summer rest | 1 | Energy +40, Mood +1, 101 +0 |
| Unity Cup | Speed(summer Lv5) | 1 | Spd +12, Pow +6, SP +4, Energy -25 |
| Unity Cup | Stamina(summer Lv5) | 1 | Sta +12, Gut +8, SP +4, Energy -26 |
| Unity Cup | Power(summer Lv5) | 1 | Sta +6, Pow +13, SP +4, Energy -26 |
| Unity Cup | Guts(summer Lv5) | 1 | Spd +4, Pow +4, Gut +10, SP +4, Energy -26 |
| Unity Cup | Wit(summer Lv5) | 1 | Energy +5, Spd +4, Wit +10, SP +5 |
| Grand Concert | Speed | 1 | Spd +8, Pow +4, SP +4, Energy -19 |
| Grand Concert | Power | 1 | Sta +4, Pow +9, SP +4, Energy -20 |
| Grand Concert | Guts | 1 | Spd +2, Pow +2, Gut +7, SP +4, Energy -20 |
| Grand Concert | Stamina | 1 | Sta +8, Gut +6, SP +4, Energy -20 |
| Grand Concert | Wit | 1 | Spd +2, Wit +6, SP +5, Energy +5 |
| Grand Concert | Outing (alone) | 1 | Energy +10, Mood +1 |
| Grand Concert | Outing (alt) | 1 | Mood +2 |
| Grand Concert | Rest (sub1/2/3 = random outcome) | 1 | Energy +30, Mood +1 |
| Grand Concert | Rest (sub1/2/3 = random outcome) | 2 | Energy +20, Mood +1 |
| Grand Concert | Rest (sub1/2/3 = random outcome) | 3 | Energy +10, Mood +1 |
| Grand Concert | Summer rest | 1 | Energy +40, Mood +1, 101 +0 |
| Grand Concert | Speed(summer Lv5) | 1 | Spd +12, Pow +6, SP +4, Energy -25 |
| Grand Concert | Stamina(summer Lv5) | 1 | Sta +12, Gut +8, SP +4, Energy -26 |
| Grand Concert | Power(summer Lv5) | 1 | Sta +6, Pow +13, SP +4, Energy -26 |
| Grand Concert | Guts(summer Lv5) | 1 | Spd +3, Pow +3, Gut +11, SP +4, Energy -26 |
| Grand Concert | Wit(summer Lv5) | 1 | Energy +5, Spd +4, Wit +10, SP +5 |
| Trackblazer | Speed | 1 | Spd +8, Pow +4, SP +2, Energy -19 |
| Trackblazer | Power | 1 | Sta +4, Pow +6, SP +2, Energy -18 |
| Trackblazer | Guts | 1 | Spd +3, Pow +3, Gut +6, SP +2, Energy -20 |
| Trackblazer | Stamina | 1 | Sta +7, Gut +3, SP +2, Energy -17 |
| Trackblazer | Wit | 1 | Spd +2, Wit +6, SP +3, Energy +5 |
| Trackblazer | Outing (alone) | 1 | Energy +10, Mood +1 |
| Trackblazer | Outing (alt) | 1 | Mood +2 |
| Trackblazer | Rest (sub1/2/3 = random outcome) | 1 | Energy +30, Mood +1 |
| Trackblazer | Rest (sub1/2/3 = random outcome) | 2 | Energy +20, Mood +1 |
| Trackblazer | Rest (sub1/2/3 = random outcome) | 3 | Energy +10, Mood +1 |
| Trackblazer | Summer rest | 1 | Energy +40, Mood +1, 101 +0 |
| Trackblazer | Speed(summer Lv5) | 1 | Spd +12, Pow +6, SP +2, Energy -25 |
| Trackblazer | Stamina(summer Lv5) | 1 | Sta +11, Gut +5, SP +2, Energy -23 |
| Trackblazer | Power(summer Lv5) | 1 | Sta +6, Pow +10, SP +2, Energy -24 |
| Trackblazer | Guts(summer Lv5) | 1 | Spd +4, Pow +4, Gut +10, SP +2, Energy -26 |
| Trackblazer | Wit(summer Lv5) | 1 | Energy +5, Spd +4, Wit +10, SP +3 |

## D5. Career race calendar (single_mode_program; every race offered in career)

Permission: 1=Junior only, 2=Classic only, 3=Classic+Senior, 4=Senior only, 5=Finale. Fans = 1st-place fans (before Fan Bonus). NeedFans = fans required to enter.

| Month/Half | Race | Grade | Course | Perm | 1st fans | NeedFans | Filly-only |
|---|---|---|---|---|---|---|---|
| Jan Early | Nikkei Shinshun Hai | G2 | Kyoto Turf 2400m (Medium) Right Outer | 4 | 5700 | 1800 |  |
| Jan Early | Aichi Hai | G3 | Chukyo Turf 2000m (Medium) Left | 4 | 3600 | 750 | Y |
| Jan Early | Fairy Stakes | G3 | Nakayama Turf 1600m (Mile) Right Outer | 2 | 3500 | 750 | Y |
| Jan Early | Keisei Hai | G3 | Nakayama Turf 2000m (Medium) Right Inner | 2 | 3800 | 1000 |  |
| Jan Early | Kyoto Kimpai | G3 | Kyoto Turf 1600m (Mile) Right Outer | 4 | 4100 | 1500 |  |
| Jan Early | Nakayama Kimpai | G3 | Nakayama Turf 2000m (Medium) Right Inner | 4 | 4100 | 1500 |  |
| Jan Early | Shinzan Kinen | G3 | Kyoto Turf 1600m (Mile) Right Outer | 2 | 3800 | 1000 |  |
| Jan Early | Carbuncle Stakes | OP | Nakayama Turf 1200m (Sprint) Right Outer | 4 | 2300 | 350 |  |
| Jan Early | January Stakes | OP | Nakayama Dirt 1200m (Sprint) Right | 4 | 2200 | 350 |  |
| Jan Early | Junior Cup | OP | Nakayama Turf 1600m (Mile) Right Outer | 2 | 2000 | 350 |  |
| Jan Early | Kobai Stakes | OP | Kyoto Turf 1400m (Sprint) Right Outer | 2 | 2000 | 350 | Y |
| Jan Early | Manyo Stakes | OP | Kyoto Turf 3000m (Long) Right Outer | 4 | 2400 | 350 |  |
| Jan Early | New Year Stakes | OP | Nakayama Turf 1600m (Mile) Right Outer | 4 | 2500 | 350 |  |
| Jan Early | Pollux Stakes | OP | Nakayama Dirt 1800m (Mile) Right | 4 | 2200 | 350 |  |
| Jan Early | Yodo Tankyori Stakes | OP | Kyoto Turf 1200m (Sprint) Right Inner | 4 | 2500 | 350 |  |
| Jan Early | Classic Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Jan Early | Classic Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 2 | 500 | 0 |  |
| Jan Early | Classic Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 2 | 500 | 0 |  |
| Jan Early | Classic Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 2 | 500 | 0 |  |
| Jan Early | Classic Maiden Race | Maiden | Nakayama Turf 2200m (Medium) Right Outer | 2 | 500 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Chukyo Turf 1200m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Chukyo Turf 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 1200m (Sprint) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 1400m (Sprint) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Hanshin Turf 1400m (Sprint) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Hanshin Turf 1600m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Hanshin Turf 1800m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 1600m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 1600m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 1800m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 1600m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 1800m (Mile) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 1800m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Hanshin Turf 2000m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Hanshin Turf 2200m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 2000m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 2200m (Medium) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 2400m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 2000m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 2000m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 2200m (Medium) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 2400m (Medium) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Chukyo Turf 2000m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 3200m (Long) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Turf 3000m (Long) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 2500m (Long) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Nakayama Turf 3600m (Long) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 2500m (Long) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Turf 3400m (Long) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Hanshin Turf 3000m (Long) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Dirt 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Chukyo Dirt 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Dirt 1200m (Sprint) Right | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Dirt 1400m (Sprint) Right | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Dirt 1600m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Chukyo Dirt 1800m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Dirt 1800m (Mile) Right | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Tokyo Dirt 2100m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 1 | G1 | Kyoto Dirt 1900m (Medium) Right | 5 | 7000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Chukyo Turf 1200m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Chukyo Turf 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 1200m (Sprint) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 1400m (Sprint) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Hanshin Turf 1400m (Sprint) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Hanshin Turf 1600m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Hanshin Turf 1800m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 1600m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 1600m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 1800m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 1600m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 1800m (Mile) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 1800m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Hanshin Turf 2000m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Hanshin Turf 2200m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 2000m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 2200m (Medium) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 2400m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 2000m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 2000m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 2200m (Medium) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 2400m (Medium) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Chukyo Turf 2000m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 3200m (Long) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Turf 3000m (Long) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 2500m (Long) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Nakayama Turf 3600m (Long) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 2500m (Long) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Turf 3400m (Long) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Hanshin Turf 3000m (Long) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Dirt 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Chukyo Dirt 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Dirt 1200m (Sprint) Right | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Dirt 1400m (Sprint) Right | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Dirt 1600m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Chukyo Dirt 1800m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Dirt 1800m (Mile) Right | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Tokyo Dirt 2100m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 2 | G1 | Kyoto Dirt 1900m (Medium) Right | 5 | 10000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Chukyo Turf 1200m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Chukyo Turf 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 1200m (Sprint) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 1400m (Sprint) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Hanshin Turf 1400m (Sprint) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Hanshin Turf 1600m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Hanshin Turf 1800m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 1600m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 1600m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 1800m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 1600m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 1800m (Mile) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 1800m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Hanshin Turf 2000m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Hanshin Turf 2200m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 2000m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 2200m (Medium) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 2400m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 2000m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 2000m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 2200m (Medium) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 2400m (Medium) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Chukyo Turf 2000m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 3200m (Long) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Turf 3000m (Long) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 2500m (Long) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Nakayama Turf 3600m (Long) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 2500m (Long) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Turf 3400m (Long) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Hanshin Turf 3000m (Long) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Dirt 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Chukyo Dirt 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Dirt 1200m (Sprint) Right | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Dirt 1400m (Sprint) Right | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Dirt 1600m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Chukyo Dirt 1800m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Dirt 1800m (Mile) Right | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Tokyo Dirt 2100m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | Twinkle Star Climax Race 3 | G1 | Kyoto Dirt 1900m (Medium) Right | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Chukyo Turf 1200m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Chukyo Turf 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 1200m (Sprint) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 1400m (Sprint) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Hanshin Turf 1400m (Sprint) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Hanshin Turf 1600m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Hanshin Turf 1800m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 1600m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 1600m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 1800m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 1600m (Mile) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 1800m (Mile) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 1800m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Hanshin Turf 2000m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Hanshin Turf 2200m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 2000m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 2200m (Medium) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 2400m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 2000m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 2000m (Medium) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 2200m (Medium) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 2400m (Medium) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Chukyo Turf 2000m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 3200m (Long) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Turf 3000m (Long) Right Outer | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 2500m (Long) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Nakayama Turf 3600m (Long) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 2500m (Long) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Turf 3400m (Long) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Hanshin Turf 3000m (Long) Right Inner | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Dirt 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Chukyo Dirt 1400m (Sprint) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Dirt 1200m (Sprint) Right | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Dirt 1400m (Sprint) Right | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Dirt 1600m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Chukyo Dirt 1800m (Mile) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Dirt 1800m (Mile) Right | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Tokyo Dirt 2100m (Medium) Left | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Finals | G1 | Kyoto Dirt 1900m (Medium) Right | 5 | 30000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Chukyo Turf 1200m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Chukyo Turf 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 1200m (Sprint) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 1400m (Sprint) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Hanshin Turf 1400m (Sprint) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Hanshin Turf 1600m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Hanshin Turf 1800m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 1600m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 1600m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 1800m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 1600m (Mile) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 1800m (Mile) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 1800m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Hanshin Turf 2000m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Hanshin Turf 2200m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 2000m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 2200m (Medium) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 2400m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 2000m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 2000m (Medium) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 2200m (Medium) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 2400m (Medium) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Chukyo Turf 2000m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 3200m (Long) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Turf 3000m (Long) Right Outer | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 2500m (Long) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Nakayama Turf 3600m (Long) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 2500m (Long) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Turf 3400m (Long) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Hanshin Turf 3000m (Long) Right Inner | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Dirt 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Chukyo Dirt 1400m (Sprint) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Dirt 1200m (Sprint) Right | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Dirt 1400m (Sprint) Right | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Dirt 1600m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Chukyo Dirt 1800m (Mile) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Dirt 1800m (Mile) Right | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Tokyo Dirt 2100m (Medium) Left | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Qualifier | G1 | Kyoto Dirt 1900m (Medium) Right | 5 | 7000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Chukyo Turf 1200m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Chukyo Turf 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 1200m (Sprint) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 1400m (Sprint) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Hanshin Turf 1400m (Sprint) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Hanshin Turf 1600m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Hanshin Turf 1800m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 1600m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 1600m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 1800m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 1600m (Mile) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 1800m (Mile) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 1800m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Hanshin Turf 2000m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Hanshin Turf 2200m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 2000m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 2200m (Medium) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 2400m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 2000m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 2000m (Medium) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 2200m (Medium) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 2400m (Medium) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Chukyo Turf 2000m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 3200m (Long) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Turf 3000m (Long) Right Outer | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 2500m (Long) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Nakayama Turf 3600m (Long) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 2500m (Long) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Turf 3400m (Long) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Hanshin Turf 3000m (Long) Right Inner | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Dirt 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Chukyo Dirt 1400m (Sprint) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Dirt 1200m (Sprint) Right | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Dirt 1400m (Sprint) Right | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Dirt 1600m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Chukyo Dirt 1800m (Mile) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Dirt 1800m (Mile) Right | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Tokyo Dirt 2100m (Medium) Left | 5 | 10000 | 0 |  |
| Jan Late | URA Finale Semifinal | G1 | Kyoto Dirt 1900m (Medium) Right | 5 | 10000 | 0 |  |
| Jan Late | American JCC | G2 | Nakayama Turf 2200m (Medium) Right Outer | 4 | 6200 | 1900 |  |
| Jan Late | Tokai Stakes | G2 | Chukyo Dirt 1800m (Mile) Left | 4 | 5500 | 1800 |  |
| Jan Late | Negishi Stakes | G3 | Tokyo Dirt 1400m (Sprint) Left | 4 | 3800 | 1000 |  |
| Jan Late | Silk Road Stakes | G3 | Kyoto Turf 1200m (Sprint) Right Inner | 4 | 3900 | 1250 |  |
| Jan Late | TCK Jo-o Hai | G3 | Oi Dirt 1800m (Mile) Right | 4 | 2200 | 1000 | Y |
| Jan Late | Crocus Stakes | OP | Tokyo Turf 1400m (Sprint) Left | 2 | 2000 | 350 |  |
| Jan Late | Shirafuji Stakes | OP | Tokyo Turf 2000m (Medium) Left | 4 | 2600 | 350 |  |
| Jan Late | Subaru Stakes | OP | Kyoto Dirt 1400m (Sprint) Right | 4 | 2300 | 350 |  |
| Jan Late | Wakagoma Stakes | OP | Kyoto Turf 2000m (Medium) Right Inner | 2 | 2000 | 350 |  |
| Jan Late | Classic Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Jan Late | Classic Maiden Race | Maiden | Nakayama Turf 1800m (Mile) Right Inner | 2 | 500 | 0 |  |
| Jan Late | Classic Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 2 | 500 | 0 |  |
| Jan Late | Classic Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 2 | 500 | 0 |  |
| Feb Early | Kawasaki Kinen | G1 | Kawasaki Dirt 2100m (Medium) Left | 4 | 6000 | 12000 |  |
| Feb Early | Kyoto Kinen | G2 | Kyoto Turf 2200m (Medium) Right Outer | 4 | 6200 | 1900 |  |
| Feb Early | Kisaragi Sho | G3 | Kyoto Turf 1800m (Mile) Right Outer | 2 | 3800 | 1000 |  |
| Feb Early | Kyodo News Hai | G3 | Tokyo Turf 1800m (Mile) Left | 2 | 3800 | 1000 |  |
| Feb Early | Queen Cup | G3 | Tokyo Turf 1600m (Mile) Left | 2 | 3500 | 750 | Y |
| Feb Early | Tokyo Shimbun Hai | G3 | Tokyo Turf 1600m (Mile) Left | 4 | 3900 | 1250 |  |
| Feb Early | Aldebaran Stakes | OP | Kyoto Dirt 1900m (Medium) Right | 4 | 2200 | 350 |  |
| Feb Early | Elfin Stakes | OP | Kyoto Turf 1600m (Mile) Right Outer | 2 | 2000 | 350 | Y |
| Feb Early | Rakuyo Stakes | OP | Kyoto Turf 1600m (Mile) Right Outer | 4 | 2500 | 350 |  |
| Feb Early | Valentine Stakes | OP | Tokyo Dirt 1400m (Sprint) Left | 4 | 2200 | 350 |  |
| Feb Early | Yamato Stakes | OP | Kyoto Dirt 1200m (Sprint) Right | 4 | 2200 | 350 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| Feb Early | Classic Maiden Race | Maiden | Tokyo Turf 2400m (Medium) Left | 2 | 500 | 0 |  |
| Feb Late | February Stakes | G1 | Tokyo Dirt 1600m (Mile) Left | 4 | 10000 | 12000 |  |
| Feb Late | Nakayama Kinen | G2 | Nakayama Turf 1800m (Mile) Right Inner | 4 | 6700 | 1900 |  |
| Feb Late | Diamond Stakes | G3 | Tokyo Turf 3400m (Long) Left | 4 | 4100 | 1500 |  |
| Feb Late | Hankyu Hai | G3 | Hanshin Turf 1400m (Sprint) Right Inner | 4 | 4100 | 1500 |  |
| Feb Late | Kokura Daishoten | G3 | Kokura Turf 1800m (Mile) Right | 4 | 4100 | 1500 |  |
| Feb Late | Kyoto Umamusume Stakes | G3 | Kyoto Turf 1400m (Sprint) Right Outer | 4 | 3600 | 750 | Y |
| Feb Late | Hyacinth Stakes | OP | Tokyo Dirt 1600m (Mile) Left | 2 | 1900 | 350 |  |
| Feb Late | Kitakyushu Tankyori Stakes | OP | Kokura Turf 1200m (Sprint) Right | 4 | 2300 | 350 |  |
| Feb Late | Marguerite Stakes | OP | Hanshin Turf 1200m (Sprint) Right Inner | 2 | 2000 | 350 |  |
| Feb Late | Sobu Stakes | OP | Nakayama Dirt 1800m (Mile) Right | 4 | 2200 | 350 |  |
| Feb Late | Sumire Stakes | OP | Hanshin Turf 2200m (Medium) Right Inner | 2 | 2000 | 350 |  |
| Feb Late | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| Feb Late | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Feb Late | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| Feb Late | Classic Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 2 | 500 | 0 |  |
| Feb Late | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| Feb Late | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| Mar Early | Empress Hai | G2 | Kawasaki Dirt 2100m (Medium) Left | 4 | 3500 | 1800 | Y |
| Mar Early | Fillies' Revue | G2 | Hanshin Turf 1400m (Sprint) Right Inner | 2 | 5200 | 1750 | Y |
| Mar Early | Kinko Sho | G2 | Chukyo Turf 2000m (Medium) Left | 4 | 6700 | 2000 |  |
| Mar Early | Tulip Sho | G2 | Hanshin Turf 1600m (Mile) Right Outer | 2 | 5200 | 1750 | Y |
| Mar Early | Yayoi Sho | G2 | Nakayama Turf 2000m (Medium) Right Inner | 2 | 5400 | 1750 |  |
| Mar Early | Nakayama Umamusume Stakes | G3 | Nakayama Turf 1800m (Mile) Right Inner | 4 | 3600 | 1000 | Y |
| Mar Early | Ocean Stakes | G3 | Nakayama Turf 1200m (Sprint) Right Outer | 4 | 4100 | 1500 |  |
| Mar Early | Anemone Stakes | OP | Nakayama Turf 1600m (Mile) Right Outer | 2 | 2000 | 350 | Y |
| Mar Early | Kochi Stakes | OP | Nakayama Turf 1600m (Mile) Right Outer | 4 | 2500 | 350 |  |
| Mar Early | Nigawa Stakes | OP | Hanshin Dirt 2000m (Medium) Right | 4 | 2300 | 350 |  |
| Mar Early | Osakajo Stakes | OP | Hanshin Turf 1800m (Mile) Right Outer | 4 | 2600 | 350 |  |
| Mar Early | Polaris Stakes | OP | Hanshin Dirt 1400m (Sprint) Right | 4 | 2200 | 350 |  |
| Mar Early | Shoryu Stakes | OP | Chukyo Dirt 1400m (Sprint) Left | 2 | 1800 | 350 |  |
| Mar Early | Classic Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Mar Early | Classic Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 2 | 500 | 0 |  |
| Mar Early | Classic Maiden Race | Maiden | Nakayama Turf 1800m (Mile) Right Inner | 2 | 500 | 0 |  |
| Mar Early | Classic Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 2 | 500 | 0 |  |
| Mar Early | Classic Maiden Race | Maiden | Nakayama Turf 2200m (Medium) Right Outer | 2 | 500 | 0 |  |
| Mar Early | Classic Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 2 | 500 | 0 |  |
| Mar Late | Osaka Hai | G1 | Hanshin Turf 2000m (Medium) Right Inner | 4 | 13500 | 20000 |  |
| Mar Late | Takamatsunomiya Kinen | G1 | Chukyo Turf 1200m (Sprint) Left | 4 | 13000 | 15000 |  |
| Mar Late | Diolite Kinen | G2 | Funabashi Dirt 2400m (Medium) Left | 4 | 3200 | 1800 |  |
| Mar Late | Hanshin Daishoten | G2 | Hanshin Turf 3000m (Long) Right Inner | 4 | 6700 | 2000 |  |
| Mar Late | Nikkei Sho | G2 | Nakayama Turf 2500m (Long) Right Inner | 4 | 6700 | 2000 |  |
| Mar Late | Spring Stakes | G2 | Nakayama Turf 1800m (Mile) Right Inner | 2 | 5400 | 1750 |  |
| Mar Late | Falcon Stakes | G3 | Chukyo Turf 1400m (Sprint) Left | 2 | 3800 | 1250 |  |
| Mar Late | Flower Cup | G3 | Nakayama Turf 1800m (Mile) Right Inner | 2 | 3500 | 750 | Y |
| Mar Late | Mainichi Hai | G3 | Hanshin Turf 1800m (Mile) Right Outer | 2 | 3800 | 1250 |  |
| Mar Late | March Stakes | G3 | Nakayama Dirt 1800m (Mile) Right | 4 | 3600 | 1000 |  |
| Mar Late | Chiba Stakes | OP | Nakayama Dirt 1200m (Sprint) Right | 4 | 2200 | 350 |  |
| Mar Late | Rokko Stakes | OP | Hanshin Turf 1600m (Mile) Right Outer | 4 | 2500 | 350 |  |
| Mar Late | Wakaba Stakes | OP | Hanshin Turf 2000m (Medium) Right Inner | 2 | 2000 | 350 |  |
| Mar Late | Classic Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 2 | 500 | 0 |  |
| Mar Late | Classic Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 2 | 500 | 0 |  |
| Mar Late | Classic Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Mar Late | Classic Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 2 | 500 | 0 |  |
| Mar Late | Classic Maiden Race | Maiden | Nakayama Turf 1800m (Mile) Right Inner | 2 | 500 | 0 |  |
| Mar Late | Classic Maiden Race | Maiden | Nakayama Turf 2200m (Medium) Right Outer | 2 | 500 | 0 |  |
| Apr Early | Oka Sho | G1 | Hanshin Turf 1600m (Mile) Right Outer | 2 | 10500 | 4500 | Y |
| Apr Early | Satsuki Sho | G1 | Nakayama Turf 2000m (Medium) Right Inner | 2 | 11000 | 4500 |  |
| Apr Early | Satsuki Sho | G1 | Tokyo Turf 2000m (Medium) Left | 2 | 11000 | 4500 |  |
| Apr Early | Hanshin Umamusume Stakes | G2 | Hanshin Turf 1600m (Mile) Right Outer | 4 | 5500 | 1800 | Y |
| Apr Early | New Zealand Trophy | G2 | Nakayama Turf 1600m (Mile) Right Outer | 2 | 5400 | 1750 |  |
| Apr Early | Antares Stakes | G3 | Hanshin Dirt 1800m (Mile) Right | 4 | 3600 | 1000 |  |
| Apr Early | Arlington Cup | G3 | Hanshin Turf 1600m (Mile) Right Outer | 2 | 3800 | 1250 |  |
| Apr Early | Lord Derby Challenge Trophy | G3 | Nakayama Turf 1600m (Mile) Right Outer | 4 | 3900 | 1250 |  |
| Apr Early | Marine Cup | G3 | Funabashi Dirt 1600m (Mile) Left | 3 | 2500 | 1000 |  |
| Apr Early | Azumakofuji Stakes | OP | Fukushima Dirt 1700m (Mile) Right | 4 | 2200 | 350 |  |
| Apr Early | Coral Stakes | OP | Hanshin Dirt 1400m (Sprint) Right | 4 | 2300 | 350 |  |
| Apr Early | Fukuryu Stakes | OP | Nakayama Dirt 1800m (Mile) Right | 2 | 1800 | 350 |  |
| Apr Early | Fukushima Mimpo Hai | OP | Fukushima Turf 2000m (Medium) Right | 4 | 2600 | 350 |  |
| Apr Early | Keiyo Stakes | OP | Nakayama Dirt 1200m (Sprint) Right | 4 | 2300 | 350 |  |
| Apr Early | Shunrai Stakes | OP | Nakayama Turf 1200m (Sprint) Right Outer | 4 | 2500 | 350 |  |
| Apr Early | Wasurenagusa Sho | OP | Hanshin Turf 2000m (Medium) Right Inner | 2 | 2000 | 350 | Y |
| Apr Early | Classic Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Apr Early | Classic Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 2 | 500 | 0 |  |
| Apr Early | Classic Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 2 | 500 | 0 |  |
| Apr Early | Classic Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 2 | 500 | 0 |  |
| Apr Early | Classic Maiden Race | Maiden | Nakayama Turf 2200m (Medium) Right Outer | 2 | 500 | 0 |  |
| Apr Late | Tenno Sho (Spring) | G1 | Kyoto Turf 3200m (Long) Right Outer | 4 | 15000 | 20000 |  |
| Apr Late | Tenno Sho (Spring) | G1 | Hanshin Turf 3200m (Long) Right Outer→Inner | 4 | 15000 | 20000 |  |
| Apr Late | Aoba Sho | G2 | Tokyo Turf 2400m (Medium) Left | 2 | 5400 | 1800 |  |
| Apr Late | Flora Stakes | G2 | Tokyo Turf 2000m (Medium) Left | 2 | 5200 | 1750 | Y |
| Apr Late | Milers Cup | G2 | Kyoto Turf 1600m (Mile) Right Outer | 4 | 5900 | 1900 |  |
| Apr Late | Fukushima Umamusume Stakes | G3 | Fukushima Turf 1800m (Mile) Right | 4 | 3800 | 1250 | Y |
| Apr Late | Tokyo Sprint | G3 | Oi Dirt 1200m (Sprint) Right | 4 | 2700 | 1000 |  |
| Apr Late | Oasis Stakes | OP | Tokyo Dirt 1600m (Mile) Left | 4 | 2300 | 350 |  |
| Apr Late | Sweetpea Stakes | OP | Tokyo Turf 1800m (Mile) Left | 2 | 2000 | 350 | Y |
| Apr Late | Tachibana Stakes | OP | Kyoto Turf 1400m (Sprint) Right Outer | 2 | 2000 | 350 |  |
| Apr Late | Tango Stakes | OP | Kyoto Dirt 1400m (Sprint) Right | 2 | 1800 | 350 |  |
| Apr Late | Tennozan Stakes | OP | Kyoto Dirt 1200m (Sprint) Right | 4 | 2200 | 350 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Turf 2400m (Medium) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 2 | 500 | 0 |  |
| Apr Late | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| May Early | Kashiwa Kinen | G1 | Funabashi Dirt 1600m (Mile) Left | 4 | 8000 | 12000 |  |
| May Early | NHK Mile Cup | G1 | Tokyo Turf 1600m (Mile) Left | 2 | 10500 | 5000 |  |
| May Early | Victoria Mile | G1 | Tokyo Turf 1600m (Mile) Left | 4 | 10500 | 10000 | Y |
| May Early | Keio Hai Spring Cup | G2 | Tokyo Turf 1400m (Sprint) Left | 4 | 5900 | 1900 |  |
| May Early | Kyoto Shimbun Hai | G2 | Kyoto Turf 2200m (Medium) Right Outer | 2 | 5400 | 1750 |  |
| May Early | Niigata Daishoten | G3 | Niigata Turf 2000m (Medium) Left Outer | 4 | 4100 | 1500 |  |
| May Early | Brilliant Stakes | OP | Tokyo Dirt 2100m (Medium) Left | 4 | 2300 | 350 |  |
| May Early | Kurama Stakes | OP | Kyoto Turf 1200m (Sprint) Right Inner | 4 | 2300 | 350 |  |
| May Early | Metropolitan Stakes | OP | Tokyo Turf 2400m (Medium) Left | 4 | 2600 | 350 |  |
| May Early | Miyakooji Stakes | OP | Kyoto Turf 1800m (Mile) Right Outer | 4 | 2600 | 350 |  |
| May Early | Principal Stakes | OP | Tokyo Turf 2000m (Medium) Left | 2 | 2000 | 350 |  |
| May Early | Ritto Stakes | OP | Kyoto Dirt 1400m (Sprint) Right | 4 | 2300 | 350 |  |
| May Early | Seiryu Stakes | OP | Tokyo Dirt 1600m (Mile) Left | 2 | 1800 | 350 |  |
| May Early | Tanigawadake Stakes | OP | Niigata Turf 1600m (Mile) Left Outer | 4 | 2500 | 350 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| May Early | Classic Maiden Race | Maiden | Tokyo Turf 2300m (Medium) Left | 2 | 500 | 0 |  |
| May Late | Japanese Oaks | G1 | Tokyo Turf 2400m (Medium) Left | 2 | 11000 | 6000 | Y |
| May Late | Tokyo Yushun (Japanese Derby) | G1 | Tokyo Turf 2400m (Medium) Left | 2 | 20000 | 6000 |  |
| May Late | Meguro Kinen | G2 | Tokyo Turf 2500m (Long) Left | 4 | 5700 | 1800 |  |
| May Late | Aoi Stakes | G3 | Kyoto Turf 1200m (Sprint) Right Inner | 2 | 3800 | 1250 |  |
| May Late | Heian Stakes | G3 | Kyoto Dirt 1900m (Medium) Right | 4 | 3600 | 1000 |  |
| May Late | Azuchijo Stakes | OP | Kyoto Turf 1400m (Sprint) Right Outer | 4 | 2500 | 350 |  |
| May Late | Hosu Stakes | OP | Kyoto Dirt 1800m (Mile) Right | 2 | 1900 | 350 |  |
| May Late | Idaten Stakes | OP | Niigata Turf 1000m (Sprint) Straight | 4 | 2300 | 350 |  |
| May Late | Keyaki Stakes | OP | Tokyo Dirt 1400m (Sprint) Left | 4 | 2200 | 350 |  |
| May Late | May Stakes | OP | Tokyo Turf 1800m (Mile) Left | 4 | 2400 | 350 |  |
| May Late | Shirayuri Stakes | OP | Kyoto Turf 1800m (Mile) Right Outer | 2 | 2000 | 350 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 2 | 500 | 0 |  |
| May Late | Classic Maiden Race | Maiden | Tokyo Turf 2400m (Medium) Left | 2 | 500 | 0 |  |
| Jun Early | Yasuda Kinen | G1 | Tokyo Turf 1600m (Mile) Left | 3 | 13000 | 15000 |  |
| Jun Early | Kanto Oaks | G2 | Kawasaki Dirt 2100m (Medium) Left | 2 | 3500 | 1800 | Y |
| Jun Early | Epsom Cup | G3 | Tokyo Turf 1800m (Mile) Left | 3 | 4100 | 1500 |  |
| Jun Early | Mermaid Stakes | G3 | Hanshin Turf 2000m (Medium) Right Inner | 3 | 3600 | 1000 | Y |
| Jun Early | Naruo Kinen | G3 | Hanshin Turf 2000m (Medium) Right Inner | 3 | 4100 | 1500 |  |
| Jun Early | Sleipnir Stakes | OP | Tokyo Dirt 2100m (Medium) Left | 3 | 2200 | 350 |  |
| Jun Early | Tempozan Stakes | OP | Hanshin Dirt 1400m (Sprint) Right | 3 | 2200 | 350 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| Jun Early | Classic Maiden Race | Maiden | Tokyo Turf 2400m (Medium) Left | 2 | 500 | 0 |  |
| Jun Early | Junior Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Jun Late | Takarazuka Kinen | G1 | Hanshin Turf 2200m (Medium) Right Inner | 3 | 15000 | 20000 |  |
| Jun Late | Takarazuka Kinen | G1 | Kyoto Turf 2200m (Medium) Right Outer | 4 | 15000 | 20000 |  |
| Jun Late | Takarazuka Kinen | G1 | Hanshin Turf 2200m (Medium) Right Inner | 2 | 15000 | 20000 |  |
| Jun Late | Teio Sho | G1 | Oi Dirt 2000m (Medium) Right | 4 | 6000 | 12000 |  |
| Jun Late | Hakodate Sprint Stakes | G3 | Hakodate Turf 1200m (Sprint) Right | 3 | 3900 | 1250 |  |
| Jun Late | Unicorn Stakes | G3 | Tokyo Dirt 1600m (Mile) Left | 2 | 3500 | 750 |  |
| Jun Late | Akhalteke Stakes | OP | Tokyo Dirt 1600m (Mile) Left | 3 | 2200 | 350 |  |
| Jun Late | Onuma Stakes | OP | Hakodate Dirt 1700m (Mile) Right | 3 | 2300 | 350 |  |
| Jun Late | Paradise Stakes | OP | Tokyo Turf 1400m (Sprint) Left | 3 | 2500 | 350 |  |
| Jun Late | Sannomiya Stakes | OP | Hanshin Dirt 1800m (Mile) Right | 3 | 2200 | 350 |  |
| Jun Late | Yonago Stakes | OP | Hanshin Turf 1600m (Mile) Right Outer | 3 | 2500 | 350 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Dirt 2100m (Medium) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Turf 2400m (Medium) Left | 2 | 500 | 0 |  |
| Jun Late | Classic Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 2 | 500 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Nakayama Turf 1800m (Mile) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Nakayama Turf 2000m (Medium) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Tokyo Dirt 1300m (Sprint) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Tokyo Dirt 1600m (Mile) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Tokyo Turf 2000m (Medium) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Niigata Turf 2000m (Medium) Left Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Chukyo Turf 2000m (Medium) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Kyoto Turf 1600m (Mile) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Kyoto Turf 2000m (Medium) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Sapporo Turf 2000m (Medium) Right | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Hanshin Turf 2000m (Medium) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Hanshin Turf 1600m (Mile) Right Outer | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Chukyo Turf 1600m (Mile) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Hanshin Turf 1200m (Sprint) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Hakodate Turf 1800m (Mile) Right | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Nakayama Turf 1600m (Mile) Right Outer | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Niigata Turf 1600m (Mile) Left Outer | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Sapporo Turf 1500m (Mile) Right | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Tokyo Turf 1600m (Mile) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Tokyo Turf 1800m (Mile) Left | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Sapporo Turf 1200m (Sprint) Right | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Nakayama Dirt 1800m (Mile) Right | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Kyoto Turf 1200m (Sprint) Right Inner | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Hanshin Dirt 1800m (Mile) Right | 1 | 700 | 0 |  |
| Jun Late | Junior Make Debut | Debut | Kokura Turf 1200m (Sprint) Right | 1 | 700 | 0 |  |
| Jul Early | Japan Dirt Derby | G1 | Oi Dirt 2000m (Medium) Right | 2 | 4500 | 4000 |  |
| Jul Early | CBC Sho | G3 | Chukyo Turf 1200m (Sprint) Left | 3 | 3900 | 1250 |  |
| Jul Early | Hakodate Kinen | G3 | Hakodate Turf 2000m (Medium) Right | 3 | 4100 | 1500 |  |
| Jul Early | Procyon Stakes | G3 | Chukyo Dirt 1400m (Sprint) Left | 3 | 3600 | 1000 |  |
| Jul Early | Radio Nikkei Sho | G3 | Fukushima Turf 1800m (Mile) Right | 2 | 3800 | 1250 |  |
| Jul Early | Sparking Lady Cup | G3 | Kawasaki Dirt 1600m (Mile) Left | 3 | 2500 | 1000 | Y |
| Jul Early | Tanabata Sho | G3 | Fukushima Turf 2000m (Medium) Right | 3 | 4100 | 1500 |  |
| Jul Early | Marine Stakes | OP | Hakodate Dirt 1700m (Mile) Right | 3 | 2200 | 350 |  |
| Jul Early | Meitetsu Hai | OP | Chukyo Dirt 1800m (Mile) Left | 3 | 2300 | 350 |  |
| Jul Early | Tomoe Sho | OP | Hakodate Turf 1800m (Mile) Right | 3 | 2400 | 350 |  |
| Jul Early | Classic Maiden Race | Maiden | Fukushima Turf 1800m (Mile) Right | 2 | 500 | 0 |  |
| Jul Early | Classic Maiden Race | Maiden | Fukushima Dirt 1150m (Sprint) Right | 2 | 500 | 0 |  |
| Jul Early | Classic Maiden Race | Maiden | Fukushima Turf 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Jul Early | Classic Maiden Race | Maiden | Fukushima Dirt 1700m (Mile) Right | 2 | 500 | 0 |  |
| Jul Early | Classic Maiden Race | Maiden | Fukushima Turf 2000m (Medium) Right | 2 | 500 | 0 |  |
| Jul Early | Classic Maiden Race | Maiden | Fukushima Turf 2600m (Long) Right | 2 | 500 | 0 |  |
| Jul Early | Junior Maiden Race | Maiden | Fukushima Dirt 1150m (Sprint) Right | 1 | 500 | 0 |  |
| Jul Early | Junior Maiden Race | Maiden | Fukushima Turf 1200m (Sprint) Right | 1 | 500 | 0 |  |
| Jul Early | Junior Maiden Race | Maiden | Fukushima Turf 1800m (Mile) Right | 1 | 500 | 0 |  |
| Jul Late | Chukyo Kinen | G3 | Chukyo Turf 1600m (Mile) Left | 3 | 3900 | 1250 |  |
| Jul Late | Hakodate Junior Stakes | G3 | Hakodate Turf 1200m (Sprint) Right | 1 | 3100 | 350 |  |
| Jul Late | Ibis Summer Dash | G3 | Niigata Turf 1000m (Sprint) Straight | 3 | 3900 | 1250 |  |
| Jul Late | Mercury Cup | G3 | Morioka Dirt 2000m (Medium) Left | 3 | 2300 | 1000 |  |
| Jul Late | Queen Stakes | G3 | Sapporo Turf 1800m (Mile) Right | 3 | 3600 | 1000 | Y |
| Jul Late | Chukyo Junior Stakes | OP | Chukyo Turf 1600m (Mile) Left | 1 | 1600 | 350 |  |
| Jul Late | Fukushima TV Open | OP | Fukushima Turf 1200m (Sprint) Right | 3 | 2300 | 350 |  |
| Jul Late | Classic Maiden Race | Maiden | Fukushima Dirt 1700m (Mile) Right | 2 | 500 | 0 |  |
| Jul Late | Classic Maiden Race | Maiden | Fukushima Dirt 1150m (Sprint) Right | 2 | 500 | 0 |  |
| Jul Late | Classic Maiden Race | Maiden | Fukushima Turf 1800m (Mile) Right | 2 | 500 | 0 |  |
| Jul Late | Classic Maiden Race | Maiden | Fukushima Turf 1200m (Sprint) Right | 2 | 500 | 0 |  |
| Jul Late | Classic Maiden Race | Maiden | Fukushima Turf 2000m (Medium) Right | 2 | 500 | 0 |  |
| Jul Late | Junior Maiden Race | Maiden | Fukushima Turf 1800m (Mile) Right | 1 | 500 | 0 |  |
| Jul Late | Junior Maiden Race | Maiden | Fukushima Turf 1200m (Sprint) Right | 1 | 500 | 0 |  |
| Aug Early | Elm Stakes | G3 | Sapporo Dirt 1700m (Mile) Right | 3 | 3600 | 1000 |  |
| Aug Early | Kokura Kinen | G3 | Kokura Turf 2000m (Medium) Right | 3 | 4100 | 1500 |  |
| Aug Early | Leopard Stakes | G3 | Niigata Dirt 1800m (Mile) Left | 2 | 4000 | 1250 |  |
| Aug Early | Sekiya Kinen | G3 | Niigata Turf 1600m (Mile) Left Outer | 3 | 3900 | 1250 |  |
| Aug Early | Aso Stakes | OP | Kokura Dirt 1700m (Mile) Right | 3 | 2200 | 350 |  |
| Aug Early | Cosmos Sho | OP | Sapporo Turf 1800m (Mile) Right | 1 | 1600 | 350 |  |
| Aug Early | Dahlia Sho | OP | Niigata Turf 1400m (Sprint) Left Inner | 1 | 1600 | 350 |  |
| Aug Early | Kanetsu Stakes | OP | Niigata Turf 1800m (Mile) Left Outer | 3 | 2400 | 350 |  |
| Aug Early | Phoenix Sho | OP | Kokura Turf 1200m (Sprint) Right | 1 | 1600 | 350 |  |
| Aug Early | Sapporo Nikkei Open | OP | Sapporo Turf 2600m (Long) Right | 3 | 2600 | 350 |  |
| Aug Early | UHB Sho | OP | Sapporo Turf 1200m (Sprint) Right | 3 | 2300 | 350 |  |
| Aug Early | Classic Maiden Race | Maiden | Niigata Turf 1000m (Sprint) Straight | 2 | 500 | 0 |  |
| Aug Early | Classic Maiden Race | Maiden | Niigata Dirt 1200m (Sprint) Left | 2 | 500 | 0 |  |
| Aug Early | Classic Maiden Race | Maiden | Niigata Turf 1600m (Mile) Left Outer | 2 | 500 | 0 |  |
| Aug Early | Classic Maiden Race | Maiden | Niigata Turf 1800m (Mile) Left Outer | 2 | 500 | 0 |  |
| Aug Early | Classic Maiden Race | Maiden | Niigata Dirt 1800m (Mile) Left | 2 | 500 | 0 |  |
| Aug Early | Classic Maiden Race | Maiden | Niigata Turf 2000m (Medium) Left Inner | 2 | 500 | 0 |  |
| Aug Early | Junior Maiden Race | Maiden | Niigata Turf 1000m (Sprint) Straight | 1 | 500 | 0 |  |
| Aug Early | Junior Maiden Race | Maiden | Niigata Turf 1200m (Sprint) Left Inner | 1 | 500 | 0 |  |
| Aug Early | Junior Maiden Race | Maiden | Niigata Turf 1600m (Mile) Left Outer | 1 | 500 | 0 |  |
| Aug Early | Junior Maiden Race | Maiden | Niigata Turf 1800m (Mile) Left Outer | 1 | 500 | 0 |  |
| Aug Late | Sapporo Kinen | G2 | Sapporo Turf 2000m (Medium) Right | 3 | 7000 | 2000 |  |
| Aug Late | Cluster Cup | G3 | Morioka Dirt 1200m (Sprint) Left | 3 | 2300 | 1000 |  |
| Aug Late | Keeneland Cup | G3 | Sapporo Turf 1200m (Sprint) Right | 3 | 4100 | 1500 |  |
| Aug Late | Kitakyushu Kinen | G3 | Kokura Turf 1200m (Sprint) Right | 3 | 3900 | 1250 |  |
| Aug Late | Niigata Junior Stakes | G3 | Niigata Turf 1600m (Mile) Left Outer | 1 | 3100 | 350 |  |
| Aug Late | BSN Sho | OP | Niigata Dirt 1800m (Mile) Left | 3 | 2300 | 350 |  |
| Aug Late | Clover Sho | OP | Sapporo Turf 1500m (Mile) Right | 1 | 1600 | 350 |  |
| Aug Late | Kokura Nikkei Open | OP | Kokura Turf 1800m (Mile) Right | 3 | 2400 | 350 |  |
| Aug Late | NST Sho | OP | Niigata Dirt 1200m (Sprint) Left | 3 | 2200 | 350 |  |
| Aug Late | Toki Stakes | OP | Niigata Turf 1400m (Sprint) Left Inner | 3 | 2500 | 350 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Dirt 1800m (Mile) Left | 2 | 500 | 0 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Dirt 1200m (Sprint) Left | 2 | 500 | 0 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Turf 1800m (Mile) Left Outer | 2 | 500 | 0 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Turf 2000m (Medium) Left Inner | 2 | 500 | 0 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Turf 1400m (Sprint) Left Inner | 2 | 500 | 0 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Turf 1000m (Sprint) Straight | 2 | 500 | 0 |  |
| Aug Late | Classic Maiden Race | Maiden | Niigata Turf 2400m (Medium) Left Inner | 2 | 500 | 0 |  |
| Aug Late | Junior Maiden Race | Maiden | Niigata Turf 1800m (Mile) Left Outer | 1 | 500 | 0 |  |
| Aug Late | Junior Maiden Race | Maiden | Niigata Turf 1000m (Sprint) Straight | 1 | 500 | 0 |  |
| Aug Late | Junior Maiden Race | Maiden | Niigata Turf 1600m (Mile) Left Outer | 1 | 500 | 0 |  |
| Aug Late | Junior Maiden Race | Maiden | Niigata Dirt 1200m (Sprint) Left | 1 | 500 | 0 |  |
| Aug Late | Junior Maiden Race | Maiden | Niigata Turf 1400m (Sprint) Left Inner | 1 | 500 | 0 |  |
| Aug Late | Junior Maiden Race | Maiden | Niigata Dirt 1800m (Mile) Left | 1 | 500 | 0 |  |
| Sep Early | Centaur Stakes | G2 | Hanshin Turf 1200m (Sprint) Right Inner | 3 | 5900 | 1900 |  |
| Sep Early | Rose Stakes | G2 | Hanshin Turf 1800m (Mile) Right Outer | 2 | 5200 | 1750 | Y |
| Sep Early | Keisei Hai Autumn Handicap | G3 | Nakayama Turf 1600m (Mile) Right Outer | 3 | 3900 | 1250 |  |
| Sep Early | Kokura Junior Stakes | G3 | Kokura Turf 1200m (Sprint) Right | 1 | 3100 | 350 |  |
| Sep Early | Niigata Kinen | G3 | Niigata Turf 2000m (Medium) Left Outer | 3 | 4100 | 1500 |  |
| Sep Early | Sapporo Junior Stakes | G3 | Sapporo Turf 1800m (Mile) Right | 1 | 3100 | 350 |  |
| Sep Early | Shion Stakes | G3 | Nakayama Turf 2000m (Medium) Right Inner | 2 | 3500 | 1000 | Y |
| Sep Early | Enif Stakes | OP | Hanshin Dirt 1400m (Sprint) Right | 3 | 2300 | 350 |  |
| Sep Early | Nojigiku Stakes | OP | Hanshin Turf 1800m (Mile) Right Outer | 1 | 1600 | 350 |  |
| Sep Early | Radio Nippon Sho | OP | Nakayama Dirt 1800m (Mile) Right | 3 | 2200 | 350 |  |
| Sep Early | Suzuran Sho | OP | Sapporo Turf 1200m (Sprint) Right | 1 | 1600 | 350 |  |
| Sep Early | Tancho Stakes | OP | Sapporo Turf 2600m (Long) Right | 3 | 2400 | 350 |  |
| Sep Early | Aster Sho | Pre-OP | Nakayama Turf 1600m (Mile) Right Outer | 1 | 1000 | 350 |  |
| Sep Early | Junior Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 1 | 500 | 0 |  |
| Sep Early | Junior Maiden Race | Maiden | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 500 | 0 |  |
| Sep Early | Junior Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 1 | 500 | 0 |  |
| Sep Early | Junior Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 1 | 500 | 0 |  |
| Sep Early | Junior Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 1 | 500 | 0 |  |
| Sep Late | Sprinters Stakes | G1 | Nakayama Turf 1200m (Sprint) Right Outer | 3 | 13000 | 15000 |  |
| Sep Late | All Comers | G2 | Nakayama Turf 2200m (Medium) Right Outer | 3 | 6700 | 2000 |  |
| Sep Late | Kobe Shimbun Hai | G2 | Hanshin Turf 2400m (Medium) Right Outer | 2 | 5400 | 1750 |  |
| Sep Late | Sazanka TV Hai | G2 | Funabashi Dirt 1800m (Mile) Left | 3 | 3200 | 1800 |  |
| Sep Late | St. Lite Kinen | G2 | Nakayama Turf 2200m (Medium) Right Outer | 2 | 5400 | 1750 |  |
| Sep Late | Sirius Stakes | G3 | Hanshin Dirt 2000m (Medium) Right | 3 | 3600 | 1000 |  |
| Sep Late | Canna Stakes | OP | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 1600 | 350 |  |
| Sep Late | Fuyo Stakes | OP | Nakayama Turf 2000m (Medium) Right Inner | 1 | 1600 | 350 |  |
| Sep Late | Kikyo Stakes | OP | Hanshin Turf 1400m (Sprint) Right Inner | 1 | 1600 | 350 |  |
| Sep Late | Nagatsuki Stakes | OP | Nakayama Dirt 1200m (Sprint) Right | 3 | 2200 | 350 |  |
| Sep Late | Port Island Stakes | OP | Hanshin Turf 1600m (Mile) Right Outer | 3 | 2500 | 350 |  |
| Sep Late | Saffron Sho | Pre-OP | Nakayama Turf 1600m (Mile) Right Outer | 1 | 1000 | 350 | Y |
| Sep Late | Junior Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 1 | 500 | 0 |  |
| Sep Late | Junior Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 1 | 500 | 0 |  |
| Sep Late | Junior Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 1 | 500 | 0 |  |
| Sep Late | Junior Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 1 | 500 | 0 |  |
| Sep Late | Junior Maiden Race | Maiden | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 500 | 0 |  |
| Sep Late | Junior Maiden Race | Maiden | Nakayama Turf 1800m (Mile) Right Inner | 1 | 500 | 0 |  |
| Oct Early | M.C. Nambu Hai | G1 | Morioka Dirt 1600m (Mile) Left | 3 | 6000 | 12000 |  |
| Oct Early | Fuchu Umamusume Stakes | G2 | Tokyo Turf 1800m (Mile) Left | 3 | 5500 | 1800 | Y |
| Oct Early | Kyoto Daishoten | G2 | Kyoto Turf 2400m (Medium) Right Outer | 3 | 6700 | 2000 |  |
| Oct Early | Ladies' Prelude | G2 | Oi Dirt 1800m (Mile) Right | 3 | 3100 | 1800 | Y |
| Oct Early | Mainichi Okan | G2 | Tokyo Turf 1800m (Mile) Left | 3 | 6700 | 2000 |  |
| Oct Early | Tokyo Hai | G2 | Oi Dirt 1200m (Sprint) Right | 3 | 3500 | 1800 |  |
| Oct Early | Saudi Arabia Royal Cup | G3 | Tokyo Turf 1600m (Mile) Left | 1 | 3300 | 350 |  |
| Oct Early | Green Channel Cup | OP | Tokyo Dirt 1400m (Sprint) Left | 3 | 2300 | 350 |  |
| Oct Early | Momiji Stakes | OP | Kyoto Turf 1400m (Sprint) Right Outer | 1 | 1600 | 350 |  |
| Oct Early | October Stakes | OP | Tokyo Turf 2000m (Medium) Left | 3 | 2600 | 350 |  |
| Oct Early | Opal Stakes | OP | Kyoto Turf 1200m (Sprint) Right Inner | 3 | 2500 | 350 |  |
| Oct Early | Shinetsu Stakes | OP | Niigata Turf 1400m (Sprint) Left Inner | 3 | 2500 | 350 |  |
| Oct Early | Uzumasa Stakes | OP | Kyoto Dirt 1800m (Mile) Right | 3 | 2200 | 350 |  |
| Oct Early | Platanus Sho | Pre-OP | Tokyo Dirt 1600m (Mile) Left | 1 | 1000 | 350 |  |
| Oct Early | Rindo Sho | Pre-OP | Kyoto Turf 1400m (Sprint) Right Outer | 1 | 1000 | 350 | Y |
| Oct Early | Shigiku Sho | Pre-OP | Kyoto Turf 2000m (Medium) Right Inner | 1 | 1000 | 350 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 1 | 500 | 0 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 1 | 500 | 0 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 1 | 500 | 0 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 1 | 500 | 0 |  |
| Oct Early | Junior Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 1 | 500 | 0 |  |
| Oct Late | Kikuka Sho | G1 | Kyoto Turf 3000m (Long) Right Outer | 2 | 12000 | 7500 |  |
| Oct Late | Shuka Sho | G1 | Kyoto Turf 2000m (Medium) Right Inner | 2 | 10000 | 7500 | Y |
| Oct Late | Tenno Sho (Autumn) | G1 | Tokyo Turf 2000m (Medium) Left | 3 | 15000 | 20000 |  |
| Oct Late | Tenno Sho (Autumn) | G1 | Tokyo Turf 2000m (Medium) Left | 4 | 15000 | 20000 |  |
| Oct Late | Tenno Sho (Autumn) | G1 | Tokyo Turf 2000m (Medium) Left | 2 | 15000 | 20000 |  |
| Oct Late | Fuji Stakes | G2 | Tokyo Turf 1600m (Mile) Left | 3 | 5900 | 1900 |  |
| Oct Late | Swan Stakes | G2 | Kyoto Turf 1400m (Sprint) Right Outer | 3 | 5900 | 1900 |  |
| Oct Late | Artemis Stakes | G3 | Tokyo Turf 1600m (Mile) Left | 1 | 2900 | 350 | Y |
| Oct Late | Brazil Cup | OP | Tokyo Dirt 2100m (Medium) Left | 3 | 2300 | 350 |  |
| Oct Late | Cassiopeia Stakes | OP | Kyoto Turf 1800m (Mile) Right Outer | 3 | 2600 | 350 |  |
| Oct Late | Hagi Stakes | OP | Kyoto Turf 1800m (Mile) Right Outer | 1 | 1700 | 350 |  |
| Oct Late | Ivy Stakes | OP | Tokyo Turf 1800m (Mile) Left | 1 | 1700 | 350 |  |
| Oct Late | Lumiere Autumn Dash | OP | Niigata Turf 1000m (Sprint) Straight | 3 | 2500 | 350 |  |
| Oct Late | Muromachi Stakes | OP | Kyoto Dirt 1200m (Sprint) Right | 3 | 2200 | 350 |  |
| Oct Late | Nadeshiko Sho | Pre-OP | Kyoto Dirt 1400m (Sprint) Right | 1 | 1000 | 350 |  |
| Oct Late | Junior Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Oct Late | Junior Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Oct Late | Junior Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 1 | 500 | 0 |  |
| Oct Late | Junior Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 1 | 500 | 0 |  |
| Oct Late | Junior Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 1 | 500 | 0 |  |
| Oct Late | Junior Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 1 | 500 | 0 |  |
| Nov Early | JBC Classic | G1 | Oi Dirt 2000m (Medium) Right | 3 | 8000 | 12000 |  |
| Nov Early | JBC Classic | G1 | Kawasaki Dirt 2100m (Medium) Left | 3 | 8000 | 12000 |  |
| Nov Early | JBC Classic | G1 | Funabashi Dirt 1800m (Mile) Left | 3 | 8000 | 12000 |  |
| Nov Early | JBC Classic | G1 | Morioka Dirt 2000m (Medium) Left | 3 | 8000 | 12000 |  |
| Nov Early | JBC Ladies� Classic | G1 | Oi Dirt 1800m (Mile) Right | 3 | 4100 | 12000 | Y |
| Nov Early | JBC Ladies� Classic | G1 | Kawasaki Dirt 1600m (Mile) Left | 3 | 4100 | 12000 | Y |
| Nov Early | JBC Ladies� Classic | G1 | Funabashi Dirt 1600m (Mile) Left | 3 | 4100 | 12000 | Y |
| Nov Early | JBC Ladies� Classic | G1 | Morioka Dirt 1800m (Mile) Left | 3 | 4100 | 12000 | Y |
| Nov Early | JBC Sprint | G1 | Oi Dirt 1200m (Sprint) Right | 3 | 6000 | 12000 |  |
| Nov Early | JBC Sprint | G1 | Kawasaki Dirt 1400m (Sprint) Left | 3 | 6000 | 12000 |  |
| Nov Early | JBC Sprint | G1 | Funabashi Dirt 1000m (Sprint) Left | 3 | 6000 | 12000 |  |
| Nov Early | JBC Sprint | G1 | Morioka Dirt 1200m (Sprint) Left | 3 | 6000 | 12000 |  |
| Nov Early | Queen Elizabeth II Cup | G1 | Kyoto Turf 2200m (Medium) Right Outer | 3 | 10500 | 10000 | Y |
| Nov Early | Copa Republica Argentina | G2 | Tokyo Turf 2500m (Long) Left | 3 | 5700 | 1900 |  |
| Nov Early | Daily Hai Junior Stakes | G2 | Kyoto Turf 1600m (Mile) Right Outer | 1 | 3800 | 375 |  |
| Nov Early | Keio Hai Junior Stakes | G2 | Tokyo Turf 1400m (Sprint) Left | 1 | 3800 | 375 |  |
| Nov Early | Fantasy Stakes | G3 | Kyoto Turf 1400m (Sprint) Right Outer | 1 | 2900 | 350 | Y |
| Nov Early | Fukushima Kinen | G3 | Fukushima Turf 2000m (Medium) Right | 3 | 4100 | 1500 |  |
| Nov Early | Miyako Stakes | G3 | Kyoto Dirt 1800m (Mile) Right | 3 | 3800 | 750 |  |
| Nov Early | Musashino Stakes | G3 | Tokyo Dirt 1600m (Mile) Left | 3 | 3800 | 1250 |  |
| Nov Early | Fukushima Junior Stakes | OP | Fukushima Turf 1200m (Sprint) Right | 1 | 1600 | 350 |  |
| Nov Early | Oro Cup | OP | Tokyo Turf 1400m (Sprint) Left | 3 | 2500 | 350 |  |
| Nov Early | Hyakunichiso Tokubetsu | Pre-OP | Tokyo Turf 2000m (Medium) Left | 1 | 1000 | 350 |  |
| Nov Early | Kigiku Sho | Pre-OP | Kyoto Turf 2000m (Medium) Right Inner | 1 | 1000 | 350 |  |
| Nov Early | Kimmokusei Tokubetsu | Pre-OP | Fukushima Turf 1800m (Mile) Right | 1 | 1000 | 350 |  |
| Nov Early | Oxalis Sho | Pre-OP | Tokyo Dirt 1400m (Sprint) Left | 1 | 1000 | 350 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 1 | 500 | 0 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 1 | 500 | 0 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 1 | 500 | 0 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 1 | 500 | 0 |  |
| Nov Early | Junior Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 1 | 500 | 0 |  |
| Nov Late | Japan Cup | G1 | Tokyo Turf 2400m (Medium) Left | 3 | 30000 | 25000 |  |
| Nov Late | Japan Cup | G1 | Tokyo Turf 2400m (Medium) Left | 4 | 30000 | 25000 |  |
| Nov Late | Japan Cup | G1 | Tokyo Turf 2400m (Medium) Left | 2 | 30000 | 25000 |  |
| Nov Late | Mile Championship | G1 | Kyoto Turf 1600m (Mile) Right Outer | 3 | 11000 | 15000 |  |
| Nov Late | Keihan Hai | G3 | Kyoto Turf 1200m (Sprint) Right Inner | 3 | 3900 | 1250 |  |
| Nov Late | Kyoto Junior Stakes | G3 | Kyoto Turf 2000m (Medium) Right Inner | 1 | 3300 | 350 |  |
| Nov Late | Tokyo Sports Hai Junior Stakes | G3 | Tokyo Turf 1800m (Mile) Left | 1 | 3300 | 350 |  |
| Nov Late | Andromeda Stakes | OP | Kyoto Turf 2000m (Medium) Right Inner | 3 | 2600 | 350 |  |
| Nov Late | Autumn Leaf Stakes | OP | Kyoto Dirt 1200m (Sprint) Right | 3 | 2200 | 350 |  |
| Nov Late | Capital Stakes | OP | Tokyo Turf 1600m (Mile) Left | 3 | 2500 | 350 |  |
| Nov Late | Fukushima Minyu Cup | OP | Fukushima Dirt 1700m (Mile) Right | 3 | 2300 | 350 |  |
| Nov Late | Shimotsuki Stakes | OP | Tokyo Dirt 1400m (Sprint) Left | 3 | 2200 | 350 |  |
| Nov Late | Akamatsu Sho | Pre-OP | Tokyo Turf 1600m (Mile) Left | 1 | 1000 | 350 | Y |
| Nov Late | Begonia Sho | Pre-OP | Tokyo Turf 1600m (Mile) Left | 1 | 1000 | 350 |  |
| Nov Late | Cattleya Sho | Pre-OP | Tokyo Dirt 1600m (Mile) Left | 1 | 1000 | 350 |  |
| Nov Late | Habotan Sho | Pre-OP | Nakayama Turf 2000m (Medium) Right Inner | 1 | 1000 | 350 |  |
| Nov Late | Koyamaki Sho | Pre-OP | Chukyo Turf 1600m (Mile) Left | 1 | 1000 | 350 |  |
| Nov Late | Mochinoki Sho | Pre-OP | Kyoto Dirt 1800m (Mile) Right | 1 | 1000 | 350 |  |
| Nov Late | Shiragiku Sho | Pre-OP | Kyoto Turf 1600m (Mile) Right Outer | 1 | 1000 | 350 | Y |
| Nov Late | Shumeigiku Sho | Pre-OP | Kyoto Turf 1400m (Sprint) Right Outer | 1 | 1000 | 350 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Dirt 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Dirt 1300m (Sprint) Left | 1 | 500 | 0 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Turf 1400m (Sprint) Left | 1 | 500 | 0 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Turf 1600m (Mile) Left | 1 | 500 | 0 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Turf 1800m (Mile) Left | 1 | 500 | 0 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Dirt 1600m (Mile) Left | 1 | 500 | 0 |  |
| Nov Late | Junior Maiden Race | Maiden | Tokyo Turf 2000m (Medium) Left | 1 | 500 | 0 |  |
| Dec Early | Asahi Hai Futurity Stakes | G1 | Hanshin Turf 1600m (Mile) Right Outer | 1 | 7000 | 1000 |  |
| Dec Early | Champions Cup | G1 | Chukyo Dirt 1800m (Mile) Left | 3 | 10000 | 12000 |  |
| Dec Early | Hanshin Juvenile Fillies | G1 | Hanshin Turf 1600m (Mile) Right Outer | 1 | 6500 | 1000 | Y |
| Dec Early | Stayers Stakes | G2 | Nakayama Turf 3600m (Long) Right Inner | 3 | 6200 | 2000 |  |
| Dec Early | Capella Stakes | G3 | Nakayama Dirt 1200m (Sprint) Right | 3 | 3600 | 1000 |  |
| Dec Early | Challenge Cup | G3 | Hanshin Turf 2000m (Medium) Right Inner | 3 | 4100 | 1500 |  |
| Dec Early | Chunichi Shimbun Hai | G3 | Chukyo Turf 2000m (Medium) Left | 3 | 4100 | 1500 |  |
| Dec Early | Queen Sho | G3 | Funabashi Dirt 1800m (Mile) Left | 3 | 2100 | 1000 | Y |
| Dec Early | Turquoise Stakes | G3 | Nakayama Turf 1600m (Mile) Right Outer | 3 | 3600 | 1000 | Y |
| Dec Early | December Stakes | OP | Nakayama Turf 1800m (Mile) Right Inner | 3 | 2600 | 350 |  |
| Dec Early | Lapis Lazuli Stakes | OP | Nakayama Turf 1200m (Sprint) Right Outer | 3 | 2500 | 350 |  |
| Dec Early | Rigel Stakes | OP | Hanshin Turf 1600m (Mile) Right Outer | 3 | 2500 | 350 |  |
| Dec Early | Shiwasu Stakes | OP | Nakayama Dirt 1800m (Mile) Right | 3 | 2300 | 350 |  |
| Dec Early | Tanzanite Stakes | OP | Hanshin Turf 1200m (Sprint) Right Inner | 3 | 2300 | 350 |  |
| Dec Early | Erica Sho | Pre-OP | Hanshin Turf 2000m (Medium) Right Inner | 1 | 1000 | 350 |  |
| Dec Early | Hiiragi Sho | Pre-OP | Nakayama Turf 1600m (Mile) Right Outer | 1 | 1000 | 350 |  |
| Dec Early | Kantsubaki Sho | Pre-OP | Chukyo Dirt 1400m (Sprint) Left | 1 | 1000 | 350 |  |
| Dec Early | Kuromatsu Sho | Pre-OP | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 1000 | 350 |  |
| Dec Early | Manryo Sho | Pre-OP | Hanshin Turf 1400m (Sprint) Right Inner | 1 | 1000 | 350 |  |
| Dec Early | Sazanka Sho | Pre-OP | Hanshin Turf 1200m (Sprint) Right Inner | 1 | 1000 | 350 |  |
| Dec Early | Tsuwabuki Sho | Pre-OP | Chukyo Turf 1400m (Sprint) Left | 1 | 1000 | 350 | Y |
| Dec Early | Junior Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 1 | 500 | 0 |  |
| Dec Early | Junior Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 1 | 500 | 0 |  |
| Dec Early | Junior Maiden Race | Maiden | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 500 | 0 |  |
| Dec Early | Junior Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 1 | 500 | 0 |  |
| Dec Early | Junior Maiden Race | Maiden | Nakayama Turf 1800m (Mile) Right Inner | 1 | 500 | 0 |  |
| Dec Early | Junior Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 1 | 500 | 0 |  |
| Dec Late | Arima Kinen | G1 | Nakayama Turf 2500m (Long) Right Inner | 3 | 30000 | 25000 |  |
| Dec Late | Arima Kinen | G1 | Nakayama Turf 2500m (Long) Right Inner | 4 | 30000 | 25000 |  |
| Dec Late | Arima Kinen | G1 | Nakayama Turf 2500m (Long) Right Inner | 2 | 30000 | 25000 |  |
| Dec Late | Hopeful Stakes | G1 | Nakayama Turf 2000m (Medium) Right Inner | 1 | 7000 | 1000 |  |
| Dec Late | Tokyo Daishoten | G1 | Oi Dirt 2000m (Medium) Right | 3 | 8000 | 12000 |  |
| Dec Late | Zen-Nippon Junior Yushun | G1 | Kawasaki Dirt 1600m (Mile) Left | 1 | 4200 | 1000 |  |
| Dec Late | Hanshin Cup | G2 | Hanshin Turf 1400m (Sprint) Right Inner | 3 | 6700 | 2000 |  |
| Dec Late | Betelgeuse Stakes | OP | Hanshin Dirt 1800m (Mile) Right | 3 | 2200 | 350 |  |
| Dec Late | Christmas Rose Stakes | OP | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 1600 | 350 |  |
| Dec Late | Galaxy Stakes | OP | Hanshin Dirt 1400m (Sprint) Right | 3 | 2200 | 350 |  |
| Dec Late | Senryo Sho | Pre-OP | Hanshin Turf 1600m (Mile) Right Outer | 1 | 1000 | 350 |  |
| Dec Late | Junior Maiden Race | Maiden | Nakayama Dirt 1800m (Mile) Right | 1 | 500 | 0 |  |
| Dec Late | Junior Maiden Race | Maiden | Nakayama Turf 1200m (Sprint) Right Outer | 1 | 500 | 0 |  |
| Dec Late | Junior Maiden Race | Maiden | Nakayama Turf 1600m (Mile) Right Outer | 1 | 500 | 0 |  |
| Dec Late | Junior Maiden Race | Maiden | Nakayama Dirt 1200m (Sprint) Right | 1 | 500 | 0 |  |
| Dec Late | Junior Maiden Race | Maiden | Nakayama Turf 2000m (Medium) Right Inner | 1 | 500 | 0 |  |
| Dec Late | Junior Maiden Race | Maiden | Nakayama Turf 1800m (Mile) Right Inner | 1 | 500 | 0 |  |

### Fan gain by placement for each fan_set (first 6 places)

| fan_set | 1st | 2nd | 3rd | 4th | 5th | 6th |
|---|---|---|---|---|---|---|
| 1 | 500 | 200 | 125 | 75 | 50 | 45 |
| 3 | 700 | 280 | 175 | 105 | 70 | 63 |
| 5 | 1600 | 640 | 400 | 240 | 160 | 144 |
| 6 | 1800 | 720 | 450 | 270 | 180 | 162 |
| 8 | 1900 | 760 | 475 | 285 | 190 | 171 |
| 9 | 2200 | 880 | 550 | 330 | 220 | 198 |
| 10 | 2300 | 920 | 575 | 345 | 230 | 207 |
| 11 | 2400 | 960 | 600 | 360 | 240 | 216 |
| 12 | 2900 | 1160 | 725 | 435 | 290 | 261 |
| 13 | 3100 | 1240 | 775 | 465 | 310 | 279 |
| 14 | 3300 | 1320 | 825 | 495 | 330 | 297 |
| 15 | 3500 | 1400 | 875 | 525 | 350 | 315 |
| 16 | 3600 | 1440 | 900 | 540 | 360 | 324 |
| 17 | 3800 | 1520 | 950 | 570 | 380 | 342 |
| 18 | 3900 | 1560 | 975 | 585 | 390 | 351 |
| 19 | 4000 | 1600 | 1000 | 600 | 400 | 360 |
| 20 | 4100 | 1640 | 1025 | 615 | 410 | 369 |
| 21 | 5200 | 2080 | 1300 | 780 | 520 | 468 |
| 22 | 5400 | 2160 | 1350 | 810 | 540 | 486 |
| 23 | 5500 | 2200 | 1375 | 825 | 550 | 495 |
| 24 | 5700 | 2280 | 1425 | 855 | 570 | 513 |
| 25 | 5900 | 2360 | 1475 | 885 | 590 | 531 |
| 26 | 6200 | 2480 | 1550 | 930 | 620 | 558 |
| 27 | 6500 | 2600 | 1625 | 975 | 650 | 585 |
| 28 | 6700 | 2680 | 1675 | 1005 | 670 | 603 |
| 29 | 7000 | 2800 | 1750 | 1050 | 700 | 630 |
| 30 | 10000 | 4000 | 2500 | 1500 | 1000 | 900 |
| 31 | 10500 | 4200 | 2625 | 1575 | 1050 | 945 |
| 32 | 11000 | 4400 | 2750 | 1650 | 1100 | 990 |
| 33 | 12000 | 4800 | 3000 | 1800 | 1200 | 1080 |
| 34 | 15000 | 6000 | 3750 | 2250 | 1500 | 1350 |
| 35 | 20000 | 8000 | 5000 | 3000 | 2000 | 1800 |
| 36 | 30000 | 12000 | 7500 | 4500 | 3000 | 2700 |
| 37 | 7000 | 2800 | 1750 | 1050 | 700 | 630 |
| 41 | 6000 | 2400 | 1500 | 900 | 600 | 540 |
| 42 | 4500 | 1800 | 1125 | 675 | 450 | 405 |
| 43 | 8000 | 3200 | 2000 | 1200 | 800 | 720 |
| 44 | 1000 | 400 | 250 | 150 | 100 | 90 |
| 45 | 1700 | 680 | 425 | 255 | 170 | 153 |
| 46 | 13000 | 5200 | 3250 | 1950 | 1300 | 1170 |
| 47 | 13500 | 5400 | 3375 | 2025 | 1350 | 1215 |
| 48 | 2000 | 800 | 500 | 300 | 200 | 180 |
| 49 | 2500 | 1000 | 625 | 375 | 250 | 225 |
| 50 | 2600 | 1040 | 650 | 390 | 260 | 234 |
| 51 | 3200 | 1280 | 800 | 480 | 320 | 288 |
| 52 | 2700 | 1080 | 675 | 405 | 270 | 243 |
| 53 | 2100 | 840 | 525 | 315 | 210 | 189 |
| 54 | 4200 | 1680 | 1050 | 630 | 420 | 378 |

## D6. Trainee (character) roster — Global

Source: uma-tools Global data (2026-11-08) for roster/aptitudes; Global master.mdb (2026-09-07) for growth rates, base stats and career goals. Aptitude order: Turf/Dirt | Sprint/Mile/Medium/Long | Front/Pace/Late/End. Growth = % bonus to that stat from training (talent). `Def style` = default running style. Characters added after 2026-09-07 show growth as "n/a (newer than dump)" — read `card_data.talent_*` from your local master.mdb.

### Special Week (chara_id 1001)
- **[Special Dreamer]** `card 100101` ★3 default | Def style: Late | Growth: Sta +20%, Wit +10% | 5★ base stats S/St/P/G/W: 102/108/120/110/110
  - Aptitudes: Turf A / Dirt G | Spr F Mile C Med A Long A | Front G Pace A Late A End C
  - Unique: **Shooting Star** — Ride the momentum to surge ahead and very slightly increase acceleration after passing another runner toward the front late-race.
  - Potential/awakening skills (in unlock order): Homestretch Haste, Hydrate, Steadfast, Wet Conditions ○, Gourmand, Outer Swell, In Body and Mind
- **[Hopp'n?Happy Heart]** `card 100102` ★3 default | Def style: Late | Growth: Sta +10%, Pow +10%, Gut +10% | 5★ base stats S/St/P/G/W: 94/110/125/119/102
  - Aptitudes: Turf A / Dirt G | Spr F Mile C Med A Long A | Front G Pace A Late A End C
  - Unique: **Dazzl'n ♪ Diver** — Recover endurance by relaxing after activating 2 skills when positioned midpack mid-race.
  - Potential/awakening skills (in unlock order): Ramp Up, Position Pilfer, Thunderbolt Step, Sunny Days ○, Fast & Furious, Tail Held High, It's On!
- **[Ruler of Japan]** `card 100103` ★3 default | Def style: Late | Growth: Spd +10%, Sta +10%, Wit +10% | 5★ base stats S/St/P/G/W: 117/100/115/100/118
  - Aptitudes: Turf A / Dirt G | Spr F Mile C Med A Long A | Front G Pace A Late A End C
  - Unique: **Dreams Donned with Pride!** — If the user activates another skill on the final corner late-race, take the crowd's cheers to heart and moderately increase velocity. If racing at Nakayama Racecourse, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Corner Adept ○, Pressure, Outer Swell, Long Straightaways ○, Overwhelming Pressure, Long Corners ○, Best in Japan
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T27 (Classic Early Feb): Top 5 Kisaragi Sho [G3, Kyoto Turf 1800m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Silence Suzuka (chara_id 1002)
- **[Innocent Silence]** `card 100201` ★3 default | Def style: Front | Growth: Spd +20%, Gut +10% | 5★ base stats S/St/P/G/W: 124/102/94/122/108
  - Aptitudes: Turf A / Dirt G | Spr D Mile A Med A Long E | Front A Pace C Late E End G
  - Unique: **The View from the Lead Is Mine!** — Increase velocity by drawing on all remaining strength when in the lead by a fair margin in the second half of the race.
  - Potential/awakening skills (in unlock order): Focus, Final Push, Rosy Outlook, Left-Handed ○, Concentration, Fast-Paced, Unrestrained
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T27 (Classic Early Feb): Have 5,000 fans
    - T29 (Classic Early Mar): Top 5 Yayoi Sho [G2, Nakayama Turf 2000m (Medium) Right Inner]
    - T42 (Classic Late Sep): Top 3 Kobe Shimbun Hai [G2, Hanshin Turf 2400m (Medium) Right Outer]
    - T53 (Senior Early Mar): Win Kinko Sho [G2, Chukyo Turf 2000m (Medium) Left]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T67 (Senior Early Oct): Win Mainichi Okan [G2, Tokyo Turf 1800m (Mile) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Tokai Teio (chara_id 1003)
- **[Peak Joy]** `card 100301` ★3 default | Def style: Pace | Growth: Spd +20%, Sta +10% | 5★ base stats S/St/P/G/W: 109/109/102/112/118
  - Aptitudes: Turf A / Dirt G | Spr F Mile E Med A Long B | Front D Pace A Late C End E
  - Unique: **Sky-High Teio Step** — When closing the gap to runners ahead late-race, greatly increase velocity with flashy footwork on the final straight.
  - Potential/awakening skills (in unlock order): Prudent Positioning, Thunderbolt Step, Shrewd Step, Go with the Flow, Technician, Soft Step, Lightning Step
- **[Beyond the Horizon]** `card 100302` ★3 default | Def style: Pace | Growth: Spd +10%, Sta +10%, Gut +10% | 5★ base stats S/St/P/G/W: 109/125/98/106/112
  - Aptitudes: Turf A / Dirt G | Spr F Mile E Med A Long B | Front D Pace A Late C End E
  - Unique: **Certain Victory** — Greatly increase velocity with an indomitable fighting spirit on the final straight after being on the heels of another runner toward the front on the final corner or later.
  - Potential/awakening skills (in unlock order): Prudent Positioning, Soft Step, Preferred Position, Spring Runner ○, Race Planner, Corner Recovery ○, Miraculous Step
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Chukyo Turf 2000m (Medium) Left]
    - T26 (Classic Late Jan): Top 3 Wakagoma Stakes [OP, Kyoto Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Maruzensky (chara_id 1004)
- **[Formula R]** `card 100401` ★3 default | Def style: Front | Growth: Spd +10%, Wit +20% | 5★ base stats S/St/P/G/W: 118/84/105/122/121
  - Aptitudes: Turf A / Dirt D | Spr B Mile A Med B Long C | Front A Pace E Late G End G
  - Unique: **Red Shift/LP1211-M** — Increase acceleration by shifting gears when positioned toward the front on the final corner or later.
  - Potential/awakening skills (in unlock order): Straightaway Adept, Shifting Gears, Early Lead, Acceleration, Changing Gears, Focus, Step on the Gas!
- **[Hot?Summer Night]** `card 100402` ★3 default | Def style: Front | Growth: Spd +15%, Wit +15% | 5★ base stats S/St/P/G/W: 122/85/114/107/122
  - Aptitudes: Turf A / Dirt D | Spr B Mile A Med B Long C | Front A Pace E Late G End G
  - Unique: **A Kiss for Courage** — Increase velocity enthusiastically when positioned toward the front in the second half of the race after recovering endurance with a skill.
  - Potential/awakening skills (in unlock order): Corner Recovery ○, Productive Plan, Moxie, Triple 7s, Restless, Speed Eater, Mile Maven
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1200m (Sprint) Right Outer]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T30 (Classic Late Mar): Top 3 Spring Stakes [G2, Nakayama Turf 1800m (Mile) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T48 (Classic Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Win Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T59 (Senior Early Jun): Win Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Fuji Kiseki (chara_id 1005)
- **[Shooting Star Revue]** `card 100501` ★3 default | Def style: Pace | Growth: Pow +20%, Wit +10% | 5★ base stats S/St/P/G/W: 117/107/118/100/108
  - Aptitudes: Turf A / Dirt F | Spr B Mile A Med B Long E | Front C Pace A Late C End G
  - Unique: **Lights of Vaudeville** — When just breaking out of the pack toward the front late-race, dazzle everyone and greatly increase velocity with 300m remaining.
  - Potential/awakening skills (in unlock order): Trick (Front), Unyielding Spirit, Preferred Position, Shifting Gears, Big-Sisterly, Mile Corners ○, Race Planner
- **[Succ�s �toil�]** `card 100502` ★3 default | Def style: Pace | Growth: Spd +8%, Pow +14%, Wit +8% | 5★ base stats S/St/P/G/W: 120/94/124/96/116
  - Aptitudes: Turf A / Dirt F | Spr B Mile A Med B Long E | Front C Pace A Late C End G
  - Unique: **Ravissant** — When passing another racer at the front part of the pack on the final corner or later, perform a dazzling display that greatly increases velocity for a moderate duration.
  - Potential/awakening skills (in unlock order): Trick (Front), Mile Corners ○, Prepared to Pass, Shrewd Step, Tantalizing Trick, Head-On, Speed Star
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Niigata Turf 1600m (Mile) Left Outer]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T29 (Classic Early Mar): Top 5 Yayoi Sho [G2, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T54 (Senior Late Mar): Top 3 Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Oguri Cap (chara_id 1006)
- **[Starlight Beat]** `card 100601` ★3 default | Def style: Late | Growth: Spd +20%, Pow +10% | 5★ base stats S/St/P/G/W: 124/81/130/103/112
  - Aptitudes: Turf A / Dirt B | Spr E Mile A Med A Long B | Front F Pace A Late A End D
  - Unique: **Triumphant Pulse** — Greatly increase ability to break out of the pack by opening up a path when positioned toward the front with 200m remaining.
  - Potential/awakening skills (in unlock order): Corner Acceleration ○, Acceleration, Hydrate, Cloudy Days ○, Gourmand, Nimble Navigator, Corner Connoisseur
- **[Ashen Miracle]** `card 100602` ★3 default | Def style: Late | Growth: Spd +15%, Sta +15% | 5★ base stats S/St/P/G/W: 115/111/136/93/95
  - Aptitudes: Turf A / Dirt B | Spr E Mile A Med A Long B | Front F Pace A Late A End D
  - Unique: **Festive Miracle** — Control breathing and kick forward hard toward victory in the second half of the race after recovering endurance with skills at least 3 times.
  - Potential/awakening skills (in unlock order): Shake It Out, Inside Scoop, Hydrate, A Small Breather, Gourmand, Triple 7s, Innate Experience
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 1600m (Mile) Right Outer]
    - T24 (Junior Late Dec): Have 3,000 fans
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T60 (Senior Late Jun): Top 3 in 2 G1+ races (cumulative, by deadline)
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Gold Ship (chara_id 1007)
- **[Red Strife]** `card 100701` ★2 default | Def style: End | Growth: Sta +20%, Pow +10% | 5★ base stats S/St/P/G/W: 106/124/129/99/92
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front G Pace B Late B End A
  - Unique: **Anchors Aweigh!** — Moderately increase velocity steadily with a long spurt starting halfway through the race.
  - Potential/awakening skills (in unlock order): Uma Stan, Pressure, I Can See Right Through You, After-School Stroll, The Coast Is Clear!, Standing By, Go-Home Specialist
- **[RUN! RUIN! LAUNCHER!]** `card 100702` ★3 default | Def style: End | Growth: Pow +20%, Wit +10% | 5★ base stats S/St/P/G/W: 96/113/137/89/115
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front G Pace B Late B End A
  - Unique: **564 Escapades** — Slightly increase velocity sometime in the second half of the race. If you've got any cool rare skills lying around, go ahead and activate 2 regardless of their conditions�it's on the house.
  - Potential/awakening skills (in unlock order): Lucky Seven, Inside Scoop, After-School Stroll, Eager, Innate Experience, Risky Business, Elated
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Sapporo Turf 2000m (Medium) Right]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Win Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Vodka (chara_id 1008)
- **[Wild Top Gear]** `card 100801` ★2 default | Def style: Late | Growth: Spd +10%, Pow +20% | 5★ base stats S/St/P/G/W: 124/79/136/97/114
  - Aptitudes: Turf A / Dirt G | Spr F Mile A Med A Long F | Front C Pace B Late A End F
  - Unique: **Cut and Drive!** — Become stronger at challenging rivals and increase velocity when positioned toward the front with 200m or less remaining.
  - Potential/awakening skills (in unlock order): Straightaway Recovery, Updrafters, Slick Surge, Straightaway Acceleration, Breath of Fresh Air, Mile Straightaways ○, Furious Feat
- **[Fiery Aqua Vitae]** `card 100802` ★3 default | Def style: Late | Growth: Spd +20%, Gut +10% | 5★ base stats S/St/P/G/W: 120/100/122/100/108
  - Aptitudes: Turf A / Dirt G | Spr F Mile A Med A Long E | Front C Pace B Late A End F
  - Unique: **Into High Gear!** — If positioned midpack on a downhill mid-race or later, increase velocity for a moderate duration after the downhill. If it's at Tokyo Racecourse, also kick into high gear.
  - Potential/awakening skills (in unlock order): Pedal to the Metal, Nimble Navigator, Medium Corners ○, Full Throttle, No Stopping Me!, Late Surger Straightaways ○, Top Gear
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 1600m (Mile) Right Inner]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T29 (Classic Early Mar): Top 5 Tulip Sho [G2, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T48 (Classic Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T57 (Senior Early May): Top 3 Victoria Mile [G1, Tokyo Turf 1600m (Mile) Left]
    - T59 (Senior Early Jun): Top 2 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Daiwa Scarlet (chara_id 1009)
- **[Peak Blue]** `card 100901` ★2 default | Def style: Pace | Growth: Spd +10%, Gut +20% | 5★ base stats S/St/P/G/W: 109/99/103/122/117
  - Aptitudes: Turf A / Dirt G | Spr F Mile A Med A Long B | Front A Pace A Late E End G
  - Unique: **Resplendent Red Ace** — Swell with the determination to be number one when positioned toward the front in the second half of the race.
  - Potential/awakening skills (in unlock order): Competitive Spirit ○, Up-Tempo, Preferred Position, Stamina to Spare, Killer Tunes, Prepared to Pass, Race Planner
- **[Nuit �toil�e de Scarlet]** `card 100902` ★3 default | Def style: Front | Growth: Spd +20%, Wit +10% | 5★ base stats S/St/P/G/W: 108/100/122/120/100
  - Aptitudes: Turf A / Dirt G | Spr F Mile B Med A Long A | Front A Pace A Late E End G
  - Unique: **Queen's Lumination** — Moderately increase velocity continuously when toward the front on a straight in the second half of the race. Effect increases if leading and close to the runner behind.
  - Potential/awakening skills (in unlock order): Firm Resolve, Moxie, Feature Act, Long Straightaways ○, Restless, Long Corners ○, Can't Even Catch My Shadow
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T29 (Classic Early Mar): Top 5 Tulip Sho [G2, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T45 (Classic Early Nov): Top 3 Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Taiki Shuttle (chara_id 1010)
- **[Wild Frontier]** `card 101001` ★3 default | Def style: Pace | Growth: Spd +20%, Wit +10% | 5★ base stats S/St/P/G/W: 118/87/119/113/113
  - Aptitudes: Turf A / Dirt B | Spr A Mile A Med E Long G | Front C Pace A Late E End G
  - Unique: **Shooting for Victory!** — Increase acceleration with a pow, a wow, and a bang when well-positioned upon approaching the final straight.
  - Potential/awakening skills (in unlock order): Straightaway Adept, Shifting Gears, Pace Chaser Savvy ○, Productive Plan, Changing Gears, Mile Straightaways ○, Mile Maven
- **[Bubblegum?Memories]** `card 101002` ★3 default | Def style: Pace | Growth: Pow +30% | 5★ base stats S/St/P/G/W: 124/87/130/112/97
  - Aptitudes: Turf A / Dirt B | Spr A Mile A Med E Long G | Front C Pace A Late E End G
  - Unique: **Joyful Voyage!** — If positioned toward the front with 200m remaining, increase velocity. Then, if also positioned near the leading Umamusume, gather strength to move slightly forward.
  - Potential/awakening skills (in unlock order): Wet Conditions ○, Productive Plan, Head-On, Mile Corners ○, Mile Maven, Pace Chaser Corners ○, Neck and Neck
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Dirt 1600m (Mile) Left]
    - T25 (Classic Early Jan): Top 5 Shinzan Kinen [G3, Kyoto Turf 1600m (Mile) Right Outer]
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T36 (Classic Late Jun): Top 5 Unicorn Stakes [G3, Tokyo Dirt 1600m (Mile) Left]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T59 (Senior Early Jun): Win Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T70 (Senior Late Nov): Win Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]

### Grass Wonder (chara_id 1011)
- **[Stone-Piercing Blue]** `card 101101` ★2 default | Def style: Late | Growth: Spd +20%, Pow +10% | 5★ base stats S/St/P/G/W: 118/91/129/96/116
  - Aptitudes: Turf A / Dirt G | Spr G Mile A Med B Long A | Front F Pace A Late A End F
  - Unique: **Where There's a Will, There's a Way** — Increase velocity with a strong turn of foot when passing another runner toward the back on the final straight.
  - Potential/awakening skills (in unlock order): Flustered Pace Chasers, Tether, Slick Surge, Homestretch Haste, Dominator, Position Pilfer, On Your Left!
- **[Saintly Jade Cleric]** `card 101102` ★3 default | Def style: Late | Growth: Sta +15%, Wit +15% | 5★ base stats S/St/P/G/W: 111/101/119/96/123
  - Aptitudes: Turf A / Dirt G | Spr G Mile A Med B Long A | Front F Pace A Late A End F
  - Unique: **Superior Heal** — Greatly recover endurance with a gentle light when overtaken toward the back mid-race.
  - Potential/awakening skills (in unlock order): Pace Strategy, Deep Breaths, A Small Breather, Trick (Front), Cooldown, Late Surger Savvy ○, Relax
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1800m (Mile) Right Inner]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T46 (Classic Late Nov): Top 5 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T67 (Senior Early Oct): Win Mainichi Okan [G2, Tokyo Turf 1800m (Mile) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Hishi Amazon (chara_id 1012)
- **[Azure Amazon]** `card 101201` ★3 default | Def style: End | Growth: Pow +20%, Gut +10% | 5★ base stats S/St/P/G/W: 113/103/129/100/105
  - Aptitudes: Turf A / Dirt E | Spr D Mile A Med A Long B | Front G Pace B Late C End A
  - Unique: **You and Me! One-on-One!** — Increase velocity on the final straight after passing another runner on the outside toward the back on the final corner or later.
  - Potential/awakening skills (in unlock order): Go with the Flow, Masterful Gambit, Steadfast, End Closer Straightaways ○, Unyielding, End Closer Corners ○, Sturm und Drang
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1600m (Mile) Right Outer]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Win Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T59 (Senior Early Jun): Win Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Mejiro McQueen (chara_id 1013)
- **[Frontline Elegance]** `card 101301` ★3 default | Def style: Pace | Growth: Sta +20%, Wit +10% | 5★ base stats S/St/P/G/W: 87/136/87/125/115
  - Aptitudes: Turf A / Dirt E | Spr G Mile F Med A Long A | Front B Pace A Late D End F
  - Unique: **The Duty of Dignity Calls** — Increase velocity with determination to keep the lead when positioned toward the front on the final corner. If in a long-distance race and still going strong, increase velocity greatly instead.
  - Potential/awakening skills (in unlock order): Spring Runner ○, Stamina to Spare, Keeping the Lead, Long Corners ○, Vanguard Spirit, Hydrate, Calm and Collected
- **[End of the Skies]** `card 101302` ★3 default | Def style: Pace | Growth: Sta +10%, Pow +10%, Wit +10% | 5★ base stats S/St/P/G/W: 90/134/89/132/105
  - Aptitudes: Turf A / Dirt E | Spr G Mile F Med A Long A | Front B Pace A Late D End F
  - Unique: **Legacy of the Strong** — Increase velocity continuously when pressured toward the front late-race on the final corner or later.
  - Potential/awakening skills (in unlock order): Straightaway Adept, Stamina to Spare, Deep Breaths, Fall Runner ○, Cooldown, Ramp Up, Beeline Burst
- **[Fair Lady of the Waves]** `card 101303` ★3 default | Def style: Pace | Growth: Spd +8%, Sta +8%, Wit +14% | 5★ base stats S/St/P/G/W: 100/104/100/138/108
  - Aptitudes: Turf A / Dirt E | Spr G Mile F Med A Long A | Front B Pace A Late D End F
  - Unique: **Your Smile Sparkles as the Waves** — When positioned in the front part of the pack in the second half of the race, start a long spurt based on remaining endurance, slightly increasing velocity continuously.
  - Potential/awakening skills (in unlock order): Focus, Pace Chaser Savvy ○, Feature Act, All Set, Headliner, Stamina to Spare, Heart All Set
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T24 (Junior Late Dec): Have 3,000 fans
    - T42 (Classic Late Sep): Top 3 Kobe Shimbun Hai [G2, Hanshin Turf 2400m (Medium) Right Outer]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T56 (Senior Late Apr): Win Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 2 Takarazuka Kinen [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### El Condor Pasa (chara_id 1014)
- **[El?N�mero 1]** `card 101401` ★2 default | Def style: Pace | Growth: Spd +20%, Wit +10% | 5★ base stats S/St/P/G/W: 110/98/103/121/118
  - Aptitudes: Turf A / Dirt B | Spr F Mile A Med A Long B | Front E Pace A Late A End C
  - Unique: **Victoria por plancha ☆** — Hang onto the advantage when positioned toward the front with energy to spare on the final straight.
  - Potential/awakening skills (in unlock order): Straightaway Adept, Hawkeye, Pace Chaser Straightaways ○, Stamina to Spare, Clairvoyance, Up-Tempo, Calm and Collected
- **[Kukulkan Warrior]** `card 101402` ★3 default | Def style: Late | Growth: Spd +15%, Gut +15% | 5★ base stats S/St/P/G/W: 122/91/112/119/106
  - Aptitudes: Turf A / Dirt B | Spr F Mile A Med A Long B | Front E Pace A Late A End C
  - Unique: **Condor's Fury** — Increase acceleration with blazing passion when aiming for the front from midpack on the final corner.
  - Potential/awakening skills (in unlock order): Homestretch Haste, Updrafters, Outer Swell, Unyielding Spirit, Furious Feat, 1,500,000 CC, Rising Dragon
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Dirt 1600m (Mile) Left]
    - T27 (Classic Early Feb): Top 5 Kyodo News Hai [G3, Tokyo Turf 1800m (Mile) Left]
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T43 (Classic Early Oct): Top 3 Mainichi Okan [G2, Tokyo Turf 1800m (Mile) Left]
    - T60 (Senior Late Jun): Win Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### T.M. Opera O (chara_id 1015)
- **[O Sole Suo!]** `card 101501` ★3 default | Def style: Pace | Growth: Sta +20%, Wit +10% | 5★ base stats S/St/P/G/W: 91/132/91/125/111
  - Aptitudes: Turf A / Dirt E | Spr G Mile E Med A Long A | Front C Pace A Late A End G
  - Unique: **This Dance Is for Vittoria!** — Increase velocity with royal brilliance when positioned toward the front and close to the runner ahead or behind on the final corner or later.
  - Potential/awakening skills (in unlock order): Prepared to Pass, Up-Tempo, Non-Standard Distance ○, Straightaway Adept, Speed Star, Stamina to Spare, Killer Tunes
- **[New Year, Same Radiance!]** `card 101502` ★3 default | Def style: Pace | Growth: Spd +14%, Sta +8%, Wit +8% | 5★ base stats S/St/P/G/W: 106/124/91/107/122
  - Aptitudes: Turf A / Dirt E | Spr G Mile E Med A Long A | Front C Pace A Late A End G
  - Unique: **Barcarole of Blessings** — Increase velocity when positioned in the front part of the pack with 400m remaining. If the skill user has activated at least 7 skills, increase velocity greatly instead.
  - Potential/awakening skills (in unlock order): Pace Chaser Straightaways ○, Feature Act, Corner Recovery ○, Inner Post Proficiency ○, Swinging Maestro, Winter Runner ○, Headliner
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T28 (Classic Late Feb): Have 5,000 fans
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Narita Brian (chara_id 1016)
- **[Maverick]** `card 101601` ★3 default | Def style: Pace | Growth: Spd +10%, Sta +20% | 5★ base stats S/St/P/G/W: 113/109/122/108/98
  - Aptitudes: Turf A / Dirt G | Spr F Mile B Med A Long A | Front G Pace A Late A End D
  - Unique: **Shadow Break** — Increase velocity with beastly strength when passing another runner on the outside on the final corner or later. If the skill user engaged in a challenge mid-race, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Straightaway Adept, Medium Straightaways ○, Preferred Position, Homestretch Haste, Beeline Burst, Lone Wolf, In Body and Mind
- **[Ravenous Wolf]** `card 101602` ★3 default | Def style: Pace | Growth: Spd +10%, Sta +10%, Gut +10% | 5★ base stats S/St/P/G/W: 113/120/101/118/98
  - Aptitudes: Turf A / Dirt G | Spr F Mile B Med A Long A | Front G Pace A Late A End D
  - Unique: **Free from the Ashes** — Increase velocity when in the front part of the pack on the latter half of the final corner late-race. If the race is long and the user engaged in a challenge mid-race, massively increase instead.
  - Potential/awakening skills (in unlock order): Spring Runner ○, Latch On, My True Strength, Deep Breaths, Hot Pursuit, All Set, Beast Mode
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hakodate Turf 1800m (Mile) Right]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Win Hanshin Daishoten [G2, Hanshin Turf 3000m (Long) Right Inner]
    - T56 (Senior Late Apr): Win Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T56 (Senior Late Apr): Win Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Symboli Rudolf (chara_id 1017)
- **[Emperor's Path]** `card 101701` ★3 default | Def style: Pace | Growth: Sta +20%, Gut +10% | 5★ base stats S/St/P/G/W: 106/111/101/118/114
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long A | Front B Pace A Late A End C
  - Unique: **Behold Thine Emperor's Divine Might** — Greatly increase velocity on the final straight after passing another runner 3 times late-race.
  - Potential/awakening skills (in unlock order): Corner Adept ○, Tether, Preferred Position, Subdued Late Surgers, Dominator, Pace Chaser Corners ○, Professor of Curvature
- **[Archer by Moonlight]** `card 101702` ★3 default | Def style: Pace | Growth: Spd +8%, Sta +14%, Wit +8% | 5★ base stats S/St/P/G/W: 101/107/110/110/122
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long A | Front B Pace A Late A End C
  - Unique: **Arrows Whistle, Shadows Disperse** — Burning spirit increases velocity continuously on the last corner and later when pressured while in the front of the pack late-race.
  - Potential/awakening skills (in unlock order): Fall Runner ○, Inside Scoop, Stamina to Spare, Straight Descent, Calm and Collected, Pace Chaser Straightaways ○, Fall Frenzy
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Niigata Turf 2000m (Medium) Left Inner]
    - T19 (Junior Early Oct): Top 5 Saudi Arabia Royal Cup [G3, Tokyo Turf 1600m (Mile) Left]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Air Groove (chara_id 1018)
- **[Empress Road]** `card 101801` ★2 default | Def style: Pace | Growth: Spd +10%, Pow +20% | 5★ base stats S/St/P/G/W: 111/105/105/112/117
  - Aptitudes: Turf A / Dirt G | Spr C Mile B Med A Long E | Front D Pace A Late A End G
  - Unique: **Blazing Pride** — Increase velocity with the stride of an empress when passing another runner from midpack or further back on the final corner.
  - Potential/awakening skills (in unlock order): Go with the Flow, Up-Tempo, Disorient, Hesitant End Closers, Dazzling Disorientation, Flustered End Closers, Lane Legerdemain
- **[Quercus Civilis]** `card 101802` ★3 default | Def style: Pace | Growth: Spd +10%, Pow +10%, Gut +10% | 5★ base stats S/St/P/G/W: 115/100/111/107/117
  - Aptitudes: Turf A / Dirt G | Spr C Mile B Med A Long E | Front D Pace A Late A End G
  - Unique: **Eternal Moments** — Increase velocity when starting to make a move from a position toward the front mid-race.
  - Potential/awakening skills (in unlock order): Corner Acceleration ○, Unyielding Spirit, Pace Chaser Corners ○, Pace Chaser Savvy ○, Big-Sisterly, Ramp Up, Corner Connoisseur
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Sapporo Turf 2000m (Medium) Right]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T64 (Senior Late Aug): Win Sapporo Kinen [G2, Sapporo Turf 2000m (Medium) Right]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Agnes Digital (chara_id 1019)
- **[Full-Color Fangirling]** `card 101901` ★3 default | Def style: Late | Growth: Spd +8%, Sta +8%, Pow +7%, Wit +7% | 5★ base stats S/St/P/G/W: 104/111/101/122/112
  - Aptitudes: Turf A / Dirt A | Spr F Mile A Med A Long G | Front G Pace A Late A End B
  - Unique: **OMG! (ﾟ∀ﾟ)  The Final Sprint! ☆** — Increase velocity and navigation with the pure euphoria of being within breathing distance of precious waifus after passing another runner 2 times late-race.
  - Potential/awakening skills (in unlock order): Uma Stan, Forward, March!, Late Surger Straightaways ○, Wet Conditions ○, Superstan, Medium Straightaways ○, Lead the Charge!
- **[Fanatic?Jiangshi]** `card 101902` ★3 default | Def style: Late | Growth: Spd +7%, Sta +7%, Pow +8%, Gut +8% | 5★ base stats S/St/P/G/W: 104/111/120/129/86
  - Aptitudes: Turf A / Dirt A | Spr F Mile A Med A Long G | Front G Pace A Late A End B
  - Unique: **THE MOE AAAA Thanks for My Life** — Simp hard and increase velocity when positioned midpack or further back on a mid-race corner and there are at least 3 beautiful radiant Umamusume nearby.
  - Potential/awakening skills (in unlock order): Comeback, Ramp Up, Updrafters, Uma Stan, It's On!, Forward, March!, Can't Keep Me Down
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Dirt 1600m (Mile) Left]
    - T28 (Classic Late Feb): Top 3 Hyacinth Stakes [OP, Tokyo Dirt 1600m (Mile) Left]
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T37 (Classic Early Jul): Top 5 Japan Dirt Derby [G1, Oi Dirt 2000m (Medium) Right]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T60 (Senior Late Jun): Top 3 in 3 G1+ races (cumulative, by deadline)
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Seiun Sky (chara_id 1020)
- **[Reeling in the Big One]** `card 102001` ★3 default | Def style: Front | Growth: Sta +10%, Wit +20% | 5★ base stats S/St/P/G/W: 120/120/108/101/101
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front A Pace B Late D End E
  - Unique: **Angling and Scheming** — Increase acceleration at an opportune moment when in the lead on a corner late-race.
  - Potential/awakening skills (in unlock order): Hesitant Pace Chasers, Keeping the Lead, Fast-Paced, Front Runner Savvy ○, Vanguard Spirit, Tail Held High, Escape Artist
- **[Soir�e des Chatons]** `card 102002` ★3 default | Def style: Front | Growth: Spd +8%, Pow +8%, Gut +14% | 5★ base stats S/St/P/G/W: 123/109/103/108/107
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front A Pace B Late D End E
  - Unique: **Break It Down!** — High spirits increase velocity when positioned toward the front on a late-race straight. If it's the backstretch, also slightly increase acceleration.
  - Potential/awakening skills (in unlock order): Spring Runner ○, Rosy Outlook, Fast-Paced, Leader's Pride, Escape Artist, Early Lead, Top Runner
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 2000m (Medium) Right Inner]
    - T25 (Classic Early Jan): Have 3,000 fans
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Tamamo Cross (chara_id 1021)
- **[Fast as Lightning]** `card 102101` ★3 default | Def style: End | Growth: Sta +20%, Pow +10% | 5★ base stats S/St/P/G/W: 101/116/129/102/102
  - Aptitudes: Turf A / Dirt F | Spr G Mile E Med A Long A | Front G Pace A Late A End A
  - Unique: **White Lightning Comin' Through!** — Bolt down the track like lightning when well-positioned or aiming for the front from midpack on a straight in the second half of the race.
  - Potential/awakening skills (in unlock order): Tail Held High, Thunderbolt Step, Position Pilfer, Preferred Position, Fast & Furious, Straightaway Spurt, Tail Nine
- **[Raging Thunder]** `card 102102` ★3 default | Def style: Pace | Growth: Spd +14%, Sta +8%, Gut +8% | 5★ base stats S/St/P/G/W: 113/101/115/113/108
  - Aptitudes: Turf A / Dirt F | Spr G Mile E Med A Long A | Front G Pace A Late A End A
  - Unique: **Lightning Flare** — Moderately increase velocity continuously when the skill user activates 2 skills mid-race. Increase this skill's effectiveness if the user activates another skill while it's active (up to 2 times).
  - Potential/awakening skills (in unlock order): Ramp Up, Up-Tempo, Head-On, Wet Conditions ○, Killer Tunes, Tail Held High, It's On!
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T29 (Classic Early Mar): Have 5,000 fans
    - T49 (Senior Early Jan): Top 3 in 4 G3+ races (cumulative, by deadline)
    - T54 (Senior Late Mar): Top 3 Hanshin Daishoten [G2, Hanshin Turf 3000m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Win Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Fine Motion (chara_id 1022)
- **[Noble Seamair]** `card 102201` ★3 default | Def style: Pace | Growth: Pow +15%, Wit +15% | 5★ base stats S/St/P/G/W: 117/102/116/108/107
  - Aptitudes: Turf A / Dirt G | Spr F Mile A Med A Long C | Front D Pace A Late E End C
  - Unique: **Fairy Tale** — Increase velocity with the excitement of running when engaged in a challenge while well-positioned in the second half of the race.
  - Potential/awakening skills (in unlock order): Fall Runner ○, Prepared to Pass, Medium Corners ○, Straight Descent, Speed Star, Right-Handed ○, Determined Descent
- **[Titania]** `card 102202` ★3 default | Def style: Pace | Growth: Gut +10%, Wit +20% | 5★ base stats S/St/P/G/W: 109/96/109/115/121
  - Aptitudes: Turf A / Dirt G | Spr F Mile A Med A Long C | Front D Pace A Late E End C
  - Unique: **Best Day Ever** — If well-positioned late-race on the final corner or later, increase velocity. If there's a large distance left to the finish, also increase acceleration very slightly with perfect form.
  - Potential/awakening skills (in unlock order): Firm Conditions ○, Head-On, Shifting Gears, Mile Corners ○, Changing Gears, Fall Runner ○, Neck and Neck
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T24 (Junior Late Dec): Have 3,000 fans
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T45 (Classic Early Nov): Top 3 Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T64 (Senior Late Aug): Top 3 Sapporo Kinen [G2, Sapporo Turf 2000m (Medium) Right]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T69 (Senior Early Nov): Win Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T70 (Senior Late Nov): Win Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Biwa Hayahide (chara_id 1023)
- **[pf. Winning Equation...]** `card 102301` ★3 default | Def style: Pace | Growth: Gut +10%, Wit +20% | 5★ base stats S/St/P/G/W: 104/114/101/114/117
  - Aptitudes: Turf A / Dirt F | Spr F Mile C Med A Long A | Front E Pace A Late B End E
  - Unique: **∴win Q.E.D.** — Increase velocity when positioned toward the front on the final corner or later late-race. If the skill user ran calmly, formulate the perfect plan and increase velocity greatly instead.
  - Potential/awakening skills (in unlock order): Wet Conditions ○, Deep Breaths, Stamina to Spare, Outer Post Proficiency ○, Calm and Collected, Frenzied End Closers, Cooldown
- **[Rouge Caroler]** `card 102302` ★3 default | Def style: Pace | Growth: Sta +12%, Pow +12%, Wit +6% | 5★ base stats S/St/P/G/W: 102/121/93/117/117
  - Aptitudes: Turf A / Dirt F | Spr F Mile C Med A Long A | Front E Pace A Late B End E
  - Unique: **Presents from X** — Increase velocity by deriving a path to victory mid-race after staying well-positioned from the start of the race up until the second half.
  - Potential/awakening skills (in unlock order): Homestretch Haste, Passing Pro, Preferred Position, Pace Chaser Savvy ○, VIP Pass, Pace Chaser Straightaways ○, In Body and Mind
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 1600m (Mile) Right Outer]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Hanshin Turf 3200m (Long) Right Outer→Inner]
    - T60 (Senior Late Jun): Win Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Mayano Top Gun (chara_id 1024)
- **[Scramble?Zone]** `card 102401` ★2 default | Def style: Front | Growth: Sta +20%, Gut +10% | 5★ base stats S/St/P/G/W: 94/130/86/123/117
  - Aptitudes: Turf A / Dirt E | Spr D Mile D Med A Long A | Front A Pace A Late B End B
  - Unique: **Flashy☆Landing** — Increase ability to break out of the pack on the straight after engaging in a challenge toward the front on the final corner or later.
  - Potential/awakening skills (in unlock order): Straightaway Recovery, Leader's Pride, Deep Breaths, Nimble Navigator, Breath of Fresh Air, Go with the Flow, No Stopping Me!
- **[Sunlight Bouquet]** `card 102402` ★3 default | Def style: Pace | Growth: Spd +10%, Sta +10%, Wit +10% | 5★ base stats S/St/P/G/W: 102/123/100/110/115
  - Aptitudes: Turf A / Dirt E | Spr D Mile D Med A Long A | Front A Pace A Late B End B
  - Unique: **Flowery☆Maneuver** — Increase velocity when passing another runner toward the front on the final corner or later. If passing toward the back, increase acceleration instead.
  - Potential/awakening skills (in unlock order): Corner Recovery ○, Shrewd Step, Murmur, Focus, Mystifying Murmur, Corner Adept ○, Swinging Maestro
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T37 (Classic Early Jul): Have 10,000 fans
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 2 Hanshin Daishoten [G2, Hanshin Turf 3000m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Manhattan Cafe (chara_id 1025)
- **[Creeping Shadow]** `card 102501` ★3 default | Def style: Late | Growth: Sta +30% | 5★ base stats S/St/P/G/W: 101/120/115/105/109
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med B Long A | Front G Pace C Late A End C
  - Unique: **Chasing After You** — When positioned midpack in the second half of the race, moderately increase velocity steadily to chase Cafe's friend, very slightly intimidating runners ahead.
  - Potential/awakening skills (in unlock order): Rainy Days ○, Stamina Eater, A Small Breather, Highlander, Relax, Passing Pro, Stamina Siphon
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Turf 2000m (Medium) Left]
    - T26 (Classic Late Jan): Have 4,000 fans
    - T29 (Classic Early Mar): Top 5 Yayoi Sho [G2, Nakayama Turf 2000m (Medium) Right Inner]
    - T42 (Classic Late Sep): Top 3 St. Lite Kinen [G2, Nakayama Turf 2200m (Medium) Right Outer]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T70 (Senior Late Nov): Top 3 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Mihono Bourbon (chara_id 1026)
- **[MB-19890425]** `card 102601` ★3 default | Def style: Front | Growth: Sta +20%, Pow +10% | 5★ base stats S/St/P/G/W: 117/88/112/124/109
  - Aptitudes: Turf A / Dirt G | Spr C Mile B Med A Long B | Front A Pace E Late G End G
  - Unique: **G00 1st. F∞;** — If the user didn't have a late start, increase velocity when toward the front on the final straight. If the user had kept position toward the front, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Rainy Days ○, Early Lead, Rosy Outlook, Front Runner Straightaways ○, Taking the Lead, Front Runner Corners ○, Trackblazer
- **[CODE: ICING]** `card 102602` ★3 default | Def style: Front | Growth: Spd +10%, Sta +10%, Pow +10% | 5★ base stats S/St/P/G/W: 123/83/112/117/115
  - Aptitudes: Turf A / Dirt G | Spr C Mile B Med A Long B | Front A Pace E Late G End G
  - Unique: **Operation Cacao** — Take a slight breather and increase velocity when in the front part of the pack and detecting another runner coming from behind on a corner mid-race.
  - Potential/awakening skills (in unlock order): Focus, Fast-Paced, Extra Tank, Front Runner Savvy ○, Escape Artist, Groundwork, Concentration
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Chukyo Turf 1600m (Mile) Left]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T30 (Classic Late Mar): Top 5 Spring Stakes [G2, Nakayama Turf 1800m (Mile) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Mejiro Ryan (chara_id 1027)
- **[Down the Line]** `card 102701` ★1 default | Def style: Late | Growth: Pow +20%, Wit +10% | 5★ base stats S/St/P/G/W: 120/91/130/98/111
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long B | Front F Pace A Late A End F
  - Unique: **Let's Pump Some Iron!** — Increase acceleration in an attempt to move up on a corner late-race.
  - Potential/awakening skills (in unlock order): Rainy Days ○, Up-Tempo, Outer Swell, Pace Strategy, Killer Tunes, Medium Straightaways ○, Rising Dragon
- **[Marguerite Latte]** `card 102702` ★3 default | Def style: Pace | Growth: Spd +20%, Wit +10% | 5★ base stats S/St/P/G/W: 125/91/122/111/101
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long B | Front F Pace A Late A End F
  - Unique: **A Warm Cup for You** — Increase velocity for a moderate duration when 2nd or worse and within 4 lengths of the lead on a downhill just before late-race. If the race is medium, also very slightly increase acceleration.
  - Potential/awakening skills (in unlock order): Downhill Speedster, Straight Descent, Target in Sight ○, Medium Corners ○, Determined Descent, Pace Chaser Corners ○, Master of Declines
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Turf 2000m (Medium) Left]
    - T25 (Classic Early Jan): Top 3 Junior Cup [OP, Nakayama Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Win Takarazuka Kinen [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Hishi Akebono (chara_id 1028)
- **[Buono ? Alla Moda]** `card 102801` ★3 default | Def style: Pace | Growth: Pow +20%, Gut +10% | 5★ base stats S/St/P/G/W: 120/74/132/111/113
  - Aptitudes: Turf A / Dirt F | Spr A Mile B Med F Long G | Front B Pace A Late C End G
  - Unique: **YUMMY☆SPEED!** — Kick forward hard with renewed vigor when starting to get tired while well-positioned halfway through the race.
  - Potential/awakening skills (in unlock order): Sunny Days ○, Hydrate, Meticulous Measures, Tactical Tweak, Perfect Prep!, Intimidate, Gourmand
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Turf 1600m (Mile) Left]
    - T23 (Junior Early Dec): Have 3,000 fans
    - T37 (Classic Early Jul): Have 10,000 fans
    - T42 (Classic Late Sep): Top 3 Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T44 (Classic Late Oct): Top 3 Swan Stakes [G2, Kyoto Turf 1400m (Sprint) Right Outer]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T54 (Senior Late Mar): Win Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T59 (Senior Early Jun): Top 2 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T70 (Senior Late Nov): Win Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]

### Yukino Bijin (chara_id 1029)
- **[Darl'n Snowflake]** `card 102901` ★3 default | Def style: Pace | Growth: Spd +10%, Gut +20% | 5★ base stats S/St/P/G/W: 117/106/102/117/108
  - Aptitudes: Turf A / Dirt B | Spr D Mile A Med A Long E | Front C Pace A Late F End G
  - Unique: **Snow Bright, Snow Flight** — With 300m or less remaining, increase velocity when leading or positioned toward the front close to the lead runner.
  - Potential/awakening skills (in unlock order): Nimble Navigator, Medium Straightaways ○, Straight Descent, Snowy Days ○, No Stopping Me!, Pace Chaser Corners ○, Determined Descent
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1600m (Mile) Right Outer]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T38 (Classic Late Jul): Win Queen Stakes [G3, Sapporo Turf 1800m (Mile) Right]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T57 (Senior Early May): Top 3 Victoria Mile [G1, Tokyo Turf 1600m (Mile) Left]
    - T69 (Senior Early Nov): Win Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]

### Rice Shower (chara_id 1030)
- **[Rosy Dreams]** `card 103001` ★3 default | Def style: Pace | Growth: Sta +10%, Gut +20% | 5★ base stats S/St/P/G/W: 87/143/86/125/109
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long A | Front B Pace A Late C End G
  - Unique: **Blue Rose Closer** — When the skill user has passed another runner late-race and has reached the front part of the pack, draw on deep resolve to increase velocity on the final straight.
  - Potential/awakening skills (in unlock order): Subdued Pace Chasers, Straight Descent, Deep Breaths, Highlander, Determined Descent, Hydrate, Cooldown
- **[Vampire Makeover!]** `card 103002` ★3 default | Def style: Pace | Growth: Sta +15%, Pow +15% | 5★ base stats S/St/P/G/W: 93/148/82/118/109
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long A | Front B Pace A Late C End G
  - Unique: **Every Rose Has Its Fangs** — Drain endurance from runners in front and moderately increase velocity when well-positioned mid-race.
  - Potential/awakening skills (in unlock order): Trick (Front), Long Straightaways ○, Stamina to Spare, Corner Recovery ○, Calm and Collected, Hesitant Front Runners, Tantalizing Trick
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Niigata Turf 2000m (Medium) Left Inner]
    - T30 (Classic Late Mar): Top 5 Spring Stakes [G2, Nakayama Turf 1800m (Mile) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Top 3 Nikkei Sho [G2, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Win Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Ines Fujin (chara_id 1031)
- **[Always Electrifying]** `card 103101` ★3 default | Def style: Front | Growth: Spd +15%, Gut +15% | 5★ base stats S/St/P/G/W: 122/117/88/120/103
  - Aptitudes: Turf A / Dirt G | Spr G Mile A Med A Long C | Front A Pace C Late G End G
  - Unique: **All Charged! It's Go Time!** — Moderately increase velocity when positioned toward the front with about 300m remaining. If coming out of an uphill, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Slipstream, Moxie, With All My Soul, Tokyo Racecourse ○, Restless, Speed Eater, Wild Wind
- **[Melt Your Heart]** `card 103102` ★3 default | Def style: Front | Growth: Spd +14%, Gut +8%, Wit +8% | 5★ base stats S/St/P/G/W: 125/116/88/104/117
  - Aptitudes: Turf A / Dirt G | Spr G Mile A Med A Long C | Front A Pace C Late G End G
  - Unique: **Fresh☆Parlor** — Moderately increase velocity continuously when positioned toward the front in the early part of mid-race. Oh, and have a dollop of moderate endurance recovery too!
  - Potential/awakening skills (in unlock order): Groundwork, Focus, Front Runner Corners ○, Front Runner Savvy ○, Concentration, Speed Eater, Crescent Gale
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1600m (Mile) Right Outer]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Agnes Tachyon (chara_id 1032)
- **[tach-nology]** `card 103201` ★1 default | Def style: Pace | Growth: Spd +20%, Gut +10% | 5★ base stats S/St/P/G/W: 112/104/104/108/122
  - Aptitudes: Turf A / Dirt G | Spr G Mile D Med A Long B | Front E Pace A Late B End F
  - Unique: **U=ma2** — Recover endurance and moderately increase velocity for a moderate duration when sitting off the pace on a corner in the second half of the race.
  - Potential/awakening skills (in unlock order): Standard Distance ○, Tether, Preferred Position, Medium Straightaways ○, Dominator, Medium Corners ○, Race Planner
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T29 (Classic Early Mar): Top 5 Yayoi Sho [G2, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Admire Vega (chara_id 1033)
- **[Starry Nocturne]** `card 103301` ★3 default | Def style: End | Growth: Spd +10%, Pow +20% | 5★ base stats S/St/P/G/W: 118/96/132/85/119
  - Aptitudes: Turf A / Dirt G | Spr F Mile C Med A Long C | Front G Pace G Late B End A
  - Unique: **Shooting Star of Dioskouroi** — Increase velocity with guidance from the stars when far from the lead on the final straight. If positioned around the very back, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Nimble Navigator, Tether, Levelheaded, Masterful Gambit, Serenity, Subdued Pace Chasers, Sturm und Drang
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]

### Inari One (chara_id 1034)
- **[Edomurasaki]** `card 103401` ★3 default | Def style: End | Growth: Sta +10%, Pow +20% | 5★ base stats S/St/P/G/W: 108/122/133/90/97
  - Aptitudes: Turf A / Dirt A | Spr F Mile B Med A Long A | Front G Pace B Late B End A
  - Unique: **Now We're Cruisin'!** — When competing for the lead if positioned in the midpack or further for the first half of the race, show off some Edo spirit and greatly increase velocity.
  - Potential/awakening skills (in unlock order): Tail Held High, End Closer Straightaways ○, Familiar Ground, Winter Runner ○, Tail Nine, Straightaway Spurt, Master of the Sands
- **[Golden Dream]** `card 103402` ★3 default | Def style: End | Growth: Spd +14%, Pow +8%, Wit +8% | 5★ base stats S/St/P/G/W: 117/108/120/95/110
  - Aptitudes: Turf A / Dirt A | Spr F Mile B Med A Long A | Front G Pace B Late B End A
  - Unique: **Firelight** — Increase velocity on the final straight after pressuring a runner toward the back on a corner late-race. Effect increases for each time the user passed a runner on a corner late-race.
  - Potential/awakening skills (in unlock order): Oi Racecourse ○, Inside Scoop, Straightaway Spurt, I Can See Right Through You, Innate Experience, Rapid Gain, Encroaching Shadow
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Dirt 1800m (Mile) Right]
    - T24 (Junior Late Dec): Have 3,000 fans
    - T37 (Classic Early Jul): Top 5 Japan Dirt Derby [G1, Oi Dirt 2000m (Medium) Right]
    - T48 (Classic Late Dec): Win Tokyo Daishoten [G1, Oi Dirt 2000m (Medium) Right]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T67 (Senior Early Oct): Top 2 Mainichi Okan [G2, Tokyo Turf 1800m (Mile) Left]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Winning Ticket (chara_id 1035)
- **[Get to Winning!]** `card 103501` ★1 default | Def style: Late | Growth: Sta +10%, Pow +20% | 5★ base stats S/St/P/G/W: 120/93/125/101/111
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med A Long B | Front G Pace B Late A End G
  - Unique: **Our Ticket to Win!** — Increase velocity with winning ambition when positioned toward the front on the final straight after engaging in a challenge on the final corner or later.
  - Potential/awakening skills (in unlock order): Firm Conditions ○, Steadfast, Fighter, Position Pilfer, Hard Worker, Late Surger Corners ○, Fast & Furious
- **[Dream Deliverer]** `card 103502` ★3 default | Def style: Late | Growth: Spd +8%, Pow +14%, Gut +8% | 5★ base stats S/St/P/G/W: 123/90/133/106/98
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med A Long B | Front G Pace B Late A End G
  - Unique: **Ticket to Your Dreams!** — Moderately increase velocity steadily when in midpack or further back on the final straight in the last spurt. Effect increases when activating a skill (up to 3 times).
  - Potential/awakening skills (in unlock order): Downhill Speedster, 1,500,000 CC, All I've Got, Position Pilfer, 15,000,000 CC, Full Throttle, Come What May
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 2000m (Medium) Right Inner]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T29 (Classic Early Mar): Top 5 Yayoi Sho [G2, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Air Shakur (chara_id 1036)
- **[unsigned]** `card 103601` ★3 default | Def style: End | Growth: Wit +30% | 5★ base stats S/St/P/G/W: 120/104/116/84/126
  - Aptitudes: Turf A / Dirt G | Spr G Mile E Med A Long A | Front G Pace C Late A End A
  - Unique: **trigger:BEAT** — When near the inner rail midpack on the final corner or later, calculate the path to victory, increasing velocity and ability to navigate smoothly on the final straight.
  - Potential/awakening skills (in unlock order): Ramp Up, Eager, End Closer Straightaways ○, Levelheaded, Elated, Strategist, Moonlit Flash
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Turf 2000m (Medium) Left]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T46 (Classic Late Nov): Run Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T56 (Senior Late Apr): Top 5 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Eishin Flash (chara_id 1037)
- **[Meisterschaft]** `card 103701` ★3 default | Def style: Late | Growth: Pow +10%, Wit +20% | 5★ base stats S/St/P/G/W: 122/101/113/100/114
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med A Long A | Front G Pace B Late A End C
  - Unique: **Schwarzes Schwert** — Increase velocity when 3rd or worse on the final straight after racing calmly. If the user has maintained position in midpack, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Go with the Flow, Late Surger Savvy ○, Medium Corners ○, Homestretch Haste, Lane Legerdemain, Focus, In Body and Mind
- **[Precise Chocolatier]** `card 103702` ★3 default | Def style: Late | Growth: Sta +8%, Pow +8%, Wit +14% | 5★ base stats S/St/P/G/W: 115/107/103/100/125
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med A Long A | Front G Pace B Late A End C
  - Unique: **Guten Appetit ♪** — Draw extra strength from pride, increasing velocity continuously on the final straight if the skill user passed another runner at least 2 times on the final corner or later.
  - Potential/awakening skills (in unlock order): Long Shot ○, Position Pilfer, Tether, Medium Straightaways ○, Dominator, Late Surger Corners ○, Flash Forward
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T25 (Classic Early Jan): Top 5 Keisei Hai [G3, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T46 (Classic Late Nov): Run Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T48 (Classic Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Curren Chan (chara_id 1038)
- **[Fille �clair]** `card 103801` ★3 default | Def style: Pace | Growth: Spd +10%, Pow +20% | 5★ base stats S/St/P/G/W: 119/71/130/111/119
  - Aptitudes: Turf A / Dirt F | Spr A Mile D Med G Long G | Front B Pace A Late E End G
  - Unique: **#LookatCurren** — Gain momentum and begin to advance when passing another runner while well-positioned around halfway through the race.
  - Potential/awakening skills (in unlock order): Ramp Up, Disorient, Intimidate, Meticulous Measures, Dazzling Disorientation, Prepared to Pass, Adored by All
- **[Ma Ch�rie of the New Moon]** `card 103802` ★3 default | Def style: Pace | Growth: Spd +10%, Pow +10%, Wit +10% | 5★ base stats S/St/P/G/W: 122/65/133/104/126
  - Aptitudes: Turf A / Dirt F | Spr A Mile D Med G Long G | Front B Pace A Late E End G
  - Unique: **One True Color** — If positioned toward the front with 350m or less remaining and there is another Umamusume close behind, the determination to stay ahead makes it easier to break out of the pack.
  - Potential/awakening skills (in unlock order): Hesitant Front Runners, Pace Chaser Corners ○, Intimidate, Sprinting Gear, Adored by All, Pace Chaser Savvy ○, Turbo Sprint
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 1200m (Sprint) Right Inner]
    - T23 (Junior Early Dec): Have 3,000 fans
    - T29 (Classic Early Mar): Top 5 Fillies' Revue [G2, Hanshin Turf 1400m (Sprint) Right Inner]
    - T34 (Classic Late May): Top 5 Aoi Stakes [G3, Kyoto Turf 1200m (Sprint) Right Inner]
    - T36 (Classic Late Jun): Top 3 Hakodate Sprint Stakes [G3, Hakodate Turf 1200m (Sprint) Right]
    - T42 (Classic Late Sep): Top 3 Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T53 (Senior Early Mar): Top 3 Ocean Stakes [G3, Nakayama Turf 1200m (Sprint) Right Outer]
    - T54 (Senior Late Mar): Win Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]

### Kawakami Princess (chara_id 1039)
- **[Princess of Pink]** `card 103901` ★3 default | Def style: Late | Growth: Pow +10%, Gut +20% | 5★ base stats S/St/P/G/W: 122/87/131/101/109
  - Aptitudes: Turf A / Dirt G | Spr D Mile B Med A Long F | Front G Pace C Late A End D
  - Unique: **A Princess Must Seize Victory!** — Increase velocity with pretty princess power when engaged in a challenge on the final straight.
  - Potential/awakening skills (in unlock order): Nimble Navigator, Unyielding Spirit, Outer Swell, Late Surger Straightaways ○, No Stopping Me!, Standard Distance ○, Rising Dragon
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Have 7,000 fans
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T45 (Classic Early Nov): Top 3 Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T53 (Senior Early Mar): Top 3 Kinko Sho [G2, Chukyo Turf 2000m (Medium) Left]
    - T57 (Senior Early May): Top 3 Victoria Mile [G1, Tokyo Turf 1600m (Mile) Left]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T69 (Senior Early Nov): Win Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]

### Gold City (chara_id 1040)
- **[Authentic / 1928]** `card 104001` ★3 default | Def style: Late | Growth: Pow +10%, Gut +20% | 5★ base stats S/St/P/G/W: 109/113/114/112/102
  - Aptitudes: Turf A / Dirt D | Spr F Mile A Med B Long B | Front F Pace A Late A End F
  - Unique: **KEEP IT REAL.** — Moderately increase acceleration continuously with a captivating performance when starting to make a move from midpack in the second half of the race.
  - Potential/awakening skills (in unlock order): Hanshin Racecourse ○, Watchful Eye, Slick Surge, Slipstream, Keen Eye, Acceleration, On Your Left!
- **[Autumn Cosmos]** `card 104002` ★3 default | Def style: Late | Growth: Spd +8%, Pow +8%, Wit +14% | 5★ base stats S/St/P/G/W: 105/120/105/119/101
  - Aptitudes: Turf A / Dirt D | Spr F Mile A Med B Long B | Front F Pace A Late A End F
  - Unique: **Dancing in the Leaves** — Increase ability to break out of the pack when engaged in a challenge in midpack on the final corner.
  - Potential/awakening skills (in unlock order): Rainy Days ○, Opening Gambit, Be Still, Late Surger Savvy ○, Battle Formation, Late Surger Corners ○, Lie in Wait
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Sapporo Turf 1500m (Mile) Right]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T70 (Senior Late Nov): Win Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]

### Sakura Bakushin O (chara_id 1041)
- **[Blossom in Learning]** `card 104101` ★1 default | Def style: Pace | Growth: Spd +20%, Wit +10% | 5★ base stats S/St/P/G/W: 120/74/128/116/112
  - Aptitudes: Turf A / Dirt G | Spr A Mile B Med G Long G | Front A Pace A Late F End G
  - Unique: **Genius x Bakushin = Victory** — Increase velocity with BAKUSHIN power when engaged in a challenge toward the front in the second half of the race.
  - Potential/awakening skills (in unlock order): Flustered Front Runners, Pace Chaser Straightaways ○, Sprinting Gear, Huge Lead, Turbo Sprint, Countermeasure, Staggering Lead
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1200m (Sprint) Right Outer]
    - T21 (Junior Early Nov): Top 5 Keio Hai Junior Stakes [G2, Tokyo Turf 1400m (Sprint) Left]
    - T30 (Classic Late Mar): Run Spring Stakes [G2, Nakayama Turf 1800m (Mile) Right Inner]
    - T34 (Classic Late May): Top 5 Aoi Stakes [G3, Kyoto Turf 1200m (Sprint) Right Inner]
    - T42 (Classic Late Sep): Top 3 Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T54 (Senior Late Mar): Top 3 Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T60 (Senior Late Jun): Win Hakodate Sprint Stakes [G3, Hakodate Turf 1200m (Sprint) Right]
    - T61 (Senior Early Jul): Win CBC Sho [G3, Chukyo Turf 1200m (Sprint) Left]
    - T65 (Senior Early Sep): Win Centaur Stakes [G2, Hanshin Turf 1200m (Sprint) Right Inner]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T70 (Senior Late Nov): Win Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]

### Seeking the Pearl (chara_id 1042)
- **[Rocket?Star]** `card 104201` ★3 default | Def style: Pace | Growth: Spd +10%, Wit +20% | 5★ base stats S/St/P/G/W: 121/79/127/114/109
  - Aptitudes: Turf A / Dirt F | Spr A Mile A Med E Long G | Front C Pace A Late A End B
  - Unique: **I'm Possible!** — Increase velocity when positioned 2nd or later within 4 lengths of the lead with 200m remaining. If within 2 lengths, increase velocity greatly instead.
  - Potential/awakening skills (in unlock order): Firm Conditions ○, Sprint Straightaways ○, Unyielding Spirit, Light as a Feather, Shocking Flash, Head-On, Big-Sisterly
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kokura Turf 1200m (Sprint) Right]
    - T21 (Junior Early Nov): Top 5 Daily Hai Junior Stakes [G2, Kyoto Turf 1600m (Mile) Right Outer]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T33 (Classic Early May): Top 5 NHK Mile Cup [G1, Tokyo Turf 1600m (Mile) Left]
    - T41 (Classic Early Sep): Top 3 Rose Stakes [G2, Hanshin Turf 1800m (Mile) Right Outer]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T54 (Senior Late Mar): Top 3 Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T70 (Senior Late Nov): Win Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]

### Sweep Tosho (chara_id 1044)
- **[Platanus Witch]** `card 104401` ★3 default | Def style: End | Growth: Spd +10%, Pow +20% | 5★ base stats S/St/P/G/W: 123/104/135/79/109
  - Aptitudes: Turf A / Dirt G | Spr E Mile A Med A Long D | Front G Pace G Late A End A
  - Unique: **Victory belongs to me—Strelitzia! ☆** — If positioned toward the back and racing calmly until the start of the final corner, when there are 300m remaining, cast a magic spell to increase velocity continuously.
  - Potential/awakening skills (in unlock order): Trick (Rear), After-School Stroll, Take the Chance, Intense Gaze, Go-Home Specialist, Straightaway Spurt, Petrifying Gaze
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 1600m (Mile) Right Inner]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Win Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T45 (Classic Early Nov): Top 3 Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T60 (Senior Late Jun): Win Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T69 (Senior Early Nov): Win Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]

### Super Creek (chara_id 1045)
- **[Murmuring Stream]** `card 104501` ★2 default | Def style: Pace | Growth: Sta +10%, Wit +20% | 5★ base stats S/St/P/G/W: 84/129/92/129/116
  - Aptitudes: Turf A / Dirt G | Spr G Mile G Med A Long A | Front D Pace A Late B End G
  - Unique: **Pure Heart** — Greatly recover endurance when well-positioned mid-race.
  - Potential/awakening skills (in unlock order): Corner Recovery ○, Deep Breaths, Disorient, Ramp Up, Dazzling Disorientation, Hesitant Pace Chasers, Swinging Maestro
- **[Chiffon-Wrapped Mummy]** `card 104502` ★3 default | Def style: Pace | Growth: Spd +14%, Sta +8%, Gut +8% | 5★ base stats S/St/P/G/W: 90/129/92/119/120
  - Aptitudes: Turf A / Dirt G | Spr G Mile G Med A Long A | Front D Pace A Late B End G
  - Unique: **Give Mummy a Hug ♡** — Increase ability to break out of the pack when well-positioned and close to the runner ahead on the final straight.
  - Potential/awakening skills (in unlock order): Corner Adept ○, Murmur, Hydrate, Pace Chaser Corners ○, Professor of Curvature, Medium Straightaways ○, Mystifying Murmur
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T28 (Classic Late Feb): Top 3 Sumire Stakes [OP, Hanshin Turf 2200m (Medium) Right Inner]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Smart Falcon (chara_id 1046)
- **[LOVE?4EVER]** `card 104601` ★3 default | Def style: Front | Growth: Spd +20%, Pow +10% | 5★ base stats S/St/P/G/W: 115/104/104/122/105
  - Aptitudes: Turf E / Dirt A | Spr B Mile A Med A Long E | Front A Pace D Late G End G
  - Unique: **SPARKLY☆STARDOM** — Become empowered to keep the spotlight when positioned toward the front and close to the runner behind on a straight mid-race.
  - Potential/awakening skills (in unlock order): Prudent Positioning, Front Runner Savvy ○, Top Pick, Wet Conditions ○, Center Stage, Oi Racecourse ○, Trending in the Charts!
- **[Twilight Triumph]** `card 104602` ★3 default | Def style: Front | Growth: Spd +20%, Gut +10% | 5★ base stats S/St/P/G/W: 121/100/100/128/101
  - Aptitudes: Turf E / Dirt A | Spr B Mile A Med A Long E | Front A Pace D Late G End G
  - Unique: **α-star*** — Moderately increase velocity steadily when positioned toward the lead around halfway through the race. Also moderately recover endurance if it's a dirt race.
  - Potential/awakening skills (in unlock order): Top Pick, Front Runner Corners ○, With All My Soul, Got the Spirit!, Trending in the Charts!, Dust Cloud, Be the Center!
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Dirt 1600m (Mile) Left]
    - T25 (Classic Early Jan): Top 1 in 2 Pre-OP+ races (cumulative, by deadline)
    - T31 (Classic Early Apr): Run Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T37 (Classic Early Jul): Top 5 Japan Dirt Derby [G1, Oi Dirt 2000m (Medium) Right]
    - T45 (Classic Early Nov): Top 3 JBC Classic [G1, Oi Dirt 2000m (Medium) Right]
    - T48 (Classic Late Dec): Top 3 Tokyo Daishoten [G1, Oi Dirt 2000m (Medium) Right]
    - T52 (Senior Late Feb): Win February Stakes [G1, Tokyo Dirt 1600m (Mile) Left]
    - T60 (Senior Late Jun): Win Teio Sho [G1, Oi Dirt 2000m (Medium) Right]
    - T69 (Senior Early Nov): Win JBC Classic [G1, Oi Dirt 2000m (Medium) Right]
    - T71 (Senior Early Dec): Win Champions Cup [G1, Chukyo Dirt 1800m (Mile) Left]
    - T72 (Senior Late Dec): Win Tokyo Daishoten [G1, Oi Dirt 2000m (Medium) Right]

### Zenno Rob Roy (chara_id 1047)
- **[Heroic Author]** `card 104701` ★3 default | Def style: Pace | Growth: Sta +10%, Wit +20% | 5★ base stats S/St/P/G/W: 108/118/111/91/122
  - Aptitudes: Turf A / Dirt G | Spr G Mile E Med A Long A | Front G Pace A Late A End E
  - Unique: **Raise My Soul's Blade!** — Increase velocity when positioned toward the front late-race with 400m remaining. Increase velocity greatly instead if it's a G1 or similarly major race and the skill user is favored.
  - Potential/awakening skills (in unlock order): Fall Runner ○, Preferred Position, Medium Corners ○, Pace Chaser Corners ○, Race Planner, Long Straightaways ○, Refraction Arc
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Year): Junior Make Debut
    - T27 (Classic Year): Earn 5,000 fans
    - T32 (Classic Year): Aoba Sho
    - T34 (Classic Year): Tokyo Yushun (Japanese Derby)
    - T44 (Classic Year): Kikuka Sho
    - T48 (Classic Year): Arima Kinen
    - T56 (Senior Year): Tenno Sho (Spring)
    - T60 (Senior Year): Takarazuka Kinen
    - T68 (Senior Year): Tenno Sho (Autumn)
    - T70 (Senior Year): Japan Cup
    - T72 (Senior Year): Arima Kinen
    - T74 (Senior Year): URA Preliminary
    - T76 (Senior Year): URA Semi-Final
    - T78 (Senior Year): URA Final

### Tosen Jordan (chara_id 1048)
- **[Jokester ? Vibes]** `card 104801` ★3 default | Def style: Pace | Growth: Spd +10%, Pow +10%, Gut +10% | 5★ base stats S/St/P/G/W: 109/120/92/123/106
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med A Long B | Front C Pace A Late B End G
  - Unique: **Pop & Polish** — Get pumped and increase velocity when pressured or trying to pass another runner toward the front on the final straight.
  - Potential/awakening skills (in unlock order): Long Shot ○, Slick Surge, Medium Straightaways ○, Preferred Position, On Your Left!, All I've Got, Race Planner
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T45 (Classic Early Nov): Top 3 Copa Republica Argentina [G2, Tokyo Turf 2500m (Long) Left]
    - T48 (Classic Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Nakayama Festa (chara_id 1049)
- **[Desperate Measures]** `card 104901` ★3 default | Def style: Late | Growth: Spd +10%, Sta +10%, Pow +10% | 5★ base stats S/St/P/G/W: 119/113/121/92/105
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long B | Front G Pace A Late A End D
  - Unique: **Laugh at the Odds** — Increase velocity when well-positioned with 400m or less remaining after trying to pass another runner on the final corner or later. If unfavored, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Risk-Taker, Risky Business, All I've Got, Late Surger Straightaways ○, Nothing Ventured, Medium Straightaways ○, Risk-Maker
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Year): Junior Make Debut
    - T25 (Classic Year): Keisei Hai
    - T31 (Classic Year): Satsuki Sho
    - T34 (Classic Year): Tokyo Yushun (Japanese Derby)
    - T44 (Classic Year): Kikuka Sho
    - T47 (Classic Year): Chunichi Shimbun Hai
    - T60 (Senior Year): Takarazuka Kinen
    - T70 (Senior Year): Japan Cup
    - T74 (Senior Year): URA Preliminary
    - T76 (Senior Year): URA Semi-Final
    - T78 (Senior Year): URA Final

### Narita Taishin (chara_id 1050)
- **[Nevertheless]** `card 105001` ★3 default | Def style: End | Growth: Spd +10%, Gut +20% | 5★ base stats S/St/P/G/W: 118/100/121/97/114
  - Aptitudes: Turf A / Dirt G | Spr F Mile D Med A Long A | Front G Pace F Late B End A
  - Unique: **Nemesis** — Increase velocity with smoldering ambition when moving up from midpack on the final corner or later.
  - Potential/awakening skills (in unlock order): Lone Wolf, Standing By, Murmur, Straightaway Spurt, Sleeping Lion, End Closer Straightaways ○, Encroaching Shadow
- **[Difference Engineer]** `card 105002` ★3 default | Def style: End | Growth: Sta +8%, Gut +8%, Wit +14% | 5★ base stats S/St/P/G/W: 110/103/113/100/124
  - Aptitudes: Turf A / Dirt G | Spr F Mile D Med A Long A | Front G Pace F Late B End A
  - Unique: **Hephaestus** — Aim higher, increasing velocity from midpack upon approaching the final straight late-race.
  - Potential/awakening skills (in unlock order): Nimble Navigator, Breakin' Out, Take the Chance, End Closer Savvy ○, Breakin' Ahead, End Closer Straightaways ○, From the Brink
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Sapporo Turf 2000m (Medium) Right]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Win Nikkei Sho [G2, Nakayama Turf 2500m (Long) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Hanshin Turf 3200m (Long) Right Outer→Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Nishino Flower (chara_id 1051)
- **[Layered Petals]** `card 105101` ★3 default | Def style: Pace | Growth: Spd +15%, Pow +15% | 5★ base stats S/St/P/G/W: 113/99/116/105/117
  - Aptitudes: Turf A / Dirt F | Spr A Mile A Med E Long G | Front F Pace A Late A End G
  - Unique: **Budding Blossom** — If the user engaged in a challenge on a mid-race corner, increase acceleration when well-positioned late-race at least halfway through the final corner.
  - Potential/awakening skills (in unlock order): Straightaway Adept, Acceleration, Straight Descent, Sprinting Gear, Beeline Burst, Late Surger Corners ○, Determined Descent
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Sapporo Turf 1200m (Sprint) Right]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Run Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T42 (Classic Late Sep): Top 3 Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T54 (Senior Late Mar): Top 3 Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T56 (Senior Late Apr): Top 3 Milers Cup [G2, Kyoto Turf 1600m (Mile) Right Outer]
    - T59 (Senior Early Jun): Win Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]

### Haru Urara (chara_id 1052)
- **[Bestest Prize ?]** `card 105201` ★1 default | Def style: Late | Growth: Pow +10%, Gut +20% | 5★ base stats S/St/P/G/W: 115/79/123/119/114
  - Aptitudes: Turf G / Dirt A | Spr A Mile B Med G Long G | Front G Pace G Late A End B
  - Unique: **Super-Duper Climax** — Recover endurance with a glance at nearby runners when positioned toward the back on the final corner.
  - Potential/awakening skills (in unlock order): Lay Low, Sprinting Gear, 1,500,000 CC, Pace Strategy, Iron Will, Long Shot ○, Indomitable
- **[New Year ? New Urara!]** `card 105202` ★3 default | Def style: Late | Growth: Pow +20%, Gut +10% | 5★ base stats S/St/P/G/W: 115/66/130/119/120
  - Aptitudes: Turf G / Dirt A | Spr A Mile A Med G Long G | Front G Pace G Late A End B
  - Unique: **114th Time's the Charm** — Give max effort when far from the lead on the final corner, moderately increasing velocity steadily for a duration proportional to distance from the lead.
  - Potential/awakening skills (in unlock order): Prudent Positioning, Unyielding Spirit, Fighter, Shake It Out, Center Stage, Snowy Days ○, Hard Worker
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Dirt 1300m (Sprint) Left]
    - T37 (Classic Early Jul): Have 5,000 fans
    - T45 (Classic Early Nov): Have 9,000 fans
    - T48 (Classic Late Dec): Have 12,000 fans
    - T50 (Senior Late Jan): Top 5 Negishi Stakes [G3, Tokyo Dirt 1400m (Sprint) Left]
    - T52 (Senior Late Feb): Top 5 February Stakes [G1, Tokyo Dirt 1600m (Mile) Left]
    - T63 (Senior Early Aug): Top 5 Elm Stakes [G3, Sapporo Dirt 1700m (Mile) Right]
    - T69 (Senior Early Nov): Win JBC Sprint [G1, Oi Dirt 1200m (Sprint) Right]
    - T72 (Senior Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Bamboo Memory (chara_id 1053)
- **[Iron Ambition]** `card 105301` ★3 default | Def style: Late | Growth: Spd +10%, Pow +10%, Gut +10% | 5★ base stats S/St/P/G/W: 119/90/127/112/102
  - Aptitudes: Turf A / Dirt D | Spr A Mile A Med C Long G | Front G Pace E Late A End C
  - Unique: **Red-Hot Discipline!** — Very slightly increase acceleration for a brief duration when closing in from the back on the final corner or later late-race. Effect and duration increase when passing another runner (up to 3 times).
  - Potential/awakening skills (in unlock order): Ramp Up, Outer Swell, Pumped, Sprint Corners ○, Rising Dragon, Fearless, Full of Vigor
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 1200m (Sprint) Right Inner]
    - T24 (Junior Late Dec): Have 3,000 fans
    - T29 (Classic Early Mar): Have 6,000 fans
    - T44 (Classic Late Oct): Top 3 Swan Stakes [G2, Kyoto Turf 1400m (Sprint) Right Outer]
    - T54 (Senior Late Mar): Top 3 Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T60 (Senior Late Jun): Run Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T70 (Senior Late Nov): Win Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]

### Matikanefukukitaru (chara_id 1056)
- **[Rising?Fortune]** `card 105601` ★1 default | Def style: Late | Growth: Sta +20%, Pow +10% | 5★ base stats S/St/P/G/W: 106/111/121/111/101
  - Aptitudes: Turf A / Dirt F | Spr F Mile C Med A Long A | Front G Pace B Late A End F
  - Unique: **I See Victory in My Future!** — Clear a path forward with the power of divination when the way ahead is jammed late-race.
  - Potential/awakening skills (in unlock order): Lucky Seven, A Small Breather, Smoke Screen, Triple 7s, Illusionist, Trick (Rear), Super Lucky Seven
- **[Lucky Tidings]** `card 105602` ★3 default | Def style: Late | Growth: Sta +10%, Gut +10%, Wit +10% | 5★ base stats S/St/P/G/W: 106/122/115/115/92
  - Aptitudes: Turf A / Dirt F | Spr F Mile C Med A Long A | Front G Pace B Late A End F
  - Unique: **Bountiful Harvest** — Increase velocity with a surge of great fortune when pressured by another runner toward the back in the second half of the race.
  - Potential/awakening skills (in unlock order): Right-Handed ○, Slick Surge, Pressure, Inside Scoop, Overwhelming Pressure, Kyoto Racecourse ○, Innate Experience
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T29 (Classic Early Mar): Top 5 Yayoi Sho [G2, Nakayama Turf 2000m (Medium) Right Inner]
    - T30 (Classic Late Mar): Top 5 Spring Stakes [G2, Nakayama Turf 1800m (Mile) Right Inner]
    - T30 (Classic Late Mar): Top 5 Mainichi Hai [G3, Hanshin Turf 1800m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T53 (Senior Early Mar): Top 3 Kinko Sho [G2, Chukyo Turf 2000m (Medium) Left]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T63 (Senior Early Aug): Top 2 Kokura Kinen [G3, Kokura Turf 2000m (Medium) Right]
    - T61 (Senior Early Jul): Top 2 Hakodate Kinen [G3, Hakodate Turf 2000m (Medium) Right]
    - T64 (Senior Late Aug): Top 2 Sapporo Kinen [G2, Sapporo Turf 2000m (Medium) Right]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Meisho Doto (chara_id 1058)
- **[Turbulent Blue]** `card 105801` ★3 default | Def style: Pace | Growth: Sta +20%, Gut +10% | 5★ base stats S/St/P/G/W: 113/116/104/118/99
  - Aptitudes: Turf A / Dirt E | Spr G Mile F Med A Long A | Front F Pace A Late B End E
  - Unique: **I Never Goof Up!** — Aim for the front with unwavering determination when passing another runner late-race.
  - Potential/awakening skills (in unlock order): Pace Strategy, Medium Corners ○, Prepared to Pass, Non-Standard Distance ○, Speed Star, Subdued Pace Chasers, Indomitable
- **[Dot-o'-Lantern]** `card 105802` ★3 default | Def style: Pace | Growth: Pow +15%, Wit +15% | 5★ base stats S/St/P/G/W: 109/109/92/126/114
  - Aptitudes: Turf A / Dirt E | Spr G Mile F Med A Long A | Front F Pace A Late B End E
  - Unique: **Spooky, Scary, Happy** — Increase velocity and very slightly intimidate up to 2 runners ahead and up to 2 runners behind when positioned toward the front upon entering the final straight.
  - Potential/awakening skills (in unlock order): Corner Recovery ○, Head-On, Medium Straightaways ○, On the Attack, Neck and Neck, Right-Handed ○, Swinging Maestro
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Have 6,000 fans
    - T44 (Classic Late Oct): Have 15,000 fans
    - T49 (Senior Early Jan): Top 3 Nikkei Shinshun Hai [G2, Kyoto Turf 2400m (Medium) Right Outer]
    - T53 (Senior Early Mar): Win Kinko Sho [G2, Chukyo Turf 2000m (Medium) Left]
    - T60 (Senior Late Jun): Top 2 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 2 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Mejiro Dober (chara_id 1059)
- **[Off the Line]** `card 105901` ★3 default | Def style: Late | Growth: Spd +10%, Wit +20% | 5★ base stats S/St/P/G/W: 117/104/119/92/118
  - Aptitudes: Turf A / Dirt G | Spr E Mile A Med A Long F | Front C Pace B Late A End G
  - Unique: **Moving Past, and Beyond** — Having run the race calmly, increase acceleration with hardened determination when making a move mid-race, or on a crucial corner late-race whilst in midpack.
  - Potential/awakening skills (in unlock order): Kyoto Racecourse ○, Sharp Gaze, Soft Step, Late Surger Straightaways ○, All-Seeing Eyes, Up-Tempo, Yodo Invicta
- **[Sapphire Sojourn]** `card 105902` ★3 default | Def style: Late | Growth: Spd +20%, Wit +10% | 5★ base stats S/St/P/G/W: 115/95/113/105/122
  - Aptitudes: Turf A / Dirt G | Spr E Mile A Med A Long F | Front C Pace B Late A End G
  - Unique: **Wherever This Wonder Leads** — If positioned midpack on a downhill just before late-race and there's a large distance left to the finish, enjoy the race to the fullest, increasing velocity.
  - Potential/awakening skills (in unlock order): Kyoto Racecourse ○, Fearless, Take the Chance, Medium Straightaways ○, Dauntless, Full Throttle, From the Brink
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Niigata Turf 1600m (Mile) Left Outer]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Japanese Oaks [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Shuka Sho [G1, Kyoto Turf 2000m (Medium) Right Inner]
    - T48 (Classic Late Dec): Run Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T67 (Senior Early Oct): Win Fuchu Umamusume Stakes [G2, Tokyo Turf 1800m (Mile) Left]
    - T69 (Senior Early Nov): Win Queen Elizabeth II Cup [G1, Kyoto Turf 2200m (Medium) Right Outer]

### Nice Nature (chara_id 1060)
- **[Poinsettia Ribbon]** `card 106001` ★1 default | Def style: Late | Growth: Pow +20%, Wit +10% | 5★ base stats S/St/P/G/W: 118/99/123/96/114
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front F Pace B Late A End D
  - Unique: **Just a Little Farther!** — Increase velocity with flaring fighting spirit when positioned 3rd and about to lose late-race.
  - Potential/awakening skills (in unlock order): Kokura Racecourse ○, Murmur, Sharp Gaze, Hesitant Late Surgers, Mystifying Murmur, A Small Breather, All-Seeing Eyes
- **[Run & Win]** `card 106002` ★3 default | Def style: Late | Growth: Sta +10%, Pow +10%, Wit +10% | 5★ base stats S/St/P/G/W: 105/105/115/105/120
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front F Pace B Late A End D
  - Unique: **Go☆Go☆Goal!** — If the user passes another runner on the final corner or later, increase velocity from the midpack onward on the final straight. If the user isn't one of the top favorites, muster resolve to keep steadily increasing velocity.
  - Potential/awakening skills (in unlock order): Nimble Navigator, Tether, Late Surger Savvy ○, Take the Chance, Dominator, Long Shot ○, No Stopping Me!
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T26 (Classic Late Jan): Top 3 Wakagoma Stakes [OP, Kyoto Turf 2000m (Medium) Right Inner]
    - T39 (Classic Early Aug): Top 3 Kokura Kinen [G3, Kokura Turf 2000m (Medium) Right]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T71 (Senior Early Dec): Win Chunichi Shimbun Hai [G3, Chukyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### King Halo (chara_id 1061)
- **[King of Emeralds]** `card 106101` ★1 default | Def style: Late | Growth: Pow +20%, Gut +10% | 5★ base stats S/St/P/G/W: 120/82/127/100/121
  - Aptitudes: Turf A / Dirt G | Spr A Mile B Med B Long C | Front G Pace B Late A End D
  - Unique: **Prideful King** — Greatly increase velocity in a true display of skill with 200m remaining after racing calmly.
  - Potential/awakening skills (in unlock order): Outer Post Proficiency ○, Gap Closer, Studious, Soft Step, Blinding Flash, Unyielding Spirit, The Bigger Picture
- **[Cheerleader in Noble White]** `card 106102` ★3 default | Def style: Late | Growth: Spd +10%, Pow +10%, Gut +10% | 5★ base stats S/St/P/G/W: 122/76/134/108/110
  - Aptitudes: Turf A / Dirt G | Spr A Mile B Med B Long C | Front G Pace B Late A End D
  - Unique: **Louder! Tracen Cheer!** — If the user stays toward the very back during the first half of the race without being rushed, unleash fighting spirit to increase acceleration on the final straight.
  - Potential/awakening skills (in unlock order): Spring Runner ○, Gap Closer, Outer Swell, Watchful Eye, Rising Dragon, Late Surger Straightaways ○, Spring Spectacle
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 1600m (Mile) Right Inner]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Win Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Matikanetannhauser (chara_id 1062)
- **[Clippety-Tippety-Clop]** `card 106201` ★2 default | Def style: Late | Growth: Sta +20%, Gut +10% | 5★ base stats S/St/P/G/W: 103/117/106/114/110
  - Aptitudes: Turf A / Dirt G | Spr G Mile D Med A Long A | Front F Pace A Late A End E
  - Unique: **Go, Go, Mun!** — Recover endurance and moderately increase velocity with newfound resolve when in midpack around halfway through the race.
  - Potential/awakening skills (in unlock order): Calm in a Crowd, Pressure, Slick Surge, Shake It Out, Unruffled, Homestretch Haste, Overwhelming Pressure
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Chukyo Turf 2000m (Medium) Left]
    - T24 (Junior Late Dec): Top 5 in 1 G1+ races (cumulative, by deadline)
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T52 (Senior Late Feb): Top 3 Diamond Stakes [G3, Tokyo Turf 3400m (Long) Left]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T70 (Senior Late Nov): Top 3 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Mejiro Palmer (chara_id 1064)
- **[Line Breakthrough]** `card 106401` ★3 default | Def style: Front | Growth: Spd +10%, Sta +10%, Gut +10% | 5★ base stats S/St/P/G/W: 112/126/93/111/108
  - Aptitudes: Turf A / Dirt G | Spr G Mile F Med A Long A | Front A Pace E Late F End G
  - Unique: **Keep Pushing Ahead** — If positioned toward the front from the start of the race until the second half of the race, good vibes recover endurance and moderately increase velocity steadily.
  - Potential/awakening skills (in unlock order): Playtime's Over!, Front Runner Straightaways ○, Keeping the Lead, Early Lead, See Ya Later!, Long Shot ○, Vanguard Spirit
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T35 (Classic Early Jun): Have 9,000 fans
    - T37 (Classic Early Jul): Top 3 Hakodate Kinen [G3, Hakodate Turf 2000m (Medium) Right]
    - T49 (Senior Early Jan): Top 3 Nikkei Shinshun Hai [G2, Kyoto Turf 2400m (Medium) Right Outer]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Daitaku Helios (chara_id 1065)
- **[Fun?Fun?Party Night]** `card 106501` ★3 default | Def style: Pace | Growth: Spd +15%, Pow +15% | 5★ base stats S/St/P/G/W: 122/108/119/106/95
  - Aptitudes: Turf A / Dirt G | Spr B Mile A Med B Long E | Front A Pace A Late G End G
  - Unique: **Hands in the Air Like Ya Don't Care!** — Moderately crank the velocity when vibing toward the front sometime upon approaching late-race. If it's like a sprint or mile race or smth, moderately crank the velocity CONTINUOUSLY!
  - Potential/awakening skills (in unlock order): No Looking Back, Long Shot ○, Shifting Gears, Mile Straightaways ○, Changing Gears, Slipstream, Reckless Charge
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Year): Junior Make Debut
    - T23 (Junior Year): Hanshin Juvenile Fillies
    - T34 (Classic Year): Aoi Stakes
    - T46 (Classic Year): Mile Championship
    - T54 (Senior Year): Takamatsunomiya Kinen
    - T56 (Senior Year): Milers Cup
    - T59 (Senior Year): Yasuda Kinen
    - T70 (Senior Year): Mile Championship
    - T72 (Senior Year): Arima Kinen
    - T74 (Senior Year): URA Preliminary
    - T76 (Senior Year): URA Semi-Final
    - T78 (Senior Year): URA Final

### Satono Diamond (chara_id 1067)
- **[Natural Brilliance]** `card 106701` ★3 default | Def style: Late | Growth: Sta +15%, Wit +15% | 5★ base stats S/St/P/G/W: 111/108/113/101/117
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front G Pace B Late A End D
  - Unique: **Eternal Encompassing Shine** — If well-positioned at the start of the final straight, her strong willpower to win increases velocity. If positioned near the front, greatly increase velocity instead.
  - Potential/awakening skills (in unlock order): Right-Handed ○, Be Still, Medium Straightaways ○, Feature Act, Lie in Wait, Firm Conditions ○, Right-Handed Demon
- **[Jade's Prosperity]** `card 106702` ★3 default | Def style: Late | Growth: Spd +15%, Sta +15% | 5★ base stats S/St/P/G/W: 102/118/102/113/115
  - Aptitudes: Turf A / Dirt G | Spr G Mile C Med A Long A | Front G Pace B Late A End D
  - Unique: **Rain Cloud Bolt** — Shine brilliantly, increasing velocity and moderately recovering endurance when positioned midpack around halfway through the race.
  - Potential/awakening skills (in unlock order): Scramble, Stamina Eater, Fearless, Late Surger Straightaways ○, Claw Forward, Pedal to the Metal, Stamina Siphon
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T67 (Senior Early Oct): Win Kyoto Daishoten [G2, Kyoto Turf 2400m (Medium) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Kitasan Black (chara_id 1068)
- **[Gilded Shrine to Glory]** `card 106801` ★3 default | Def style: Front | Growth: Spd +20%, Sta +10% | 5★ base stats S/St/P/G/W: 119/122/97/105/107
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long A | Front A Pace B Late C End G
  - Unique: **Victory Cheer!** — Moderately increase velocity when positioned toward the front on the third corner in the second half of the race. Or, kick forward hard when toward the front on the backstretch late-race.
  - Potential/awakening skills (in unlock order): Focus, Long Straightaways ○, Early Lead, Medium Straightaways ○, Taking the Lead, Leader's Pride, Blast Forward
- **[Crane's Ambition]** `card 106802` ★3 default | Def style: Front | Growth: Spd +10%, Pow +10%, Wit +10% | 5★ base stats S/St/P/G/W: 122/104/108/100/116
  - Aptitudes: Turf A / Dirt G | Spr E Mile C Med A Long A | Front A Pace B Late C End G
  - Unique: **Bring on the Banquet!** — Surge ahead for a moderate duration and very slightly increase acceleration when positioned toward the front on a late-race corner far from the finish.
  - Potential/awakening skills (in unlock order): Dodging Danger, Early Lead, Fast-Paced, Rosy Outlook, Escape Artist, Groundwork, Taking the Lead
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Turf 2000m (Medium) Left]
    - T30 (Classic Late Mar): Have 5,000 fans
    - T42 (Classic Late Sep): Top 3 St. Lite Kinen [G2, Nakayama Turf 2200m (Medium) Right Outer]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T48 (Classic Late Dec): Top 3 Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T56 (Senior Late Apr): Top 3 Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T70 (Senior Late Nov): Top 3 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Sakura Chiyono O (chara_id 1069)
- **[Strength in Full Bloom]** `card 106901` ★3 default | Def style: Pace | Growth: Spd +10%, Gut +10%, Wit +10% | 5★ base stats S/St/P/G/W: 114/117/95/114/110
  - Aptitudes: Turf A / Dirt G | Spr E Mile A Med A Long E | Front B Pace A Late F End G
  - Unique: **Ambition to Surpass the Sakura** — Increase velocity with blossoming ambition when well-positioned and close to the runner ahead with 300m or less remaining.
  - Potential/awakening skills (in unlock order): Spring Runner ○, Prepared to Pass, Medium Corners ○, Corner Acceleration ○, Speed Star, Pace Chaser Savvy ○, Spring Spectacle
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hakodate Turf 1800m (Mile) Right]
    - T23 (Junior Early Dec): Top 5 Asahi Hai Futurity Stakes [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Tokyo Turf 2000m (Medium) Left]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T70 (Senior Late Nov): Top 2 Japan Cup [G1, Tokyo Turf 2400m (Medium) Left]

### Mejiro Ardan (chara_id 1071)
- **[Crystalline]** `card 107101` ★3 default | Def style: Pace | Growth: Spd +10%, Wit +20% | 5★ base stats S/St/P/G/W: 113/109/109/98/121
  - Aptitudes: Turf A / Dirt F | Spr E Mile B Med A Long D | Front C Pace A Late D End G
  - Unique: **A Lifelong Dream, A Moment's Flight** — Seize the moment when close to the runner behind on the final straight, slightly consuming endurance to greatly increase velocity for a moderate duration.
  - Potential/awakening skills (in unlock order): Left-Handed ○, Preferred Position, All I've Got, Pace Chaser Corners ○, Race Planner, Soft Step, Come What May
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Tokyo Turf 1800m (Mile) Left]
    - T30 (Classic Late Mar): Have 6,000 fans
    - T32 (Classic Late Apr): Top 5 Aoba Sho [G2, Tokyo Turf 2400m (Medium) Left]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T44 (Classic Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T67 (Senior Early Oct): Top 3 Mainichi Okan [G2, Tokyo Turf 1800m (Mile) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Yaeno Muteki (chara_id 1072)
- **[Blazed Head, Covered Fists]** `card 107201` ★3 default | Def style: Pace | Growth: Pow +20%, Gut +10% | 5★ base stats S/St/P/G/W: 113/99/119/119/100
  - Aptitudes: Turf A / Dirt E | Spr G Mile B Med A Long E | Front F Pace A Late A End G
  - Unique: **Peerless Dance of Flowering Flames** — If the user passes another runner on the final corner or later, increase velocity with fiery fighting spirit when in the front part of the pack with 300m or less remaining.
  - Potential/awakening skills (in unlock order): Ramp Up, Steadfast, Pace Chaser Corners ○, Fighting Spirit, It's On!, Corner Acceleration ○, Unyielding
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Turf 2000m (Medium) Right Inner]
    - T30 (Classic Late Mar): Top 5 Mainichi Hai [G3, Hanshin Turf 1800m (Mile) Right Outer]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Tokyo Turf 2000m (Medium) Left]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Run Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T54 (Senior Late Mar): Top 3 Osaka Hai [G1, Hanshin Turf 2000m (Medium) Right Inner]
    - T59 (Senior Early Jun): Top 3 Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T60 (Senior Late Jun): Top 3 Takarazuka Kinen [G1, Hanshin Turf 2200m (Medium) Right Inner]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Mejiro Bright (chara_id 1074)
- **[Brunissage Line]** `card 107401` ★3 default | Def style: Late | Growth: Sta +14%, Gut +8%, Wit +8% | 5★ base stats S/St/P/G/W: 109/130/106/92/113
  - Aptitudes: Turf A / Dirt G | Spr F Mile C Med A Long A | Front G Pace D Late A End A
  - Unique: **Lovely Spring Breeze** — From the midpack in the second half of the race, slightly increase velocity steadily for a duration based on remaining endurance.
  - Potential/awakening skills (in unlock order): Pace Strategy, End Closer Corners ○, Free-Spirited, Pressure, Indomitable, Stamina Eater, Of Calm Mind
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kyoto Turf 2000m (Medium) Right Inner]
    - T24 (Junior Late Dec): Top 5 Hopeful Stakes [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T31 (Classic Early Apr): Top 5 Satsuki Sho [G1, Nakayama Turf 2000m (Medium) Right Inner]
    - T34 (Classic Late May): Top 5 Tokyo Yushun (Japanese Derby) [G1, Tokyo Turf 2400m (Medium) Left]
    - T44 (Classic Late Oct): Top 3 Kikuka Sho [G1, Kyoto Turf 3000m (Long) Right Outer]
    - T47 (Classic Early Dec): Top 3 Stayers Stakes [G2, Nakayama Turf 3600m (Long) Right Inner]
    - T56 (Senior Late Apr): Win Tenno Sho (Spring) [G1, Kyoto Turf 3200m (Long) Right Outer]
    - T68 (Senior Late Oct): Top 3 Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]
    - T72 (Senior Late Dec): Win Arima Kinen [G1, Nakayama Turf 2500m (Long) Right Inner]

### Yamanin Zephyr (chara_id 1078)
- **[Fluttertail Spirit]** `card 107801` ★3 default | Def style: Pace | Growth: Spd +10%, Gut +10%, Wit +10% | 5★ base stats S/St/P/G/W: 119/101/99/118/113
  - Aptitudes: Turf A / Dirt D | Spr B Mile A Med A Long G | Front E Pace A Late C End G
  - Unique: **Sunny Breeze** — Very slightly increase acceleration continuously for a long duration when toward the front on the latter half of the final corner after biding time in the race's first half. Effect increases if 2nd.
  - Potential/awakening skills (in unlock order): Long Shot ○, Shifting Gears, Aspire, Mile Corners ○, Changing Gears, Corner Acceleration ○, Ambitious Breeze
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Nakayama Turf 1200m (Sprint) Right Outer]
    - T31 (Classic Early Apr): Top 5 New Zealand Trophy [G2, Nakayama Turf 1600m (Mile) Right Outer]
    - T34 (Classic Late May): Top 5 Aoi Stakes [G3, Kyoto Turf 1200m (Sprint) Right Inner]
    - T42 (Classic Late Sep): Top 3 Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T46 (Classic Late Nov): Top 3 Mile Championship [G1, Kyoto Turf 1600m (Mile) Right Outer]
    - T59 (Senior Early Jun): Win Yasuda Kinen [G1, Tokyo Turf 1600m (Mile) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T68 (Senior Late Oct): Win Tenno Sho (Autumn) [G1, Tokyo Turf 2000m (Medium) Left]

### Aston Machan (chara_id 1087)
- **[Flare]** `card 108701` ★3 default | Def style: Front | Growth: Spd +20%, Gut +10% | 5★ base stats S/St/P/G/W: 121/89/118/120/102
  - Aptitudes: Turf A / Dirt G | Spr A Mile B Med G Long G | Front A Pace A Late G End G
  - Unique: **Silent Letter** — Increase ability to break out of the pack with a strong desire to linger in fans' hearts when pressured toward the front with 400m or less remaining.
  - Potential/awakening skills (in unlock order): Wet Conditions ○, Light as a Feather, Early Lead, Sprint Corners ○, Taking the Lead, Groundwork, In High Spirits
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Kokura Turf 1200m (Sprint) Right]
    - T21 (Junior Early Nov): Top 5 Fantasy Stakes [G3, Kyoto Turf 1400m (Sprint) Right Outer]
    - T23 (Junior Early Dec): Top 5 Hanshin Juvenile Fillies [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T29 (Classic Early Mar): Top 5 Fillies' Revue [G2, Hanshin Turf 1400m (Sprint) Right Inner]
    - T31 (Classic Early Apr): Top 5 Oka Sho [G1, Hanshin Turf 1600m (Mile) Right Outer]
    - T42 (Classic Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]
    - T54 (Senior Late Mar): Top 3 Takamatsunomiya Kinen [G1, Chukyo Turf 1200m (Sprint) Left]
    - T66 (Senior Late Sep): Win Sprinters Stakes [G1, Nakayama Turf 1200m (Sprint) Right Outer]

### Copano Rickey (chara_id 1098)
- **[Eightfold?Fortune]** `card 109801` ★3 default | Def style: Pace | Growth: Pow +10%, Wit +20% | 5★ base stats S/St/P/G/W: 114/107/113/106/110
  - Aptitudes: Turf F / Dirt A | Spr C Mile A Med A Long G | Front A Pace A Late C End G
  - Unique: **Luck Runs My Way** — Moderately increase velocity sometime upon approaching late-race, then increase velocity and acceleration based on how many passive skills the skill user has in effect.
  - Potential/awakening skills (in unlock order): Sunny Sign, Pace Chaser Savvy ○, Medium Corners ○, Solid Steps, Chance of Victory, Collaborative Graded Races ○, Strong Steps
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Late Jun): Run Junior Make Debut [Debut, Hanshin Dirt 1800m (Mile) Right]
    - T24 (Junior Late Dec): Have 3,000 fans
    - T31 (Classic Early Apr): Top 3 Fukuryu Stakes [OP, Nakayama Dirt 1800m (Mile) Right]
    - T47 (Classic Early Dec): Top 3 Champions Cup [G1, Chukyo Dirt 1800m (Mile) Left]
    - T52 (Senior Late Feb): Top 3 February Stakes [G1, Tokyo Dirt 1600m (Mile) Left]
    - T57 (Senior Early May): Top 3 Kashiwa Kinen [G1, Funabashi Dirt 1600m (Mile) Left]
    - T60 (Senior Late Jun): Top 3 Teio Sho [G1, Oi Dirt 2000m (Medium) Right]
    - T67 (Senior Early Oct): Top 3 M.C. Nambu Hai [G1, Morioka Dirt 1600m (Mile) Left]
    - T69 (Senior Early Nov): Top 3 JBC Classic [G1, Oi Dirt 2000m (Medium) Right]
    - T72 (Senior Late Dec): Win Tokyo Daishoten [G1, Oi Dirt 2000m (Medium) Right]

### Hokko Tarumae (chara_id 1099)
- **[Starry Lightship]** `card 109901` ★3 default | Def style: Pace | Growth: Spd +10%, Sta +10%, Wit +10% | 5★ base stats S/St/P/G/W: 111/118/97/105/119
  - Aptitudes: Turf G / Dirt A | Spr F Mile A Med A Long E | Front B Pace A Late G End G
  - Unique: **Shine On, Tomakomai! ☆** — Slightly increase acceleration when well-positioned in the last spurt after engaging in a challenge on a mid-race corner in a dirt race. Effect increases if still going strong.
  - Potential/awakening skills (in unlock order): Kawasaki Racecourse ○, Top Pick, Stamina to Spare, Shrewd Step, Calm and Collected, Subdued Pace Chasers, Trending in the Charts!
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Year): Junior Make Debut
    - T31 (Classic Year): Earn 5,000 fans
    - T39 (Classic Year): Leopard Stakes
    - T47 (Classic Year): Champions Cup
    - T51 (Senior Year): Kawasaki Kinen
    - T57 (Senior Year): Kashiwa Kinen
    - T60 (Senior Year): Teio Sho
    - T69 (Senior Year): JBC Classic, JBC Classic, JBC Classic, JBC Classic
    - T71 (Senior Year): Champions Cup
    - T72 (Senior Year): Tokyo Daishoten
    - T74 (Senior Year): URA Preliminary
    - T76 (Senior Year): URA Semi-Final
    - T78 (Senior Year): URA Final

### Wonder Acute (chara_id 1100)
- **[Butterfly Sting]** `card 110001` ★3 default | Def style: Pace | Growth: Gut +15%, Wit +15% | 5★ base stats S/St/P/G/W: 102/100/103/123/122
  - Aptitudes: Turf G / Dirt A | Spr D Mile A Med A Long E | Front C Pace A Late C End E
  - Unique: **Never Say Never** — Moderately increase velocity when positioned toward the front with 300m remaining. If it's a dirt race and the skill user is close to the lead, also moderately surge ahead.
  - Potential/awakening skills (in unlock order): Down in the Dirt ○, Pace Chaser Savvy ○, Unyielding Spirit, Mile Straightaways ○, Big-Sisterly, Solid Steps, Dancer in the Dirt
  - Career objectives (URA/Unity/Grand Concert; Trackblazer uses Grade-Point goals instead):
    - T12 (Junior Year): Junior Make Debut
    - T30 (Classic Year): Earn 5,000 fans
    - T37 (Classic Year): Japan Dirt Derby
    - T42 (Classic Year): Sirius Stakes
    - T48 (Classic Year): Tokyo Daishoten
    - T51 (Senior Year): Kawasaki Kinen
    - T57 (Senior Year): Kashiwa Kinen
    - T60 (Senior Year): Teio Sho
    - T69 (Senior Year): JBC Classic, JBC Classic, JBC Classic, JBC Classic
    - T71 (Senior Year): Champions Cup
    - T72 (Senior Year): Tokyo Daishoten
    - T74 (Senior Year): URA Preliminary
    - T76 (Senior Year): URA Semi-Final
    - T78 (Senior Year): URA Final

## D7. Support cards (Global master.mdb 2026-09-07)

Values shown at max level for each limit break: SSR LB0..MLB = Lv30/35/40/45/50; SR = Lv25/30/35/40/45; R = Lv20/25/30/35/40. `-` = not present. Unique effect unlocks at the listed card level. Cards with release date after 2026-11-17 are flagged "unreleased". Hint skills = skills this card can teach via training hints (single_mode_hint_gain).

### [Beyond This Shining Moment] Silence Suzuka — SSR Speed `id 30002` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Initial Speed | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): Mood Effect% = [15]; Hint Frequency% = [20]
- Hint skills: Focus, Early Lead, Fast-Paced, Final Push, Rosy Outlook, Front Runner Straightaways ○, Front Runner Corners ○, Front Runner Savvy ○, Leader's Pride
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Dream Big!] Tokai Teio — SSR Speed `id 30003` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Initial Speed = [20]
- Hint skills: Prudent Positioning, Nimble Navigator, Go with the Flow, Thunderbolt Step, Soft Step, Shrewd Step
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Run(my)way] Gold City — SSR Speed `id 30014` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 3 | 3 | 4 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
- Unique effect (from Lv30): Speed Bonus = [1]; Initial Speed = [20]
- Hint skills: Sapporo Racecourse ○, Watchful Eye, Acceleration
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Eat Fast! Yum Fast!] Sakura Bakushin O — SSR Speed `id 30015` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Sprinting Gear, Frenzied Front Runners, Flustered Front Runners, Sprint Straightaways ○, Sprint Corners ○, Huge Lead, Countermeasure, Intimidate
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Even the Littlest Bud] Nishino Flower — SSR Speed `id 30018` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Speed | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
- Unique effect (from Lv30): Mood Effect% = [15]; Initial Friendship Gauge = [15]
- Hint skills: Hanshin Racecourse ○, Standard Distance ○, Firm Conditions ○, Updrafters, Pace Chaser Corners ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Double Carrot Punch!] Biko Pegasus — SSR Speed `id 30020` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Speed | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Specialty Priority = [20]
- Hint skills: Outer Post Proficiency ○, Wait-and-See, Gap Closer, Productive Plan, Updrafters, Meticulous Measures, Stop Right There!
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [The Setting Sun and Rising Stars] Special Week — SSR Speed `id 30025` (Global release 2025-06-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 5 | 6 | 8 | 10 | 10 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | - | - | - | 15 | 30 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Wet Conditions ○, Rainy Days ○, Homestretch Haste, Outer Swell, Steadfast, Hydrate, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Turbo Booooost!] Twin Turbo — SSR Speed `id 30026` (Global release 2025-07-02)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Competitive Spirit ○, Target in Sight ○, Early Lead, Fast-Paced, Leader's Pride, Moxie
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Fire at My Heels] Kitasan Black — SSR Speed `id 30028` (Global release 2025-07-16)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | - | - | - | 40 | 80 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Specialty Priority = [20]
- Hint skills: Corner Adept ○, Corner Recovery ○, Straightaway Recovery, Focus, Extra Tank, Long Corners ○, Front Runner Straightaways ○, Dodging Danger
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Princess Bride] Kawakami Princess — SSR Speed `id 30039` (Global release 2025-08-28)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Speed | 20 | 21 | 23 | 25 | 25 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Speed Bonus = [1]; Initial Speed = [20]
- Hint skills: Standard Distance ○, Preferred Position, Soft Step, Tactical Tweak
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Two Pieces] Narita Brian — SSR Speed `id 30044` (Global release 2025-10-07)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): Speed Bonus = [1]; Initial Speed = [20]
- Hint skills: Right-Handed ○, Preferred Position, Outer Swell, Inside Scoop, Medium Straightaways ○, Medium Corners ○, Long Straightaways ○, Hydrate
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [It's All Mine!] Sweep Tosho — SSR Speed `id 30045` (Global release 2025-10-14)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | - | - | - | 15 | 30 |
| Initial Speed | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Speed Bonus = [1]
- Hint skills: Prudent Positioning, Trick (Front), Trick (Rear), Murmur, I Can See Right Through You, After-School Stroll, Slipstream
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Hands Up, Crook!] Taiki Shuttle — SSR Speed `id 30053` (Global release 2026-06-04)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 2 | 2 | 3 | 3 | 4 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 3, 1, 30, 1]
- Hint skills: Wet Conditions ○, Productive Plan, Mile Straightaways ○, Shifting Gears, Acceleration, Speed Eater
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [That Time I Became the Strongest] Gold Ship — SSR Speed `id 30057` (Global release 2025-09-21)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 15 | 16 | 17 | 18 | 20 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | 10 | 12 | 15 | 17 | 20 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv40): Power Bonus = [1]; Hint Frequency% = [20]
- Hint skills: Standing By, Straightaway Spurt, Inside Scoop, Pressure, Smoke Screen, I Can See Right Through You, After-School Stroll, Strategist, Intense Gaze, End Closer Savvy ○, Highlander, Uma Stan, Groundwork, Sympathy
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Magical Heroine] Zenno Rob Roy — SSR Speed `id 30065` (Global release 2025-11-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 15 | 15 | 15 | 20 |
| Mood Effect% | 20 | 22 | 25 | 27 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Training Effectiveness% = [5]
- Hint skills: Straightaway Adept, Prudent Positioning, Nimble Navigator, Go with the Flow, Shrewd Step, Studious, Pace Chaser Savvy ○, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Party Formation] Mayano Top Gun — SSR Speed `id 30072` (Global release 2026-01-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | - | - | - | 40 | 80 |
- Unique effect (from Lv30): Power Bonus = [1]; Initial Friendship Gauge = [15]
- Hint skills: Non-Standard Distance ○, Corner Adept ○, Straightaway Adept, Straightaway Recovery, Nimble Navigator, Go with the Flow
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Searching for Unseen Sights] Silence Suzuka — SSR Speed `id 30076` (Global release 2026-01-22)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 10 | 10 | 10 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 2 |
| Hint Frequency% | 20 | 22 | 25 | 27 | 30 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Focus, Early Lead, Fast-Paced, Final Push, Rosy Outlook, Front Runner Straightaways ○, Front Runner Corners ○, Front Runner Savvy ○, Leader's Pride
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Touching Sleeves Is Good Luck! ?] Matikanefukukitaru — SSR Speed `id 30078` (Global release 2026-01-29)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Training Effectiveness% | - | 5 | 10 | 10 | 10 |
| Initial Speed | 10 | 15 | 20 | 25 | 30 |
| Initial Stamina | 10 | 15 | 20 | 25 | 30 |
| Initial Power | 10 | 15 | 20 | 25 | 30 |
| Initial Guts | 10 | 15 | 20 | 25 | 30 |
| Initial Wit | 10 | 15 | 20 | 25 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Energy Cost Reduction% | 5 | 6 | 8 | 10 | 10 |
- Unique effect (from Lv30): Mood Effect% = [15]; Failure Protection% = [10]
- Hint skills: Hakodate Racecourse ○, Calm in a Crowd, Trick (Rear), Late Surger Corners ○, A Small Breather, Lucky Seven, Triple 7s
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [My Way] Tosen Jordan — SSR Speed `id 30084` (Global release 2026-02-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Speed | 25 | 27 | 30 | 32 | 35 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Long Shot ○, Stamina to Spare, Position Pilfer, Medium Straightaways ○, Medium Corners ○, Pace Chaser Straightaways ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Peachy Silhouette] Narita Top Road — SSR Speed `id 30086` (Global release 2026-03-12)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 15 | 15 | 15 | 15 | 15 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): UNIQUE: Training Eff. scaling with fans = [10000, 20]
- Hint skills: Non-Standard Distance ○, Firm Conditions ○, Inner Post Proficiency ○, Preferred Position, Prepared to Pass, Long Straightaways ○, All I've Got
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Mag!c Number] Air Shakur — SSR Speed `id 30092` (Global release 2026-04-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | - | - | - | 15 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 3, 2]
- Hint skills: Standing By, Straightaway Spurt, Up-Tempo, End Closer Corners ○, Levelheaded
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Cheer that Changed the World] Seeking the Pearl — SSR Speed `id 30095` (Global release 2026-04-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
| Skill Point Bonus | 1 | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: scaling with Max Energy = [8, 100, 75, 5, 20]
- Hint skills: Firm Conditions ○, Prepared to Pass, Slick Surge, Sprinting Gear, Watchful Eye, Sharp Gaze, Pace Chaser Savvy ○, Late Surger Savvy ○, Head-On
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Q?0] Agnes Tachyon — SSR Speed `id 30101` (Global release 2026-07-22)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Speed | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 50 | 57 | 65 | 72 | 80 |
| Skill Point Bonus | - | - | - | 1 | 2 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [100, 1, 20]
- Hint skills: Up-Tempo, Medium Straightaways ○, Medium Corners ○, Tether, Pace Chaser Corners ○, Pace Chaser Savvy ○, Head-On, On the Attack
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Sentimental Flare ?] Maruzensky — SSR Speed `id 30107` (Global release 2026-07-02)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): UNIQUE: scaling with facility level = [8, 5]
- Hint skills: Summer Runner ○, Focus, Early Lead, Front Runner Straightaways ○, Front Runner Corners ○, Leader's Pride, Triple 7s, Groundwork, Slipstream, Playtime's Over!
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Sunlit Angel ?] Daitaku Helios — SSR Speed `id 30116` (Global release 2026-08-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | - | - | - | 1 | 2 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: initial stats per card type in deck = [10, 2]
- Hint skills: Firm Conditions ○, Fall Runner ○, Sunny Days ○, Mile Corners ○, Shifting Gears, Speed Eater, Sympathy, Slipstream, Mad Dash
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Hopeful Petals Dancing in the Night] Mejiro Ardan — SSR Speed `id 30119` (Global release 2026-09-07)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 5, 2]
- Hint skills: Left-Handed ○, Preferred Position, Soft Step, Pace Chaser Corners ○, Pace Chaser Savvy ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [U & Me] Mihono Bourbon — SSR Speed `id 30121` (Global release 2026-07-22)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Speed Bonus | - | - | - | 1 | 2 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10]
- Hint skills: Focus, Prudent Positioning, Early Lead, Leader's Pride, Front Runner Straightaways ○, Front Runner Corners ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Wild Rider] Vodka — SSR Power `id 30005` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Specialty Priority = [20]
- Hint skills: Tokyo Racecourse ○, Straightaway Adept, Straightaway Acceleration, Straightaway Recovery, Homestretch Haste, Slick Surge, Updrafters, Mile Straightaways ○, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Champion's Passion] El Condor Pasa — SSR Power `id 30007` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Specialty Priority = [20]
- Hint skills: Standard Distance ○, Sunny Days ○, Prepared to Pass, Up-Tempo, Medium Straightaways ○, Hawkeye, Pace Chaser Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [My Umadol Way! ?] Smart Falcon — SSR Power `id 30017` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Power Bonus = [1]; Initial Power = [20]
- Hint skills: Wet Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Corner Recovery ○, Oi Racecourse ○, Second Wind, Restart, Front Runner Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Get Lots of Hugs for Me] Oguri Cap — SSR Power `id 30024` (Global release 2025-06-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Power Bonus = [1]; Initial Power = [20]
- Hint skills: Cloudy Days ○, Corner Adept ○, Corner Acceleration ○, Focus, Nimble Navigator, Homestretch Haste, Up-Tempo, Acceleration, Hydrate, Groundwork
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Fiery Discipline] Yaeno Muteki — SSR Power `id 30032` (Global release 2025-08-03)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 3 | 3 | 4 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Specialty Priority = [20]
- Hint skills: Ramp Up, Homestretch Haste, Prepared to Pass, Up-Tempo, Tail Held High
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Dreams <I>Do</I> Come True!] Winning Ticket — SSR Power `id 30033` (Global release 2025-08-03)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | - | - | - | 15 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 22 | 25 | 27 | 30 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Firm Conditions ○, Cloudy Days ○, Position Pilfer, Slick Surge, Outer Swell
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Happiness Just around the Bend] Rice Shower — SSR Power `id 30034` (Global release 2025-11-06)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Stamina Bonus = [1]; Training Effectiveness% = [5]
- Hint skills: Kyoto Racecourse ○, Maverick ○, Deep Breaths, Frenzied Pace Chasers, Subdued Pace Chasers, Flustered Pace Chasers, Straight Descent, Disorient, Highlander
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Head-on Fight!] Bamboo Memory — SSR Power `id 30042` (Global release 2025-09-17)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Power | 15 | 17 | 20 | 22 | 25 |
| Initial Friendship Gauge | 20 | 22 | 25 | 27 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): Power Bonus = [1]; Initial Power = [20]
- Hint skills: Target in Sight ○, Straightaway Adept, Gap Closer, Mile Straightaways ○, Acceleration, Late Surger Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Mini?Vacation] Daiwa Scarlet — SSR Power `id 30047` (Global release 2025-10-14)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 15 | 16 | 17 | 18 | 20 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Initial Power = [20]
- Hint skills: Competitive Spirit ○, Preferred Position, Prepared to Pass, Rosy Outlook, Up-Tempo, Shifting Gears
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tonight, We Waltz] King Halo — SSR Power `id 30056` (Global release 2025-09-21)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Specialty Priority = [20]
- Hint skills: Firm Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Corner Recovery ○, Wait-and-See, Gap Closer
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Regal Racers] Tokai Teio — SSR Power `id 30058` (Global release 2099-01-01) **(unreleased)**
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 40 | 40 | 40 | 40 | 40 |
| Specialty Priority | 15 | 16 | 17 | 18 | 20 |
- Unique effect (from Lv30): Power Bonus = [1]; Initial Power = [20]
- Hint skills: Prudent Positioning, Nimble Navigator, Go with the Flow, Thunderbolt Step, Soft Step, Shrewd Step
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Beware! Halloween Night!] Tamamo Cross — SSR Power `id 30064` (Global release 2025-11-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Rosy Outlook, Frenzied Late Surgers, Flustered Late Surgers, Medium Corners ○, Thunderbolt Step, Soft Step, 1,500,000 CC
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Make! Some! NOISE!] Daitaku Helios — SSR Power `id 30071` (Global release 2025-12-28)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): Power Bonus = [1]; Initial Friendship Gauge = [15]
- Hint skills: Ramp Up, Stamina to Spare, Mile Corners ○, Shifting Gears, Speed Eater, Sympathy, Slipstream
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Dazzling Day in the Snow] Marvelous Sunday — SSR Power `id 30074` (Global release 2026-01-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Stamina | 25 | 27 | 30 | 32 | 35 |
| Initial Power | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
- Unique effect (from Lv40): Friendship Bonus% = [10]; Race Bonus% = [5]
- Hint skills: Straightaway Adept, Ramp Up, Hesitant Front Runners, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Lucky Star in the Sky] Admire Vega — SSR Power `id 30077` (Global release 2026-01-29)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Masterful Gambit, Tether, End Closer Straightaways ○, Levelheaded, Strategist
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [A Fan's Joy] Agnes Digital — SSR Power `id 30085` (Global release 2026-02-25)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Power Bonus | 1 | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): UNIQUE: Training Eff. if deck has >=X card types = [5, 15]
- Hint skills: Left-Handed ○, Mile Straightaways ○, Late Surger Straightaways ○, Uma Stan, Forward, March!, All I've Got
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Number 1 Outfit] Daiwa Scarlet — SSR Power `id 30093` (Global release 2026-04-12)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 5, 2]
- Hint skills: Competitive Spirit ○, Preferred Position, Prepared to Pass, Pace Chaser Corners ○, Straight Descent
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Go Go?Princess!] Kawakami Princess — SSR Power `id 30096` (Global release 2026-04-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Power | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv40): Power Bonus = [1]; Race Bonus% = [5]
- Hint skills: Standard Distance ○, Preferred Position, Soft Step, Tactical Tweak
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Sunny Passion ?] Haru Urara — SSR Power `id 30098` (Global release 2026-05-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): Skill Point Bonus = [1]
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6, Sta+4, Pow+12, SP+2

### [Tailwind to My Goals] Air Groove — SSR Power `id 30106` (Global release 2026-06-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 15 | 15 | 15 | 15 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 5, 1, 30, 1]
- Hint skills: Flustered End Closers, Hesitant End Closers, Late Surger Straightaways ○, Sharp Gaze, Be Still, Fearless
- Hint stat rewards (when hint has no skill left): Pow+6, Sta+2

### [Ah, Such Majesty] Daiichi Ruby — SSR Power `id 30114` (Global release 2026-08-12)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 25 | 26 | 27 | 28 | 30 |
| Initial Guts | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Specialty Priority | 50 | 57 | 65 | 72 | 80 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 5, 2]
- Hint skills: Slick Surge, Gap Closer, Subdued Front Runners, Flustered Front Runners, Hesitant Front Runners, Stop Right There!, Opening Gambit, Tether, Late Surger Straightaways ○, Lone Wolf, Fearless
- Hint stat rewards (when hint has no skill left): Pow+6, Sta+2

### [Welcome to Umayuru] Tanino Gimlet — SSR Power `id 30145` (Global release 2026-08-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 5 | 6 | 8 | 10 | 10 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 10 | 13 | 16 | 20 | 20 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 5, 2]
- Hint skills: Firm Conditions ○, Straightaway Spurt, Updrafters, Hawkeye, Take the Chance, Eager
- Hint stat rewards (when hint has no skill left): Pow+6, Sta+2

### [The Brightest Star in Japan!] Special Week — SSR Guts `id 30001` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Guts Bonus = [1]; Initial Guts = [20]
- Hint skills: Wet Conditions ○, Rainy Days ○, Homestretch Haste, Outer Swell, Steadfast, Hydrate, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Fairest Fleur] Grass Wonder — SSR Guts `id 30006` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Guts | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv30): Mood Effect% = [15]; Initial Friendship Gauge = [15]
- Hint skills: Nakayama Racecourse ○, Competitive Spirit ○, Homestretch Haste, Position Pilfer, Slick Surge, Updrafters, Flustered Pace Chasers, Tether
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Watch My Star Fly!] Ines Fujin — SSR Guts `id 30011` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | - | - | - | 40 | 80 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Initial Guts = [20]
- Hint skills: Steadfast, Speed Eater, Moxie, Slipstream, Playtime's Over!
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [BNWinner!] Winning Ticket — SSR Guts `id 30012` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Hint Frequency% = [20]
- Hint skills: Firm Conditions ○, Cloudy Days ○, Position Pilfer, Slick Surge, Outer Swell
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Urara's Day Off!] Haru Urara — SSR Guts `id 30019` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | - | - | - | 15 | 30 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Guts | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv40): Friendship Bonus% = [10]; Race Bonus% = [5]
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Go Ahead and Laugh] Mejiro Palmer — SSR Guts `id 30027` (Global release 2025-07-10)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Power Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Initial Guts = [20]
- Hint skills: Nakayama Racecourse ○, Hanshin Racecourse ○, Early Lead, Fast-Paced, Flustered Pace Chasers, Moxie, Sympathy
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Just Keep Going] Matikanetannhauser — SSR Guts `id 30030` (Global release 2025-07-16)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Guts | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv40): Friendship Bonus% = [10]; Initial Guts = [20]
- Hint skills: Lay Low, Pace Strategy, Steadfast, Deep Breaths, Fighter
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Who Wants the First Bite?] Hishi Akebono — SSR Guts `id 30040` (Global release 2025-08-28)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 3 | 3 | 4 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
| Specialty Priority | 10 | 13 | 16 | 20 | 20 |
- Unique effect (from Lv30): Mood Effect% = [15]; Specialty Priority = [20]
- Hint skills: Sunny Days ○, Final Push, Sprint Corners ○, Countermeasure, Meticulous Measures, Hydrate
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Winning Pitch] Mejiro Ryan — SSR Guts `id 30048` (Global release 2025-10-02)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Power Bonus = [1]; Skill Point Bonus = [1]
- Hint skills: Wet Conditions ○, Rainy Days ○, Up-Tempo, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Constellation of Stars] Twin Turbo — SSR Guts `id 30060` (Global release 2099-01-01) **(unreleased)**
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Guts | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 15 | 16 | 17 | 18 | 20 |
- Unique effect (from Lv30): Guts Bonus = [1]; Race Bonus% = [5]
- Hint skills: Competitive Spirit ○, Target in Sight ○, Early Lead, Fast-Paced, Leader's Pride, Moxie
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Warm Heart, Soft Steps] Ikuno Dictus — SSR Guts `id 30063` (Global release 2025-11-19)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Lay Low, Calm in a Crowd, Hawkeye, Studious, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Dancing Light into the Night] Yukino Bijin — SSR Guts `id 30070` (Global release 2025-12-14)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Guts | 20 | 21 | 23 | 25 | 25 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv40): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Nakayama Racecourse ○, Winter Runner ○, Steadfast, Medium Corners ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Super! Sonic! Flower Power!] Sakura Bakushin O — SSR Guts `id 30083` (Global release 2026-02-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Guts | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
- Unique effect (from Lv30): UNIQUE: friendship-threshold & off-specialty = [80, 20]
- Hint skills: Sprinting Gear, Frenzied Front Runners, Flustered Front Runners, Sprint Straightaways ○, Sprint Corners ○, Huge Lead, Countermeasure, Intimidate
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [A MORE MARVELOUS WORLD! ?] Marvelous Sunday — SSR Guts `id 30089` (Global release 2026-03-22)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Speed | - | - | - | 15 | 30 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [100, 2, 60]
- Hint skills: Straightaway Adept, Ramp Up, Hesitant Front Runners, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Gut+6, Spd+1, Pow+1

### [Make These Feelings Reach You!] Bamboo Memory — SSR Guts `id 30094` (Global release 2026-04-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 31 | 42 | 53 | 65 |
- Unique effect (from Lv30): UNIQUE: scaling as Energy decreases = [1, 10, 30, 15, 5]
- Hint skills: Target in Sight ○, Homestretch Haste, Outer Swell, Gap Closer, Updrafters, Mile Straightaways ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Twinkle in Your Eyes 8] El Condor Pasa — SSR Guts `id 30102` (Global release 2026-06-11)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Guts | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): UNIQUE: scaling with #supports at the training = [8, 5]
- Hint skills: Standard Distance ○, Preferred Position, Prepared to Pass, Hawkeye, Pace Chaser Straightaways ○, Pace Chaser Savvy ○, Head-On
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Take Hold of Our Dreams!] Special Week — SSR Guts `id 30105` (Global release 2026-06-25)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): Power Bonus = [1]; Initial Friendship Gauge = [15]
- Hint skills: Right-Handed ○, Nakayama Racecourse ○, Non-Standard Distance ○, Winter Runner ○, Long Straightaways ○, Pressure
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [A Good Heart Blossoms to Its Fullest] Sakura Chiyono O — SSR Guts `id 30109` (Global release 2026-07-02)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Guts Bonus | 1 | 1 | 1 | 1 | 1 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10, 1]
- Hint skills: Summer Runner ○, Mile Straightaways ○, Shifting Gears, Pace Chaser Straightaways ○, Pace Chaser Corners ○, Pace Chaser Savvy ○, Head-On
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [TT Ignition!] Twin Turbo — SSR Guts `id 30112` (Global release 2026-07-27)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Speed Bonus | - | - | - | 1 | 2 |
| Power Bonus | 1 | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: stacking bonus per Friendship Training = [5, 1, 3]
- Hint skills: Competitive Spirit ○, Target in Sight ○, Early Lead, Fast-Paced, Moxie, Leader's Pride, Mad Dash
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Onwards, Demon Queen Lackeys!] Shinko Windy — SSR Guts `id 30117` (Global release 2026-08-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10]
- Hint skills: Prepared to Pass, Hesitant Front Runners, Competitive Spirit ○, Wet Conditions ○, Full Tilt, Down in the Dirt ○, Got the Spirit!, Muddy ○, Oppression
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Pious Flame, Heavens Scorcher] Yaeno Muteki — SSR Guts `id 30120` (Global release 2026-09-07)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Guts | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [100, 6, 3]
- Hint skills: Ramp Up, Homestretch Haste, Prepared to Pass, Up-Tempo, Medium Straightaways ○, Medium Corners ○, Tail Held High
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Breakaway Battleship] Gold Ship — SSR Stamina `id 30004` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Stamina | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 3 | 3 | 4 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Initial Friendship Gauge = [15]
- Hint skills: Standing By, Straightaway Spurt, Inside Scoop, Pressure, Smoke Screen, I Can See Right Through You, After-School Stroll, Strategist, Intense Gaze, End Closer Savvy ○, Highlander, Uma Stan, Groundwork, Sympathy
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Foolproof Plan] Seiun Sky — SSR Stamina `id 30008` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv30): Mood Effect% = [15]; Specialty Priority = [20]
- Hint skills: Inner Post Proficiency ○, Long Shot ○, Trick (Front), Frenzied Late Surgers, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Split the Sky, White Lightning!] Tamamo Cross — SSR Stamina `id 30009` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Stamina | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Initial Stamina = [20]
- Hint skills: Rosy Outlook, Frenzied Late Surgers, Flustered Late Surgers, Medium Corners ○, Thunderbolt Step, Soft Step, 1,500,000 CC
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Piece of Mind] Super Creek — SSR Stamina `id 30016` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Stamina | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Specialty Priority = [20]
- Hint skills: Firm Conditions ○, Corner Recovery ○, Ramp Up, Homestretch Haste, Hesitant Pace Chasers
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Your Team Ace] Mejiro McQueen — SSR Stamina `id 30022` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | - | - | - | 1 | 2 |
| Hint Frequency% | - | - | - | 5 | 10 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv40): Stamina Bonus = [1]; Initial Stamina = [20]
- Hint skills: Kyoto Racecourse ○, Wet Conditions ○, Rainy Days ○, Corner Adept ○, Straightaway Adept, Stamina to Spare, Prepared to Pass, Deep Breaths, Inside Scoop, Extra Tank
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Showered in Joy] Rice Shower — SSR Stamina `id 30023` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 12 | 13 | 15 | 15 | 15 |
| Race Bonus% | - | - | - | 1 | 5 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): Friendship Bonus% = [10]; Hint Frequency% = [20]
- Hint skills: Kyoto Racecourse ○, Maverick ○, Deep Breaths, Frenzied Pace Chasers, Subdued Pace Chasers, Flustered Pace Chasers, Straight Descent, Disorient, Highlander
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [The Will to Overtake] Satono Diamond — SSR Stamina `id 30029` (Global release 2025-07-16)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Mood Effect% = [15]; Initial Friendship Gauge = [15]
- Hint skills: Firm Conditions ○, Sunny Days ○, Flustered Front Runners, Medium Corners ○, Tether, A Small Breather, Studious
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Peak Sakura Season] Sakura Chiyono O — SSR Stamina `id 30038` (Global release 2025-08-20)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Steadfast, Shifting Gears, Medium Corners ○, Pace Chaser Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [43, 8, 1] Nakayama Festa — SSR Stamina `id 30043` (Global release 2025-12-08)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | - | - | - | 5 | 10 |
| Initial Stamina | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Guts Bonus = [1]
- Hint skills: Wet Conditions ○, Long Shot ○, Slick Surge, Outer Swell, Steadfast, Late Surger Straightaways ○, Sharp Gaze, Lucky Seven, All I've Got
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Full-Blown Tantrum] Winning Ticket — SSR Stamina `id 30046` (Global release 2025-10-14)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
- Unique effect (from Lv30): Mood Effect% = [15]; Stamina Bonus = [1]
- Hint skills: Firm Conditions ○, Cloudy Days ○, Position Pilfer, Slick Surge, Outer Swell
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Fugue of Fortune] Mihono Bourbon — SSR Stamina `id 30059` (Global release 2099-01-01) **(unreleased)**
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 20 | 25 | 30 | 35 | 40 |
| Initial Stamina | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 40 | 40 | 40 | 40 | 40 |
- Unique effect (from Lv30): Stamina Bonus = [1]; Hint Frequency% = [20]
- Hint skills: Snowy Days ○, Early Lead, Front Runner Straightaways ○, Front Runner Corners ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Winning Dream] Silence Suzuka — SSR Stamina `id 30062` (Global release 2025-11-03)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Stamina | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Initial Stamina = [20]
- Hint skills: Focus, Early Lead, Fast-Paced, Final Push, Rosy Outlook, Front Runner Straightaways ○, Front Runner Corners ○, Front Runner Savvy ○, Leader's Pride
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [The Whistling Arrow's Taunt] Narita Brian — SSR Stamina `id 30069` (Global release 2025-12-14)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Specialty Priority = [20]
- Hint skills: Right-Handed ○, Preferred Position, Outer Swell, Inside Scoop, Medium Straightaways ○, Medium Corners ○, Long Straightaways ○, Hydrate
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [My Solo Spun in Spiraling Runs] Manhattan Cafe — SSR Stamina `id 30075` (Global release 2026-01-15)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Stamina Bonus = [1]
- Hint skills: Wet Conditions ○, Rainy Days ○, Long Straightaways ○, Passing Pro, Stamina Eater, Highlander
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Leaping into the Unknown] Meisho Doto — SSR Stamina `id 30079` (Global release 2026-01-29)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Stamina | 25 | 27 | 30 | 32 | 35 |
| Initial Guts | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Non-Standard Distance ○, Firm Conditions ○, Inner Post Proficiency ○, Long Shot ○, Hawkeye, Late Surger Straightaways ○, Shake It Out
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Little by Little] Mejiro Bright — SSR Stamina `id 30087` (Global release 2026-03-12)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Initial Stamina | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 4, 2]
- Hint skills: Right-Handed ○, Extra Tank, Passing Pro, Pressure, Stamina Eater
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Encha�nement] Symboli Rudolf — SSR Stamina `id 30090` (Global release 2026-04-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Guts Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv30): UNIQUE: initial stats per card type in deck = [10, 2]
- Hint skills: Subdued Front Runners, Subdued Pace Chasers, Subdued Late Surgers, Subdued End Closers, Medium Straightaways ○, Medium Corners ○, Tether, All I've Got
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Beloved Orchid Bouquet] Ikuno Dictus — SSR Stamina `id 30099` (Global release 2026-05-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
- Unique effect (from Lv30): UNIQUE: scaling with total friendship of deck = [8, 30]
- Hint skills: Calm in a Crowd, Position Pilfer, Late Surger Corners ○, Studious, Sharp Gaze, Late Surger Savvy ○, Be Still
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### ["Rhodonite and the Dreamstone"] Zenno Rob Roy — SSR Stamina `id 30104` (Global release 2026-06-11)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Stamina Bonus | - | 1 | 1 | 1 | 1 |
| Initial Stamina | 25 | 26 | 27 | 28 | 30 |
| Initial Guts | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | - | - | - | 2 | 3 |
| Hint Frequency% | - | - | - | 30 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10]
- Hint skills: Tokyo Racecourse ○, Up-Tempo, Medium Corners ○, Tether, Pace Chaser Savvy ○, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [It's on the House] Manhattan Cafe — SSR Stamina `id 30110` (Global release 2026-07-16)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Guts Bonus | - | - | - | 1 | 2 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 4, 2]
- Hint skills: Deep Breaths, Long Straightaways ○, Long Corners ○, Passing Pro, Pressure, Stamina Eater, Highlander
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Uchronia Architect] Biwa Hayahide — SSR Stamina `id 30113` (Global release 2026-07-27)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Stamina Bonus | - | - | - | 1 | 2 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10]
- Hint skills: Hanshin Racecourse ○, Wet Conditions ○, Outer Post Proficiency ○, Cloudy Days ○, Stamina to Spare, Passing Pro, Pace Chaser Straightaways ○, Pace Chaser Savvy ○, Tail Held High, Head-On, All Set
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Moonlit Devil ?] Mejiro Palmer — SSR Stamina `id 30115` (Global release 2026-08-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Initial Stamina | 25 | 26 | 27 | 28 | 30 |
| Initial Guts | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 50 | 57 | 65 | 72 | 80 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): 114 = [8, 5, 20]
- Hint skills: Early Lead, Final Push, Keeping the Lead, Moxie, Front Runner Savvy ○, Groundwork, Sympathy, Playtime's Over!
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [A Win Foreshadowed] Symboli Kris S — SSR Stamina `id 30118` (Global release 2026-09-01)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | - | - | - | 15 | 30 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 6, 2]
- Hint skills: Corner Recovery ○, Slick Surge, Long Straightaways ○, Passing Pro, Late Surger Corners ○, 1,500,000 CC, Fearless, Scramble
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Wave of Gratitude] Fine Motion — SSR Wit `id 30010` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Mood Effect% | - | - | - | 15 | 30 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Wit | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Right-Handed ○, Fall Runner ○, Outer Post Proficiency ○, Straightaway Acceleration, Nimble Navigator
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [7 More Centimeters] Air Shakur — SSR Wit `id 30013` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Wit | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 3 | 3 | 4 |
| Hint Frequency% | 40 | 45 | 50 | 55 | 60 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Mood Effect% = [15]; Initial Friendship Gauge = [15]
- Hint skills: Pressure, Levelheaded, Strategist
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Hometown Cheers] Yukino Bijin — SSR Wit `id 30031` (Global release 2025-07-27)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Initial Wit | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Nakayama Racecourse ○, Winter Runner ○, Steadfast, Medium Corners ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [My Thoughts, My Desires] Mejiro Dober — SSR Wit `id 30041` (Global release 2025-08-28)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 22 | 25 | 27 | 30 |
| Mood Effect% | 15 | 18 | 22 | 26 | 30 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | - | - | - | 1 | 5 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Kyoto Racecourse ○, Sunny Days ○, Up-Tempo, Steadfast, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Daring to Dream] Nice Nature — SSR Wit `id 30054` (Global release 2025-10-30)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Wit Bonus = [1]; Race Bonus% = [5]
- Hint skills: Kokura Racecourse ○, Corner Acceleration ○, Lay Low, Go with the Flow, Hesitant Late Surgers, Murmur, A Small Breather, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Paint the Sky Red] Seiun Sky — SSR Wit `id 30055` (Global release 2025-09-21)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 10 | 12 | 15 | 17 | 20 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Speed Bonus = [1]; Initial Wit = [20]
- Hint skills: Inner Post Proficiency ○, Long Shot ○, Trick (Front), Frenzied Late Surgers, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Our Resounding Steps] Biwa Hayahide — SSR Wit `id 30061` (Global release 2099-01-01) **(unreleased)**
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 20 | 20 | 20 | 20 |
| Mood Effect% | 10 | 11 | 12 | 13 | 15 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | - | - | - | 10 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 22 | 25 | 27 | 30 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Unique effect (from Lv30): Wit Bonus = [1]; Initial Friendship Gauge = [15]
- Hint skills: Hanshin Racecourse ○, Wet Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Frenzied End Closers
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [The Ghost Finds Halloween Magic] Mihono Bourbon — SSR Wit `id 30066` (Global release 2025-11-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 33 | 36 | 40 | 40 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Initial Wit | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 10 | 12 | 15 | 17 | 20 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv40): Training Effectiveness% = [5]; Initial Speed = [20]
- Hint skills: Snowy Days ○, Early Lead, Front Runner Straightaways ○, Front Runner Corners ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Cutie Pie with Shining Eyes] Curren Chan — SSR Wit `id 30068` (Global release 2025-12-14)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Sprinting Gear, Hesitant Late Surgers, Sprint Straightaways ○, Meticulous Measures, Disorient
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Strict Shopper] Narita Taishin — SSR Wit `id 30073` (Global release 2026-01-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): Speed Bonus = [1]; Specialty Priority = [20]
- Hint skills: Lay Low, Calm in a Crowd, Standing By, Masterful Gambit, End Closer Corners ○, Intense Gaze, Lone Wolf
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Little Cupcakes, Big Emotions] Nishino Flower — SSR Wit `id 30082` (Global release 2026-02-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Wit | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [100, 7, 3]
- Hint skills: Hanshin Racecourse ○, Standard Distance ○, Firm Conditions ○, Updrafters, Pace Chaser Corners ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Special Dreamers!] Satono Diamond — SSR Wit `id 30088` (Global release 2026-03-12)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 23 | 25 | 25 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Initial Wit | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 20 | 20 | 20 | 20 | 20 |
| Specialty Priority | 10 | 12 | 15 | 17 | 20 |
| Skill Point Bonus | 1 | 1 | 1 | 1 | 1 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv40): UNIQUE: Training Eff. if deck has >=X card types = [4, 10]
- Hint skills: Position Pilfer, Pressure, Late Surger Straightaways ○, Late Surger Corners ○, Late Surger Savvy ○, Be Still
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Escorte �toile] Sirius Symboli — SSR Wit `id 30091` (Global release 2026-04-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | 10 | 11 | 13 | 15 | 15 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 10 | 10 | 10 | 10 | 10 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): UNIQUE: stacking bonus per Friendship Training = [5, 1, 3]
- Hint skills: Wet Conditions ○, Medium Corners ○, Late Surger Straightaways ○, Lone Wolf, Be Still
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Dear Mr. C.B.] Mr. C.B. — SSR Wit `id 30097` (Global release 2026-04-30)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | - | - | - | 15 | 30 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 13 | 15 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 7, 1, 30, 1]
- Hint skills: Rainy Days ○, Corner Acceleration ○, Homestretch Haste, Straightaway Spurt, Medium Corners ○, Strategist, Tail Held High
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Day I Dreamed Of] Rice Shower — SSR Wit `id 30100` (Global release 2026-05-18)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Initial Friendship Gauge | - | - | - | 15 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 10 | 13 | 16 | 20 | 20 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10, 1]
- Hint skills: Deep Breaths, Pace Chaser Corners ○, Straight Descent, Disorient, Pace Chaser Savvy ○, Feature Act
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Machitan?Adventure] Matikanetannhauser — SSR Wit `id 30103` (Global release 2026-06-11)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | 1 | 1 | 1 | 1 | 1 |
| Wit Bonus | - | 1 | 1 | 1 | 1 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Wit | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [100, 31, 5]
- Hint skills: Corner Recovery ○, Lay Low, Pace Strategy, Nimble Navigator, Homestretch Haste, Shake It Out
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Trusting the Dice] Nakayama Festa — SSR Wit `id 30108` (Global release 2026-07-02)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Wit Bonus | 1 | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): UNIQUE: chance to make failure 0% = [20]
- Hint skills: Wet Conditions ○, Summer Runner ○, Long Shot ○, Nimble Navigator, Slick Surge, Steadfast, Late Surger Straightaways ○, Lucky Seven, Triple 7s, Uma Stan, All I've Got, Risky Business
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Teio-Oo-Oo!!!] Tokai Teio — SSR Wit `id 30111` (Global release 2026-07-27)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Wit Bonus | - | - | - | 1 | 2 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 33 | 36 | 40 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): UNIQUE: scaling with total friendship of deck = [8, 30]
- Hint skills: Competitive Spirit ○, Corner Adept ○, Prudent Positioning, Nimble Navigator, Go with the Flow, Soft Step, Pace Chaser Corners ○, With All My Soul
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Run Forth! Dash On! Ever Forward!] Oguri Cap — SSR Wit `id 30146` (Global release 2026-09-07)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Wit Bonus | - | - | - | 1 | 2 |
| Training Effectiveness% | 5 | 6 | 8 | 10 | 10 |
| Initial Friendship Gauge | 10 | 11 | 13 | 15 | 15 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 35 | 40 | 45 | 50 | 50 |
| Wit Friendship Recovery | 3 | 3 | 4 | 4 | 5 |
- Unique effect (from Lv30): 115 = [14, 5]
- Hint skills: Cloudy Days ○, Corner Adept ○, Nimble Navigator, Preferred Position, Up-Tempo, Pace Chaser Straightaways ○, Pace Chaser Corners ○, Straight Descent, Hydrate, All I've Got, Head-On, Steady Gait
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Reception] Tazuna Hayakawa — SSR Pal (Friend) `id 30021` (Global release 2021-02-24)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | 5 | 10 | 10 | 10 |
| Initial Speed | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Event Recovery% | 40 | 45 | 50 | 55 | 60 |
| Event Effectiveness% | 25 | 27 | 30 | 32 | 35 |
| Failure Protection% | 20 | 22 | 25 | 27 | 30 |
| Energy Cost Reduction% | 15 | 17 | 20 | 22 | 25 |
- Unique effect (from Lv30): Failure Protection% = [10]; Energy Cost Reduction% = [5]

### [Planned Perfection] Riko Kashimoto — SSR Pal (Friend) `id 30036` (Global release 2025-11-06)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | 5 | 10 | 10 | 10 |
| Initial Stamina | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Event Recovery% | 20 | 23 | 26 | 30 | 30 |
| Event Effectiveness% | 25 | 27 | 30 | 32 | 35 |
| Failure Protection% | 15 | 16 | 18 | 20 | 20 |
| Energy Cost Reduction% | 10 | 11 | 13 | 15 | 15 |
- Unique effect (from Lv30): Failure Protection% = [10]; Energy Cost Reduction% = [5]

### [From the Ground Up] Light Hello — SSR Pal (Friend) `id 30052` (Global release 2026-07-22)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | 5 | 10 | 10 | 10 |
| Initial Speed | - | - | - | 15 | 30 |
| Initial Guts | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Event Recovery% | 40 | 45 | 50 | 55 | 60 |
| Event Effectiveness% | 25 | 27 | 30 | 32 | 35 |
| Failure Protection% | 20 | 22 | 25 | 27 | 30 |
| Energy Cost Reduction% | 5 | 6 | 8 | 10 | 10 |
- Unique effect (from Lv30): UNIQUE: extra effect on Friendship Training = [28, 30]

### [This Might Sting!] Sasami Anshinzawa — SSR Pal (Friend) `id 30080` (Global release 2026-02-05)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Mood Effect% | 40 | 45 | 50 | 55 | 60 |
| Initial Friendship Gauge | 20 | 21 | 23 | 25 | 25 |
| Event Recovery% | - | - | - | 30 | 60 |
| Event Effectiveness% | 10 | 20 | 30 | 40 | 50 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
- Unique effect (from Lv30): 

### [Esteemed and Adored] Heirs to the Throne — SSR Group `id 30067` (Global release 2026-06-25)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | - | 1 | 1 | 1 | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 25 | 27 | 30 | 32 | 35 |
| Race Bonus% | - | - | - | 5 | 10 |
| Fan Bonus% | - | - | - | 10 | 15 |
| Event Recovery% | 20 | 23 | 26 | 30 | 30 |
| Event Effectiveness% | 15 | 16 | 18 | 20 | 20 |
| Wit Friendship Recovery | 1 | 1 | 1 | 2 | 2 |
- Unique effect (from Lv30): UNIQUE: needs Friendship gauge >= X = [80, 30, 2]

### [Passing the Dream On] Team Sirius — SSR Group `id 30081` (Global release 2026-03-26)
| Effect | LB0 (Lv30) | LB1 (Lv35) | LB2 (Lv40) | LB3 (Lv45) | LB4 (Lv50) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 12 | 13 | 15 |
| Mood Effect% | 15 | 16 | 17 | 18 | 20 |
| Initial Guts | - | - | - | 15 | 30 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 4 | 5 |
| Fan Bonus% | 5 | 6 | 7 | 8 | 10 |
| Event Recovery% | 20 | 23 | 26 | 30 | 30 |
| Event Effectiveness% | 15 | 16 | 18 | 20 | 20 |
| Skill Point Bonus | - | 1 | 1 | 1 | 1 |
| Wit Friendship Recovery | 1 | 1 | 1 | 1 | 2 |
- Unique effect (from Lv40): UNIQUE: needs Friendship gauge >= X = [80, 8, 10]

### [5:00 a.m.�Right on Schedule] Eishin Flash — SR Speed `id 20013` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Standard Distance ○, Straightaway Acceleration, Late Surger Straightaways ○, Late Surger Corners ○, Fighter
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Poolside High Tides] Narita Taishin — SR Speed `id 20014` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Speed | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Unique effect (from Lv25): Mood Effect% = [15]; Specialty Priority = [20]
- Hint skills: Lay Low, Calm in a Crowd, Standing By, Masterful Gambit, End Closer Corners ○, Intense Gaze, Lone Wolf
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [First-Rate Plan] King Halo — SR Speed `id 20020` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Speed Bonus = [1]; Initial Speed = [20]
- Hint skills: Firm Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Corner Recovery ○, Wait-and-See, Gap Closer
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Lamplit Training of a Witch-to-Be] Sweep Tosho — SR Speed `id 20023` (Global release 2025-06-26)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Prudent Positioning, Trick (Front), Trick (Rear), Murmur, I Can See Right Through You, After-School Stroll, Slipstream
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [///WARNING GATE///] Shinko Windy — SR Speed `id 20031` (Global release 2025-09-17)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Speed | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Wet Conditions ○, Competitive Spirit ○, Prepared to Pass, Hesitant Front Runners
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Mud-Caked Compa�ero] El Condor Pasa — SR Speed `id 20033` (Global release 2026-06-25)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Speed Bonus = [1]; Specialty Priority = [20]
- Hint skills: Standard Distance ○, Prepared to Pass, Up-Tempo, Pace Chaser Straightaways ○, Head-On
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [An Annoying Supervisor] Vodka — SR Speed `id 20039` (Global release 2025-12-28)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | - | 1 | 3 | 5 | 5 |
| Fan Bonus% | - | 5 | 7 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 1 | 1 |
| Hint Frequency% | 10 | 10 | 10 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Tokyo Racecourse ○, Straightaway Adept, Straightaway Acceleration, Straightaway Recovery, Homestretch Haste, Slick Surge, Updrafters, Mile Straightaways ○, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Cozy Cute Memory ?] Curren Chan — SR Speed `id 20044` (Global release 2026-03-22)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Race Bonus% = [5]
- Hint skills: Sprinting Gear, Hesitant Late Surgers, Sprint Straightaways ○, Meticulous Measures, Disorient
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Reach the Top!] Hishi Amazon — SR Power `id 20003` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Power | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Race Bonus% = [5]
- Hint skills: Stamina to Spare, Straightaway Spurt, End Closer Straightaways ○, Pace Chaser Savvy ○, End Closer Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Digital's Recharge Station] Agnes Digital — SR Power `id 20005` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Power | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Initial Power = [20]
- Hint skills: Lay Low, Calm in a Crowd, Mile Straightaways ○, Opening Gambit, Medium Straightaways ○, Late Surger Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Trial Initiation] Biwa Hayahide — SR Power `id 20006` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Hanshin Racecourse ○, Wet Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Frenzied End Closers
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Pal-Assisted Training] Mihono Bourbon — SR Power `id 20009` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Power Bonus | - | - | - | - | 1 |
| Initial Power | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Hint Frequency% = [20]
- Hint skills: Snowy Days ○, Early Lead, Front Runner Straightaways ○, Front Runner Corners ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [On and Off the Court] Mejiro Ryan — SR Power `id 20010` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | - | 1 | 3 | 5 | 5 |
| Fan Bonus% | - | 5 | 7 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
- Unique effect (from Lv25): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Wet Conditions ○, Rainy Days ○, Up-Tempo, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Let's Get This Party Lit!] Daitaku Helios — SR Power `id 20024` (Global release 2025-07-02)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Power Bonus | - | - | - | - | 1 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Mood Effect% = [15]; Specialty Priority = [20]
- Hint skills: Ramp Up, Stamina to Spare, Mile Corners ○, Shifting Gears, Speed Eater, Sympathy, Slipstream
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Lifting Your Spirits] Nishino Flower — SR Power `id 20027` (Global release 2025-07-27)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Power Bonus | - | - | - | - | 1 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Hanshin Racecourse ○, Standard Distance ○, Firm Conditions ○, Updrafters, Pace Chaser Corners ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Laughing through the Mud] Inari One — SR Power `id 20032` (Global release 2026-01-15)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Stamina Bonus = [1]
- Hint skills: Spring Runner ○, Winter Runner ○, Target in Sight ○, Ramp Up, Sharp Gaze, Tail Held High, Forward, March!, Familiar Ground
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Grma, Ramen ?] Fine Motion — SR Power `id 20037` (Global release 2025-11-19)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Power Bonus = [1]; Initial Friendship Gauge = [15]
- Hint skills: Right-Handed ○, Fall Runner ○, Outer Post Proficiency ○, Straightaway Acceleration, Nimble Navigator
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [The Perfect Morning Greeting!] Sakura Bakushin O — SR Power `id 20042` (Global release 2026-03-12)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Specialty Priority = [20]
- Hint skills: Sprinting Gear, Frenzied Front Runners, Flustered Front Runners, Sprint Straightaways ○, Sprint Corners ○, Huge Lead, Countermeasure, Intimidate
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [At the End of the Day] Special Week — SR Power `id 20043` (Global release 2026-03-12)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Stamina | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 4 | 5 |
| Fan Bonus% | 5 | 6 | 7 | 8 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Unique effect (from Lv35): Training Effectiveness% = [5]; Initial Power = [20]
- Hint skills: Wet Conditions ○, Homestretch Haste, Stamina to Spare, Steadfast, Pace Chaser Straightaways ○, Hydrate, Tactical Tweak
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Nothing Escapes the Vice Prez] Air Groove — SR Guts `id 20004` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Pace Strategy, Up-Tempo, Flustered End Closers, Hesitant End Closers, Medium Straightaways ○, Groundwork
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [City Girl 101] Yukino Bijin — SR Guts `id 20011` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Guts Bonus = [1]; Initial Guts = [20]
- Hint skills: Nakayama Racecourse ○, Winter Runner ○, Steadfast, Medium Corners ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Fighting for Fortune] Meisho Doto — SR Guts `id 20017` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Guts | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Hint Frequency% = [20]
- Hint skills: Non-Standard Distance ○, Firm Conditions ○, Inner Post Proficiency ○, Long Shot ○, Hawkeye, Late Surger Straightaways ○, Shake It Out
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [It's Just Water] Nice Nature — SR Guts `id 20019` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | - | 1 | 3 | 5 | 5 |
| Fan Bonus% | - | 5 | 7 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Mood Effect% = [15]; Initial Guts = [20]
- Hint skills: Kokura Racecourse ○, Corner Acceleration ○, Lay Low, Go with the Flow, Hesitant Late Surgers, Murmur, A Small Breather, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Now Dat's What I Call Grilled Squid!] Tamamo Cross — SR Guts `id 20022` (Global release 2026-02-05)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 10 | 11 | 12 | 13 | 15 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Skill Point Bonus = [1]; Initial Guts = [20]
- Hint skills: Rosy Outlook, Frenzied Late Surgers, Flustered Late Surgers, Medium Corners ○, Thunderbolt Step, Soft Step, 1,500,000 CC
- Hint stat rewards (when hint has no skill left): Gut+6, Spd+1, Pow+1

### [The World's My Oyster] Seeking the Pearl — SR Guts `id 20029` (Global release 2025-08-20)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Firm Conditions ○, Pace Strategy, Sprinting Gear, Watchful Eye, Sprint Straightaways ○, Unyielding Spirit
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [The Brightest Star Shines On] Sirius Symboli — SR Guts `id 20038` (Global release 2025-12-08)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Initial Speed = [20]
- Hint skills: Wet Conditions ○, Prepared to Pass, Medium Corners ○, Lone Wolf
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Aim for the Brightest] Admire Vega — SR Guts `id 20041` (Global release 2026-03-12)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Power Bonus | - | - | - | - | 1 |
| Initial Guts | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Speed Bonus = [1]; Race Bonus% = [5]
- Hint skills: Masterful Gambit, Tether, End Closer Straightaways ○, Levelheaded, Strategist
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Almost... an Umadol?! ?] Smart Falcon — SR Guts `id 20045` (Global release 2026-04-06)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Initial Guts | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | - | 1 | 3 | 5 | 5 |
| Fan Bonus% | - | 5 | 7 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv35): Training Effectiveness% = [5]; Initial Power = [20]
- Hint skills: Wet Conditions ○, Cloudy Days ○, Oi Racecourse ○, Front Runner Straightaways ○, Front Runner Savvy ○, Top Pick, Forward, March!
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [I Love You... Dear Food] Oguri Cap — SR Guts `id 20048` (Global release 2026-06-04)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Power Bonus = [1]; Race Bonus% = [5]
- Hint skills: Corner Acceleration ○, Nimble Navigator, Homestretch Haste, Acceleration, Unyielding Spirit, Groundwork, Pumped, Fearless
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [The 3rd Miracle] K.S.Miracle — SR Guts `id 20051` (Global release 2026-08-12)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Guts | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Skill Point Bonus = [1]
- Hint skills: Updrafters, Sprint Corners ○, Countermeasure, Pace Chaser Straightaways ○, Pace Chaser Savvy ○, On the Attack
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Go, Go! Tsuyoshi!] Tsurumaru Tsuyoshi — SR Guts `id 20052` (Global release 2026-09-01)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Guts Bonus = [1]; Training Effectiveness% = [5]
- Hint skills: Long Shot ○, Up-Tempo, Risky Business, Fighting Spirit, Full Throttle
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Cute + Cute = ?] Mayano Top Gun — SR Stamina `id 20007` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Mood Effect% | - | 10 | 15 | 20 | 20 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Stamina | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Specialty Priority = [20]
- Hint skills: Non-Standard Distance ○, Corner Adept ○, Straightaway Adept, Straightaway Recovery, Nimble Navigator, Go with the Flow
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [My Solo Drawn to Raindrop Drums] Manhattan Cafe — SR Stamina `id 20008` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Specialty Priority = [20]
- Hint skills: Wet Conditions ○, Rainy Days ○, Long Straightaways ○, Passing Pro, Stamina Eater, Highlander
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [The Perfect Book for You] Zenno Rob Roy — SR Stamina `id 20028` (Global release 2025-08-03)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | - | 30 | 45 | 60 | 60 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Initial Stamina = [20]
- Hint skills: Straightaway Adept, Prudent Positioning, Nimble Navigator, Go with the Flow, Shrewd Step, Studious, Pace Chaser Savvy ○, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Turf as Nails] Tosen Jordan — SR Stamina `id 20035` (Global release 2025-10-30)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Unique effect (from Lv25): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Long Shot ○, Stamina to Spare, Position Pilfer, Medium Straightaways ○, Medium Corners ○, Pace Chaser Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Hot Hearts and Cool Drinks] Mejiro Ryan — SR Stamina `id 20040` (Global release 2026-03-12)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Guts Bonus = [1]
- Hint skills: Slick Surge, Up-Tempo, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Step! Smile! Wink!] Tokai Teio — SR Stamina `id 20047` (Global release 2026-04-30)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Initial Stamina = [20]; Initial Guts = [20]
- Hint skills: Prudent Positioning, Nimble Navigator, Go with the Flow, Thunderbolt Step, Soft Step, Shrewd Step
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Well, Look Who's Home] Fuji Kiseki — SR Wit `id 20001` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | - | 1 | 3 | 5 | 5 |
| Fan Bonus% | - | 5 | 7 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Skill Point Bonus = [1]; Initial Wit = [20]
- Hint skills: Summer Runner ○, Cloudy Days ○, Trick (Front), Mile Corners ○, Unyielding Spirit
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Nothing Hard Work Can't Solve!] Daiwa Scarlet — SR Wit `id 20002` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Mood Effect% = [15]; Initial Friendship Gauge = [15]
- Hint skills: Competitive Spirit ○, Preferred Position, Prepared to Pass, Rosy Outlook, Up-Tempo, Shifting Gears
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Experimental Studies on Subject A] Agnes Tachyon — SR Wit `id 20012` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Skill Point Bonus = [1]; Hint Frequency% = [20]
- Hint skills: Up-Tempo, Medium Straightaways ○, Medium Corners ○, Tether
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [A Marvelous ? Plan] Marvelous Sunday — SR Wit `id 20015` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Mood Effect% = [15]; Initial Wit = [20]
- Hint skills: Straightaway Adept, Ramp Up, Hesitant Front Runners, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Fate's Forecast] Matikanefukukitaru — SR Wit `id 20016` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Friendship Bonus% = [10]; Initial Friendship Gauge = [15]
- Hint skills: Hakodate Racecourse ○, Calm in a Crowd, Trick (Rear), Late Surger Corners ○, A Small Breather, Lucky Seven, Triple 7s
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Ignore the Stares] Mejiro Dober — SR Wit `id 20018` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Wit | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Initial Wit = [20]
- Hint skills: Kyoto Racecourse ○, Sunny Days ○, Up-Tempo, Steadfast, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Never Skip Warm-Ups] Ikuno Dictus — SR Wit `id 20025` (Global release 2025-07-10)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Wit | 25 | 26 | 27 | 28 | 30 |
| Initial Friendship Gauge | - | 10 | 15 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Unique effect (from Lv25): Wit Bonus = [1]; Specialty Priority = [20]
- Hint skills: Lay Low, Calm in a Crowd, Hawkeye, Studious, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Messing Around] Nice Nature — SR Wit `id 20026` (Global release 2025-07-16)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 20 | 23 | 26 | 30 | 30 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Wit Friendship Recovery | - | 1 | 3 | 3 | 3 |
- Unique effect (from Lv35): Training Effectiveness% = [5]; Initial Wit = [20]
- Hint skills: Kokura Racecourse ○, Corner Acceleration ○, Lay Low, Go with the Flow, Hesitant Late Surgers, Murmur, A Small Breather, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [You Earned It!] Ines Fujin — SR Wit `id 20030` (Global release 2026-02-25)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Mood Effect% | - | 10 | 15 | 20 | 20 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Wit | 15 | 15 | 15 | 15 | 15 |
| Initial Friendship Gauge | 15 | 15 | 15 | 15 | 15 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 50 | 53 | 57 | 61 | 65 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Mood Effect% = [15]; Race Bonus% = [5]
- Hint skills: Steadfast, Speed Eater, Moxie, Slipstream, Playtime's Over!
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [My Heart Will Go On] Mejiro Ardan — SR Wit `id 20034` (Global release 2025-10-02)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 30 | 32 | 35 | 37 | 40 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 3 |
| Hint Frequency% | 40 | 42 | 45 | 47 | 50 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Mood Effect% = [15]; Hint Frequency% = [20]
- Hint skills: Left-Handed ○, Preferred Position, Soft Step, Pace Chaser Corners ○, Pace Chaser Savvy ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Reckless Witch Training] Sweep Tosho — SR Wit `id 20046` (Global release 2026-04-12)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 20 | 21 | 22 | 23 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | - | 1 | 3 | 5 | 5 |
| Initial Speed | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 10 | 10 | 10 | 10 | 10 |
| Race Bonus% | 5 | 6 | 7 | 8 | 10 |
| Fan Bonus% | 15 | 16 | 17 | 18 | 20 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Initial Wit = [20]
- Hint skills: Prudent Positioning, Murmur, End Closer Corners ○, I Can See Right Through You, After-School Stroll, End Closer Savvy ○, Slipstream
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Going for Gold] Gold City — SR Wit `id 20049` (Global release 2026-06-18)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 25 | 26 | 27 | 28 | 30 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Speed | - | 10 | 15 | 20 | 20 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Speed Bonus = [1]; Initial Wit = [20]
- Hint skills: Rainy Days ○, Long Shot ○, Watchful Eye, Tail Held High, Lone Wolf
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Bobbing with the Waves] Seiun Sky — SR Wit `id 20050` (Global release 2026-07-16)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 18 | 20 | 20 |
| Mood Effect% | 40 | 42 | 45 | 47 | 50 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 25 | 26 | 27 | 28 | 30 |
| Hint Levels | - | 1 | 1 | 2 | 2 |
| Hint Frequency% | - | 20 | 25 | 30 | 30 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
| Wit Friendship Recovery | 3 | 3 | 3 | 3 | 4 |
- Unique effect (from Lv25): Training Effectiveness% = [5]; Race Bonus% = [5]
- Hint skills: Early Lead, Fast-Paced, Hesitant Pace Chasers, Frenzied Late Surgers, Front Runner Savvy ○, Groundwork
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Trainers' Teamwork] Aoi Kiryuin — SR Pal (Friend) `id 20021` (Global release 2021-02-24)
| Effect | LB0 (Lv25) | LB1 (Lv30) | LB2 (Lv35) | LB3 (Lv40) | LB4 (Lv45) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | - | - | - | 5 |
| Initial Wit | - | 10 | 15 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Event Recovery% | 40 | 42 | 45 | 47 | 50 |
| Event Effectiveness% | 25 | 26 | 27 | 28 | 30 |
| Failure Protection% | 20 | 21 | 22 | 23 | 25 |
| Energy Cost Reduction% | 15 | 16 | 17 | 18 | 20 |
- Unique effect (from Lv25): Failure Protection% = [10]; Energy Cost Reduction% = [5]

### [Tracen Academy] Silence Suzuka — R Speed `id 10002` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Focus, Early Lead, Fast-Paced, Final Push, Rosy Outlook, Front Runner Straightaways ○, Front Runner Corners ○, Front Runner Savvy ○, Leader's Pride
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Tokai Teio — R Speed `id 10003` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Prudent Positioning, Nimble Navigator, Go with the Flow, Thunderbolt Step, Soft Step, Shrewd Step
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Maruzensky — R Speed `id 10004` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Speed | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Early Lead, Productive Plan, Mile Corners ○, Shifting Gears, Acceleration
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Taiki Shuttle — R Speed `id 10008` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Preferred Position, Prepared to Pass, Productive Plan, Updrafters, Mile Straightaways ○, Shifting Gears
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Gold City — R Speed `id 10017` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Sapporo Racecourse ○, Watchful Eye, Acceleration
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Sakura Bakushin O — R Speed `id 10018` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Sprinting Gear, Frenzied Front Runners, Flustered Front Runners, Sprint Straightaways ○, Sprint Corners ○, Huge Lead, Countermeasure, Intimidate
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Eishin Flash — R Speed `id 10038` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Standard Distance ○, Straightaway Acceleration, Late Surger Straightaways ○, Late Surger Corners ○, Fighter
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Narita Taishin — R Speed `id 10040` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Lay Low, Calm in a Crowd, Standing By, Masterful Gambit, End Closer Corners ○, Intense Gaze, Lone Wolf
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Nishino Flower — R Speed `id 10041` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Hanshin Racecourse ○, Standard Distance ○, Firm Conditions ○, Updrafters, Pace Chaser Corners ○
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Biko Pegasus — R Speed `id 10042` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Speed | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Outer Post Proficiency ○, Wait-and-See, Gap Closer, Productive Plan, Updrafters, Meticulous Measures, Stop Right There!
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] King Halo — R Speed `id 10048` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Firm Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Corner Recovery ○, Wait-and-See, Gap Closer
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Sweep Tosho — R Speed `id 10050` (Global release 2025-06-26)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Prudent Positioning, Trick (Front), Trick (Rear), Murmur, I Can See Right Through You, After-School Stroll, Slipstream
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Twin Turbo — R Speed `id 10051` (Global release 2025-07-02)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Competitive Spirit ○, Target in Sight ○, Early Lead, Fast-Paced, Leader's Pride, Moxie
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Kitasan Black — R Speed `id 10055` (Global release 2025-07-16)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
- Hint skills: Corner Adept ○, Corner Recovery ○, Straightaway Recovery, Focus, Extra Tank, Long Corners ○, Front Runner Straightaways ○, Dodging Danger
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Kawakami Princess — R Speed `id 10063` (Global release 2025-08-28)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Standard Distance ○, Preferred Position, Soft Step, Tactical Tweak
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Shinko Windy — R Speed `id 10066` (Global release 2025-09-17)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Speed | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Wet Conditions ○, Competitive Spirit ○, Prepared to Pass, Hesitant Front Runners
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Narita Brian — R Speed `id 10072` (Global release 2025-10-07)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Right-Handed ○, Preferred Position, Outer Swell, Inside Scoop, Medium Straightaways ○, Medium Corners ○, Long Straightaways ○, Hydrate
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Narita Top Road — R Speed `id 10077` (Global release 2026-03-12)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Non-Standard Distance ○, Firm Conditions ○, Inner Post Proficiency ○, Preferred Position, Prepared to Pass, Long Straightaways ○, All I've Got
- Hint stat rewards (when hint has no skill left): Spd+6, Pow+2

### [Tracen Academy] Oguri Cap — R Power `id 10005` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Cloudy Days ○, Corner Adept ○, Corner Acceleration ○, Focus, Nimble Navigator, Homestretch Haste, Up-Tempo, Acceleration, Hydrate, Groundwork
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Vodka — R Power `id 10007` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Tokyo Racecourse ○, Straightaway Adept, Straightaway Acceleration, Straightaway Recovery, Homestretch Haste, Slick Surge, Updrafters, Mile Straightaways ○, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] El Condor Pasa — R Power `id 10011` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Standard Distance ○, Sunny Days ○, Prepared to Pass, Up-Tempo, Medium Straightaways ○, Hawkeye, Pace Chaser Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Hishi Amazon — R Power `id 10024` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Stamina to Spare, Straightaway Spurt, End Closer Straightaways ○, Pace Chaser Savvy ○, End Closer Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Agnes Digital — R Power `id 10026` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Lay Low, Calm in a Crowd, Mile Straightaways ○, Opening Gambit, Medium Straightaways ○, Late Surger Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Biwa Hayahide — R Power `id 10029` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Hanshin Racecourse ○, Wet Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Frenzied End Closers
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Mihono Bourbon — R Power `id 10032` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Snowy Days ○, Early Lead, Front Runner Straightaways ○, Front Runner Corners ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Mejiro Ryan — R Power `id 10033` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Wet Conditions ○, Rainy Days ○, Up-Tempo, Medium Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Smart Falcon — R Power `id 10039` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Wet Conditions ○, Cloudy Days ○, Outer Post Proficiency ○, Corner Recovery ○, Oi Racecourse ○, Second Wind, Restart, Front Runner Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Daitaku Helios — R Power `id 10052` (Global release 2025-07-02)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Ramp Up, Stamina to Spare, Mile Corners ○, Shifting Gears, Speed Eater, Sympathy, Slipstream
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Yaeno Muteki — R Power `id 10058` (Global release 2025-08-03)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Ramp Up, Homestretch Haste, Prepared to Pass, Up-Tempo, Tail Held High
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Bamboo Memory — R Power `id 10065` (Global release 2025-09-17)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Power | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Target in Sight ○, Straightaway Adept, Gap Closer, Mile Straightaways ○, Acceleration, Late Surger Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Inari One — R Power `id 10068` (Global release 2026-01-15)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
- Hint skills: Spring Runner ○, Winter Runner ○, Target in Sight ○, Ramp Up, Sharp Gaze, Tail Held High, Forward, March!, Familiar Ground
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Admire Vega — R Power `id 10075` (Global release 2026-01-29)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Masterful Gambit, Tether, End Closer Straightaways ○, Levelheaded, Strategist
- Hint stat rewards (when hint has no skill left): Sta+2, Pow+6

### [Tracen Academy] Daiichi Ruby — R Power `id 10079` (Global release 2026-08-12)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Power | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Slick Surge, Gap Closer, Subdued Front Runners, Flustered Front Runners, Hesitant Front Runners, Stop Right There!, Opening Gambit, Tether, Late Surger Straightaways ○, Lone Wolf, Fearless
- Hint stat rewards (when hint has no skill left): Pow+6, Sta+2

### [Tracen Academy] Tanino Gimlet — R Power `id 10084` (Global release 2026-08-26)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
- Hint skills: Firm Conditions ○, Straightaway Spurt, Updrafters, Hawkeye, Take the Chance, Eager
- Hint stat rewards (when hint has no skill left): Pow+6, Sta+2

### [Tracen Academy] Special Week — R Guts `id 10001` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Wet Conditions ○, Rainy Days ○, Homestretch Haste, Outer Swell, Steadfast, Hydrate, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Grass Wonder — R Guts `id 10009` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Nakayama Racecourse ○, Competitive Spirit ○, Homestretch Haste, Position Pilfer, Slick Surge, Updrafters, Flustered Pace Chasers, Tether
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Winning Ticket — R Guts `id 10016` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Firm Conditions ○, Cloudy Days ○, Position Pilfer, Slick Surge, Outer Swell
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Haru Urara — R Guts `id 10020` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Guts | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Air Groove — R Guts `id 10025` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Pace Strategy, Up-Tempo, Flustered End Closers, Hesitant End Closers, Medium Straightaways ○, Groundwork
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Yukino Bijin — R Guts `id 10034` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Nakayama Racecourse ○, Winter Runner ○, Steadfast, Medium Corners ○
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Ines Fujin — R Guts `id 10035` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Steadfast, Speed Eater, Moxie, Slipstream, Playtime's Over!
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Meisho Doto — R Guts `id 10045` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Guts | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Non-Standard Distance ○, Firm Conditions ○, Inner Post Proficiency ○, Long Shot ○, Hawkeye, Late Surger Straightaways ○, Shake It Out
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Nice Nature — R Guts `id 10047` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Kokura Racecourse ○, Corner Acceleration ○, Lay Low, Go with the Flow, Hesitant Late Surgers, Murmur, A Small Breather, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Mejiro Palmer — R Guts `id 10054` (Global release 2025-07-10)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Power Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Nakayama Racecourse ○, Hanshin Racecourse ○, Early Lead, Fast-Paced, Flustered Pace Chasers, Moxie, Sympathy
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Matikanetannhauser — R Guts `id 10057` (Global release 2025-07-16)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Guts | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Lay Low, Pace Strategy, Steadfast, Deep Breaths, Fighter
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Seeking the Pearl — R Guts `id 10061` (Global release 2025-08-20)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Firm Conditions ○, Pace Strategy, Sprinting Gear, Watchful Eye, Sprint Straightaways ○, Unyielding Spirit
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Hishi Akebono — R Guts `id 10064` (Global release 2025-08-28)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Guts Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 5 | 6 | 8 | 10 | 10 |
- Hint skills: Sunny Days ○, Final Push, Sprint Corners ○, Countermeasure, Meticulous Measures, Hydrate
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Sirius Symboli — R Guts `id 10071` (Global release 2025-12-08)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Guts | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
- Hint skills: Wet Conditions ○, Prepared to Pass, Medium Corners ○, Lone Wolf
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] K.S.Miracle — R Guts `id 10080` (Global release 2026-08-12)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Guts | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Updrafters, Sprint Corners ○, Countermeasure, Pace Chaser Straightaways ○, Pace Chaser Savvy ○, On the Attack
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Tsurumaru Tsuyoshi — R Guts `id 10081` (Global release 2026-06-25)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Long Shot ○, Up-Tempo, Risky Business, Fighting Spirit, Full Throttle
- Hint stat rewards (when hint has no skill left): Spd+1, Pow+1, Gut+6

### [Tracen Academy] Gold Ship — R Stamina `id 10006` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Standing By, Straightaway Spurt, Inside Scoop, Pressure, Smoke Screen, I Can See Right Through You, After-School Stroll, Strategist, Intense Gaze, End Closer Savvy ○, Highlander, Uma Stan, Groundwork, Sympathy
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Mejiro McQueen — R Stamina `id 10010` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Kyoto Racecourse ○, Spring Runner ○, Stamina to Spare, Deep Breaths, Long Corners ○, Keeping the Lead, Hydrate, Disorient
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] T.M. Opera O — R Stamina `id 10012` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Stamina to Spare, Up-Tempo, Long Corners ○, Pace Chaser Straightaways ○, Tactical Tweak, Late Surger Straightaways ○, Studious
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Seiun Sky — R Stamina `id 10014` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Inner Post Proficiency ○, Long Shot ○, Trick (Front), Frenzied Late Surgers, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Rice Shower — R Stamina `id 10015` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Kyoto Racecourse ○, Maverick ○, Deep Breaths, Frenzied Pace Chasers, Subdued Pace Chasers, Flustered Pace Chasers, Straight Descent, Disorient, Highlander
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Super Creek — R Stamina `id 10019` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Stamina | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Firm Conditions ○, Corner Recovery ○, Ramp Up, Homestretch Haste, Hesitant Pace Chasers
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Tamamo Cross — R Stamina `id 10027` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Rosy Outlook, Frenzied Late Surgers, Flustered Late Surgers, Medium Corners ○, Thunderbolt Step, Soft Step, 1,500,000 CC
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Mayano Top Gun — R Stamina `id 10030` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Stamina | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Non-Standard Distance ○, Corner Adept ○, Straightaway Adept, Straightaway Recovery, Nimble Navigator, Go with the Flow
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Manhattan Cafe — R Stamina `id 10031` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Wet Conditions ○, Rainy Days ○, Long Straightaways ○, Passing Pro, Stamina Eater, Highlander
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Satono Diamond — R Stamina `id 10056` (Global release 2025-07-16)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Firm Conditions ○, Sunny Days ○, Flustered Front Runners, Medium Corners ○, Tether, A Small Breather, Studious
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Zenno Rob Roy — R Stamina `id 10059` (Global release 2025-08-03)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
- Hint skills: Straightaway Adept, Prudent Positioning, Nimble Navigator, Go with the Flow, Shrewd Step, Studious, Pace Chaser Savvy ○, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Sakura Chiyono O — R Stamina `id 10062` (Global release 2025-08-20)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Steadfast, Shifting Gears, Medium Corners ○, Pace Chaser Savvy ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Nakayama Festa — R Stamina `id 10067` (Global release 2025-12-08)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Stamina | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Wet Conditions ○, Long Shot ○, Slick Surge, Outer Swell, Steadfast, Late Surger Straightaways ○, Sharp Gaze, Lucky Seven, All I've Got
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Tosen Jordan — R Stamina `id 10070` (Global release 2025-10-30)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Stamina Bonus | - | - | - | - | 1 |
| Initial Stamina | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
- Hint skills: Long Shot ○, Stamina to Spare, Position Pilfer, Medium Straightaways ○, Medium Corners ○, Pace Chaser Straightaways ○
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Mejiro Bright — R Stamina `id 10076` (Global release 2026-03-12)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Guts Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
- Hint skills: Right-Handed ○, Extra Tank, Passing Pro, Pressure, Stamina Eater
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Symboli Kris S — R Stamina `id 10082` (Global release 2026-09-01)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Corner Recovery ○, Slick Surge, Long Straightaways ○, Passing Pro, Late Surger Corners ○, 1,500,000 CC, Fearless, Scramble
- Hint stat rewards (when hint has no skill left): Sta+6, Gut+2

### [Tracen Academy] Symboli Rudolf — R Wit `id 10013` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Speed Bonus | - | - | - | - | 1 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Preferred Position, Subdued Front Runners, Subdued Pace Chasers, Subdued Late Surgers, Subdued End Closers, Tether, Pace Chaser Savvy ○, Groundwork
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Daiwa Scarlet — R Wit `id 10023` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 35 | 38 | 42 | 46 | 50 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Competitive Spirit ○, Preferred Position, Prepared to Pass, Rosy Outlook, Up-Tempo, Shifting Gears
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Fine Motion — R Wit `id 10028` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Wit | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Right-Handed ○, Fall Runner ○, Outer Post Proficiency ○, Straightaway Acceleration, Nimble Navigator
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Agnes Tachyon — R Wit `id 10036` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Up-Tempo, Medium Straightaways ○, Medium Corners ○, Tether
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Air Shakur — R Wit `id 10037` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Skill Point Bonus | - | - | - | - | 1 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Pressure, Levelheaded, Strategist
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Marvelous Sunday — R Wit `id 10043` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Wit | 15 | 16 | 18 | 20 | 20 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Straightaway Adept, Ramp Up, Hesitant Front Runners, Hesitant Pace Chasers, Tail Held High
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Matikanefukukitaru — R Wit `id 10044` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Hakodate Racecourse ○, Calm in a Crowd, Trick (Rear), Late Surger Corners ○, A Small Breather, Lucky Seven, Triple 7s
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Mejiro Dober — R Wit `id 10046` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Kyoto Racecourse ○, Sunny Days ○, Up-Tempo, Steadfast, Late Surger Savvy ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Fuji Kiseki — R Wit `id 10049` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Summer Runner ○, Cloudy Days ○, Trick (Front), Mile Corners ○, Unyielding Spirit
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Ikuno Dictus — R Wit `id 10053` (Global release 2025-07-10)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Training Effectiveness% | 5 | 6 | 7 | 8 | 10 |
| Initial Wit | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Skill Point Bonus | - | - | - | - | 1 |
- Hint skills: Lay Low, Calm in a Crowd, Hawkeye, Studious, Sharp Gaze
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Mejiro Ardan — R Wit `id 10069` (Global release 2025-10-02)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 10 | 11 | 13 | 15 | 15 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Hint Levels | 2 | 2 | 2 | 2 | 2 |
| Hint Frequency% | 30 | 32 | 35 | 37 | 40 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Left-Handed ○, Preferred Position, Soft Step, Pace Chaser Corners ○, Pace Chaser Savvy ○
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Curren Chan — R Wit `id 10073` (Global release 2025-12-14)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Mood Effect% | 15 | 18 | 21 | 25 | 25 |
| Wit Bonus | - | - | - | - | 1 |
| Training Effectiveness% | 5 | 5 | 5 | 5 | 5 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Sprinting Gear, Hesitant Late Surgers, Sprint Straightaways ○, Meticulous Measures, Disorient
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Mr. C.B. — R Wit `id 10078` (Global release 2026-04-30)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Friendship Bonus% | 15 | 16 | 17 | 18 | 20 |
| Wit Bonus | - | - | - | - | 1 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Hint Levels | 1 | 1 | 1 | 2 | 2 |
| Hint Frequency% | 20 | 23 | 26 | 30 | 30 |
| Specialty Priority | 20 | 25 | 30 | 35 | 35 |
| Wit Friendship Recovery | 2 | 2 | 2 | 2 | 3 |
- Hint skills: Rainy Days ○, Corner Acceleration ○, Homestretch Haste, Straightaway Spurt, Medium Corners ○, Strategist, Tail Held High
- Hint stat rewards (when hint has no skill left): Wit+6, SP+5

### [Tracen Academy] Tazuna Hayakawa — R Pal (Friend) `id 10021` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | - | - | - | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Event Recovery% | 30 | 32 | 35 | 37 | 40 |
| Event Effectiveness% | 20 | 21 | 22 | 23 | 25 |
| Failure Protection% | 15 | 16 | 17 | 18 | 20 |
| Energy Cost Reduction% | 10 | 11 | 12 | 13 | 15 |

### [Tracen Academy] Aoi Kiryuin — R Pal (Friend) `id 10022` (Global release 2021-02-24)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | - | - | - | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Event Recovery% | 30 | 32 | 35 | 37 | 40 |
| Event Effectiveness% | 20 | 21 | 22 | 23 | 25 |
| Failure Protection% | 15 | 16 | 17 | 18 | 20 |
| Energy Cost Reduction% | 10 | 11 | 12 | 13 | 15 |

### [Tracen Academy] Riko Kashimoto — R Pal (Friend) `id 10060` (Global release 2025-11-06)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | - | - | - | 5 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 5 | 5 | 5 | 5 | 5 |
| Fan Bonus% | 10 | 11 | 12 | 13 | 15 |
| Event Recovery% | 20 | 23 | 26 | 30 | 30 |
| Event Effectiveness% | 20 | 21 | 22 | 23 | 25 |
| Failure Protection% | 10 | 11 | 13 | 15 | 15 |
| Energy Cost Reduction% | 5 | 6 | 8 | 10 | 10 |

### [Acupuncturist] Sasami Anshinzawa — R Pal (Friend) `id 10074` (Global release 2026-02-05)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Mood Effect% | 25 | 27 | 30 | 32 | 35 |
| Initial Friendship Gauge | 15 | 16 | 18 | 20 | 20 |
| Event Effectiveness% | 5 | 10 | 15 | 20 | 25 |
| Skill Point Bonus | - | - | - | - | 1 |

### [Event Producer] Light Hello — R Pal (Friend) `id 10083` (Global release 2026-07-22)
| Effect | LB0 (Lv20) | LB1 (Lv25) | LB2 (Lv30) | LB3 (Lv35) | LB4 (Lv40) |
|---|---|---|---|---|---|
| Training Effectiveness% | - | - | - | - | 5 |
| Initial Guts | 20 | 21 | 22 | 23 | 25 |
| Initial Friendship Gauge | 20 | 21 | 22 | 23 | 25 |
| Race Bonus% | 1 | 2 | 3 | 5 | 5 |
| Fan Bonus% | 5 | 6 | 8 | 10 | 10 |
| Event Recovery% | 30 | 32 | 35 | 37 | 40 |
| Event Effectiveness% | 20 | 21 | 22 | 23 | 25 |
| Failure Protection% | 15 | 16 | 17 | 18 | 20 |
| Energy Cost Reduction% | 5 | 6 | 8 | 10 | 10 |

## D8. Skill database (Global)

`Grade` = evaluation (rating) points the skill adds to the final career score (skill_data.grade_value). For skills with a distance/style/surface condition, rating is multiplied by your aptitude in that condition (see Part 3). `Cost` = base SP (before hint discounts). Rarity: 1 white, 2 gold, 3-5 unique (★1-2/★3/evolved), 6 evolved. `Cond` = activation condition in the race-sim DSL (uma-tools). `Wit check` = 1 means activation requires a Wit roll.

Effect type codes: 1-5 passive stat (Spd/Sta/Pow/Gut/Wit), 9 HP recovery (fraction of max HP; negative = drain), 21/22 current speed, 27 target speed (m/s), 28 lane speed, 31 acceleration (m/s²), 10 gate delay mult, 8 vision.

| ID | Name | Rarity | Cost | Grade | WitChk | Group | Condition | Pre-condition | Effects | Description |
|---|---|---|---|---|---|---|---|---|---|---|
| 200011 | Right-Handed ◎ | 1 | 110 | 174 | 0 | 20001 | `rotation==1` | `` | t1:60 | Increase performance on right-handed tracks. |
| 200012 | Right-Handed ○ | 1 | 90 | 129 | 0 | 20001 | `rotation==1` | `` | t1:40 | Moderately increase performance on right-handed tracks. |
| 200013 | Right-Handed × | 1 | 50 | -129 | 0 | 20001 | `rotation==1` | `` | t1:-40 | Moderately decrease performance on right-handed tracks. |
| 200021 | Left-Handed ◎ | 1 | 110 | 174 | 0 | 20002 | `rotation==2` | `` | t1:60 | Increase performance on left-handed tracks. |
| 200022 | Left-Handed ○ | 1 | 90 | 129 | 0 | 20002 | `rotation==2` | `` | t1:40 | Moderately increase performance on left-handed tracks. |
| 200023 | Left-Handed × | 1 | 50 | -129 | 0 | 20002 | `rotation==2` | `` | t1:-40 | Moderately decrease performance on left-handed tracks. |
| 200031 | Tokyo Racecourse ◎ | 1 | 110 | 174 | 0 | 20003 | `track_id==10006` | `` | t2:60 | Increase performance at Tokyo Racecourse. |
| 200032 | Tokyo Racecourse ○ | 1 | 90 | 129 | 0 | 20003 | `track_id==10006` | `` | t2:40 | Moderately increase performance at Tokyo Racecourse. |
| 200033 | Tokyo Racecourse × | 1 | 50 | -129 | 0 | 20003 | `track_id==10006` | `` | t2:-40 | Moderately decrease performance at Tokyo Racecourse. |
| 200041 | Nakayama Racecourse ◎ | 1 | 110 | 174 | 0 | 20004 | `track_id==10005` | `` | t2:60 | Increase performance at Nakayama Racecourse. |
| 200042 | Nakayama Racecourse ○ | 1 | 90 | 129 | 0 | 20004 | `track_id==10005` | `` | t2:40 | Moderately increase performance at Nakayama Racecourse. |
| 200043 | Nakayama Racecourse × | 1 | 50 | -129 | 0 | 20004 | `track_id==10005` | `` | t2:-40 | Moderately decrease performance at Nakayama Racecourse. |
| 200051 | Hanshin Racecourse ◎ | 1 | 110 | 174 | 0 | 20005 | `track_id==10009` | `` | t2:60 | Increase performance at Hanshin Racecourse. |
| 200052 | Hanshin Racecourse ○ | 1 | 90 | 129 | 0 | 20005 | `track_id==10009` | `` | t2:40 | Moderately increase performance at Hanshin Racecourse. |
| 200053 | Hanshin Racecourse × | 1 | 50 | -129 | 0 | 20005 | `track_id==10009` | `` | t2:-40 | Moderately decrease performance at Hanshin Racecourse. |
| 200061 | Kyoto Racecourse ◎ | 1 | 110 | 174 | 0 | 20006 | `track_id==10008` | `` | t2:60 | Increase performance at Kyoto Racecourse. |
| 200062 | Kyoto Racecourse ○ | 1 | 90 | 129 | 0 | 20006 | `track_id==10008` | `` | t2:40 | Moderately increase performance at Kyoto Racecourse. |
| 200063 | Kyoto Racecourse × | 1 | 50 | -129 | 0 | 20006 | `track_id==10008` | `` | t2:-40 | Moderately decrease performance at Kyoto Racecourse. |
| 200071 | Chukyo Racecourse ◎ | 1 | 110 | 174 | 0 | 20007 | `track_id==10007` | `` | t2:60 | Increase performance at Chukyo Racecourse. |
| 200072 | Chukyo Racecourse ○ | 1 | 90 | 129 | 0 | 20007 | `track_id==10007` | `` | t2:40 | Moderately increase performance at Chukyo Racecourse. |
| 200073 | Chukyo Racecourse × | 1 | 50 | -129 | 0 | 20007 | `track_id==10007` | `` | t2:-40 | Moderately decrease performance at Chukyo Racecourse. |
| 200081 | Sapporo Racecourse ◎ | 1 | 90 | 174 | 0 | 20008 | `track_id==10001` | `` | t2:60 | Increase performance at Sapporo Racecourse. |
| 200082 | Sapporo Racecourse ○ | 1 | 70 | 129 | 0 | 20008 | `track_id==10001` | `` | t2:40 | Moderately increase performance at Sapporo Racecourse. |
| 200083 | Sapporo Racecourse × | 1 | 40 | -129 | 0 | 20008 | `track_id==10001` | `` | t2:-40 | Moderately decrease performance at Sapporo Racecourse. |
| 200091 | Hakodate Racecourse ◎ | 1 | 90 | 174 | 0 | 20009 | `track_id==10002` | `` | t2:60 | Increase performance at Hakodate Racecourse. |
| 200092 | Hakodate Racecourse ○ | 1 | 70 | 129 | 0 | 20009 | `track_id==10002` | `` | t2:40 | Moderately increase performance at Hakodate Racecourse. |
| 200093 | Hakodate Racecourse × | 1 | 40 | -129 | 0 | 20009 | `track_id==10002` | `` | t2:-40 | Moderately decrease performance at Hakodate Racecourse. |
| 200101 | Fukushima Racecourse ◎ | 1 | 90 | 174 | 0 | 20010 | `track_id==10004` | `` | t2:60 | Increase performance at Fukushima Racecourse. |
| 200102 | Fukushima Racecourse ○ | 1 | 70 | 129 | 0 | 20010 | `track_id==10004` | `` | t2:40 | Moderately increase performance at Fukushima Racecourse. |
| 200103 | Fukushima Racecourse × | 1 | 40 | -129 | 0 | 20010 | `track_id==10004` | `` | t2:-40 | Moderately decrease performance at Fukushima Racecourse. |
| 200111 | Niigata Racecourse ◎ | 1 | 90 | 174 | 0 | 20011 | `track_id==10003` | `` | t2:60 | Increase performance at Niigata Racecourse. |
| 200112 | Niigata Racecourse ○ | 1 | 70 | 129 | 0 | 20011 | `track_id==10003` | `` | t2:40 | Moderately increase performance at Niigata Racecourse. |
| 200113 | Niigata Racecourse × | 1 | 40 | -129 | 0 | 20011 | `track_id==10003` | `` | t2:-40 | Moderately decrease performance at Niigata Racecourse. |
| 200121 | Kokura Racecourse ◎ | 1 | 90 | 174 | 0 | 20012 | `track_id==10010` | `` | t2:60 | Increase performance at Kokura Racecourse. |
| 200122 | Kokura Racecourse ○ | 1 | 70 | 129 | 0 | 20012 | `track_id==10010` | `` | t2:40 | Moderately increase performance at Kokura Racecourse. |
| 200123 | Kokura Racecourse × | 1 | 40 | -129 | 0 | 20012 | `track_id==10010` | `` | t2:-40 | Moderately decrease performance at Kokura Racecourse. |
| 200131 | Standard Distance ◎ | 1 | 110 | 174 | 0 | 20013 | `is_basis_distance==1` | `` | t2:60 | Increase performance over standard distances (multiples of 400m). |
| 200132 | Standard Distance ○ | 1 | 90 | 129 | 0 | 20013 | `is_basis_distance==1` | `` | t2:40 | Moderately increase performance over standard distances (multiples of 400m). |
| 200133 | Standard Distance × | 1 | 50 | -129 | 0 | 20013 | `is_basis_distance==1` | `` | t2:-40 | Moderately decrease performance over standard distances (multiples of 400m). |
| 200141 | Non-Standard Distance ◎ | 1 | 110 | 174 | 0 | 20014 | `is_basis_distance==0` | `` | t2:60 | Increase performance over non-standard distances (non-multiples of 400m). |
| 200142 | Non-Standard Distance ○ | 1 | 90 | 129 | 0 | 20014 | `is_basis_distance==0` | `` | t2:40 | Moderately increase performance over non-standard distances (non-multiples of 400m). |
| 200143 | Non-Standard Distance × | 1 | 50 | -129 | 0 | 20014 | `is_basis_distance==0` | `` | t2:-40 | Moderately decrease performance over non-standard distances (non-multiples of 400m). |
| 200151 | Firm Conditions ◎ | 1 | 110 | 174 | 0 | 20015 | `ground_condition==1` | `` | t3:60 | Increase performance on firm ground. |
| 200152 | Firm Conditions ○ | 1 | 90 | 129 | 0 | 20015 | `ground_condition==1` | `` | t3:40 | Moderately increase performance on firm ground. |
| 200153 | Firm Conditions × | 1 | 50 | -129 | 0 | 20015 | `ground_condition==1` | `` | t3:-40 | Moderately decrease performance on firm ground. |
| 200161 | Wet Conditions ◎ | 1 | 110 | 174 | 0 | 20016 | `ground_condition==2@ground_condition==3@ground_condition==4` | `` | t3:60 | Increase performance on good, soft, and heavy ground. |
| 200162 | Wet Conditions ○ | 1 | 90 | 129 | 0 | 20016 | `ground_condition==2@ground_condition==3@ground_condition==4` | `` | t3:40 | Moderately increase performance on good, soft, and heavy ground. |
| 200163 | Wet Conditions × | 1 | 50 | -129 | 0 | 20016 | `ground_condition==2@ground_condition==3@ground_condition==4` | `` | t3:-40 | Moderately decrease performance on good, soft, and heavy ground. |
| 200171 | Spring Runner ◎ | 1 | 110 | 174 | 0 | 20017 | `season==1@season==5` | `` | t1:60 | Increase performance in spring. |
| 200172 | Spring Runner ○ | 1 | 90 | 129 | 0 | 20017 | `season==1@season==5` | `` | t1:40 | Moderately increase performance in spring. |
| 200173 | Spring Runner × | 1 | 50 | -129 | 0 | 20017 | `season==1@season==5` | `` | t1:-40 | Moderately decrease performance in spring. |
| 200181 | Summer Runner ◎ | 1 | 110 | 174 | 0 | 20018 | `season==2` | `` | t1:60 | Increase performance in summer. |
| 200182 | Summer Runner ○ | 1 | 90 | 129 | 0 | 20018 | `season==2` | `` | t1:40 | Moderately increase performance in summer. |
| 200183 | Summer Runner × | 1 | 50 | -129 | 0 | 20018 | `season==2` | `` | t1:-40 | Moderately decrease performance in summer. |
| 200191 | Fall Runner ◎ | 1 | 110 | 174 | 0 | 20019 | `season==3` | `` | t1:60 | Increase performance in fall. |
| 200192 | Fall Runner ○ | 1 | 90 | 129 | 0 | 20019 | `season==3` | `` | t1:40 | Moderately increase performance in fall. |
| 200193 | Fall Runner × | 1 | 50 | -129 | 0 | 20019 | `season==3` | `` | t1:-40 | Moderately decrease performance in fall. |
| 200201 | Winter Runner ◎ | 1 | 110 | 174 | 0 | 20020 | `season==4` | `` | t1:60 | Increase performance in winter. |
| 200202 | Winter Runner ○ | 1 | 90 | 129 | 0 | 20020 | `season==4` | `` | t1:40 | Moderately increase performance in winter. |
| 200203 | Winter Runner × | 1 | 50 | -129 | 0 | 20020 | `season==4` | `` | t1:-40 | Moderately decrease performance in winter. |
| 200211 | Sunny Days ◎ | 1 | 110 | 174 | 0 | 20021 | `weather==1` | `` | t4:60 | Increase performance in sunny weather. |
| 200212 | Sunny Days ○ | 1 | 90 | 129 | 0 | 20021 | `weather==1` | `` | t4:40 | Moderately increase performance in sunny weather. |
| 200221 | Cloudy Days ◎ | 1 | 110 | 174 | 0 | 20022 | `weather==2` | `` | t4:60 | Increase performance in cloudy weather. |
| 200222 | Cloudy Days ○ | 1 | 90 | 129 | 0 | 20022 | `weather==2` | `` | t4:40 | Moderately increase performance in cloudy weather. |
| 200231 | Rainy Days ◎ | 1 | 110 | 174 | 0 | 20023 | `weather==3` | `` | t4:60 | Increase performance in rainy weather. |
| 200232 | Rainy Days ○ | 1 | 90 | 129 | 0 | 20023 | `weather==3` | `` | t4:40 | Moderately increase performance in rainy weather. |
| 200233 | Rainy Days × | 1 | 50 | -129 | 0 | 20023 | `weather==3` | `` | t4:-40 | Moderately decrease performance in rainy weather. |
| 200241 | Snowy Days ◎ | 1 | 110 | 174 | 0 | 20024 | `weather==4` | `` | t4:60 | Increase performance in snowy weather. |
| 200242 | Snowy Days ○ | 1 | 90 | 129 | 0 | 20024 | `weather==4` | `` | t4:40 | Moderately increase performance in snowy weather. |
| 200251 | Inner Post Proficiency ◎ | 1 | 110 | 174 | 0 | 20025 | `post_number<=3` | `` | t5:60 | Increase performance in brackets 1�3. |
| 200252 | Inner Post Proficiency ○ | 1 | 90 | 129 | 0 | 20025 | `post_number<=3` | `` | t5:40 | Moderately increase performance in brackets 1�3. |
| 200253 | Inner Post Averseness | 1 | 50 | -129 | 0 | 20025 | `post_number<=3` | `` | t5:-40 | Moderately decrease performance in brackets 1�3. |
| 200261 | Outer Post Proficiency ◎ | 1 | 110 | 174 | 0 | 20026 | `post_number>=6` | `` | t1:60 | Increase performance in brackets 6�8. |
| 200262 | Outer Post Proficiency ○ | 1 | 90 | 129 | 0 | 20026 | `post_number>=6` | `` | t1:40 | Moderately increase performance in brackets 6�8. |
| 200263 | Outer Post Averseness | 1 | 50 | -129 | 0 | 20026 | `post_number>=6` | `` | t1:-40 | Moderately decrease performance in brackets 6�8. |
| 200271 | Maverick ◎ | 1 | 110 | 174 | 0 | 20027 | `running_style_count_same<=1` | `` | t1:80 | Greatly increase performance when no other runners are using the same strategy. |
| 200272 | Maverick ○ | 1 | 90 | 129 | 0 | 20027 | `running_style_count_same<=1` | `` | t1:60 | Increase performance when no other runners are using the same strategy. |
| 200281 | Competitive Spirit ◎ | 1 | 110 | 174 | 0 | 20028 | `running_style_count_same_rate>=40` | `` | t3:60 | Increase performance when many other runners are using the same strategy. |
| 200282 | Competitive Spirit ○ | 1 | 90 | 129 | 0 | 20028 | `running_style_count_same_rate>=40` | `` | t3:40 | Moderately increase performance when many other runners are using the same strategy. |
| 200283 | Wallflower | 1 | 50 | -129 | 0 | 20028 | `running_style_count_same_rate>=40` | `` | t3:-40 | Moderately decrease performance when many other runners are using the same strategy. |
| 200291 | Target in Sight ◎ | 1 | 110 | 174 | 0 | 20029 | `running_style_equal_popularity_one==1` | `` | t4:60 | Increase performance when the favorite is using the same strategy. |
| 200292 | Target in Sight ○ | 1 | 90 | 129 | 0 | 20029 | `running_style_equal_popularity_one==1` | `` | t4:40 | Moderately increase performance when the favorite is using the same strategy. |
| 200301 | Long Shot ◎ | 1 | 110 | 174 | 0 | 20030 | `popularity>=4` | `` | t1:60 | Increase performance when 4th favorite or below. |
| 200302 | Long Shot ○ | 1 | 90 | 129 | 0 | 20030 | `popularity>=4` | `` | t1:40 | Moderately increase performance when 4th favorite or below. |
| 200311 | G1 Averseness | 1 | 50 | -129 | 0 | 20031 | `grade==100` | `` | t1:-40 | Moderately decrease performance in G1 or otherwise important races. |
| 200321 | Paddock Fright | 1 | 50 | -129 | 0 | 20032 | `popularity==1` | `` | t2:-40 | Moderately decrease performance when the favorite. |
| 200332 | Corner Adept ○ | 1 | 180 | 217 | 1 | 20033 | `all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner with skilled turning. |
| 200333 | Corner Adept × | 1 | 100 | -262 | 1 | 20033 | `all_corner_random==1` | `` | t21:-0.2 | Moderately decrease velocity on a corner with clumsy turning. |
| 200342 | Corner Acceleration ○ | 1 | 180 | 217 | 1 | 20034 | `all_corner_random==1` | `` | t31:0.2 | Slightly increase acceleration on a corner with masterful turning. |
| 200343 | Corner Acceleration × | 1 | 100 | -262 | 1 | 20034 | `all_corner_random==1` | `` | t31:-0.2 | Moderately decrease acceleration on a corner with awkward turning. |
| 200352 | Corner Recovery ○ | 1 | 170 | 217 | 1 | 20035 | `corner_random==1@corner_random==2@corner_random==3@corner_random==4` | `` | t9:0.015 | Slightly recover endurance on a corner with efficient turning. |
| 200353 | Corner Recovery × | 1 | 100 | -262 | 1 | 20035 | `corner_random==1@corner_random==2@corner_random==3@corner_random==4` | `` | t9:-0.02 | Moderately lose endurance on a corner with inefficient turning. |
| 200362 | Straightaway Adept | 1 | 170 | 217 | 1 | 20036 | `straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. |
| 200372 | Straightaway Acceleration | 1 | 170 | 217 | 1 | 20037 | `straight_random==1` | `` | t31:0.2 | Slightly increase acceleration on a straight. |
| 200382 | Straightaway Recovery | 1 | 170 | 217 | 1 | 20038 | `phase==1&corner==0` | `` | t9:0.015 | Slightly recover endurance on a mid-race straight. |
| 200391 | Ramp Revulsion | 1 | 100 | -262 | 1 | 20039 | `up_slope_random==1` | `` | t9:-0.02 | Moderately increase fatigue on an uphill. |
| 200401 | Packphobia | 1 | 100 | -262 | 1 | 20040 | `accumulatetime>=2&is_surrounded==1` | `` | t9:-0.02 | Moderately lose endurance when surrounded. |
| 200411 | Defeatist | 1 | 100 | -262 | 1 | 20041 | `last_straight_random==1&distance_diff_rate>=75` | `` | t21:-0.2 | Moderately increase urge to give up when positioned around the very back on the final straight. |
| 200421 | Reckless | 1 | 100 | -262 | 1 | 20042 | `remain_distance==200&order==1&bashin_diff_behind>=1` | `` | t21:-0.2 | Moderately increase carelessness when in the lead with around 200m remaining. |
| 200432 | Focus | 1 | 140 | 129 | 1 | 20043 | `always==1` | `` | t10:0.9 | Slightly decrease time lost to slow starts. |
| 200433 | Gatekept | 1 | 70 | -174 | 1 | 20043 | `always==1` | `` | t10:1.5 | Moderately increase time lost to slow starts. |
| 200442 | Lay Low | 1 | 160 | 217 | 1 | 20044 | `phase<=1&accumulatetime>=5&blocked_front_continuetime>=1` | `` | t9:0.015 t28:0.015 | When the way ahead is jammed early or mid-race, lay low to slightly recover endurance and slightly increase navigation. |
| 200452 | Prudent Positioning | 1 | 120 | 129 | 1 | 20045 | `phase_random==0` | `` | t28:0.035 | Increase navigation early-race. |
| 200462 | Ramp Up | 1 | 170 | 217 | 1 | 20046 | `phase==1&change_order_onetime<0` | `` | t27:0.15 | Slightly increase velocity when passing another runner mid-race. |
| 200472 | Pace Strategy | 1 | 170 | 217 | 1 | 20047 | `phase==1&change_order_onetime>0` | `` | t9:0.015 | Slightly recover endurance when passed by another runner mid-race. |
| 200482 | Calm in a Crowd | 1 | 170 | 217 | 1 | 20048 | `phase==1&is_surrounded==1` | `` | t9:0.015 | Slightly recover endurance when surrounded mid-race. |
| 200492 | Nimble Navigator | 1 | 150 | 174 | 1 | 20049 | `infront_near_lane_time>=1&is_lastspurt==1&hp_per>=1` | `` | t31:0.2 t28:0.005 | Slightly increase maneuverability when the way ahead is blocked in the last spurt. |
| 200502 | Go with the Flow | 1 | 120 | 129 | 1 | 20050 | `phase_random==2` | `` | t28:0.025 | Moderately increase navigation late-race. |
| 200512 | Homestretch Haste | 1 | 170 | 217 | 1 | 20051 | `is_lastspurt==1&phase_firsthalf_random==3` | `` | t27:0.15 | Slightly increase velocity in the last spurt. |
| 200521 | Running Idle | 1 | 100 | -262 | 1 | 20052 | `accumulatetime>=2&order==1&bashin_diff_behind>=1` | `` | t9:-0.02 | Moderately increase fatigue when in the lead by too large of a margin. |
| 200532 | Early Lead | 1 | 120 | 217 | 1 | 20053 | `running_style==1&phase==0` | `` | t31:0.2 | Slightly increase ability to go to the front early-race. (Front Runner) |
| 200542 | Fast-Paced | 1 | 180 | 217 | 1 | 20054 | `running_style==1&phase_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase ability to go to the front mid-race. (Front Runner) |
| 200552 | Final Push | 1 | 180 | 217 | 1 | 20055 | `running_style==1&is_finalcorner_random==1&order==1` | `` | t31:0.2 | Slightly increase ability to keep the lead on the final corner. (Front Runner) |
| 200562 | Stamina to Spare | 1 | 180 | 217 | 1 | 20056 | `running_style==2&phase_laterhalf_random==0&order_rate<=50` | `` | t9:0.015 | Slightly decrease fatigue upon approaching mid-race. (Pace Chaser) |
| 200572 | Preferred Position | 1 | 180 | 217 | 1 | 20057 | `running_style==2&phase_random==1&order_rate<=50` | `` | t9:0.015 | Slightly decrease fatigue mid-race. (Pace Chaser) |
| 200582 | Prepared to Pass | 1 | 180 | 217 | 1 | 20058 | `running_style==2&is_finalcorner_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase ability to break out of the pack on the final corner. (Pace Chaser) |
| 200592 | Position Pilfer | 1 | 180 | 217 | 1 | 20059 | `running_style==3&phase_random==1&order_rate>=40` | `` | t27:0.15 | Slightly increase velocity when positioned midpack or further back mid-race. (Late Surger) |
| 200602 | Slick Surge | 1 | 180 | 217 | 1 | 20060 | `running_style==3&phase_firsthalf_random==2&order_rate>=40` | `` | t31:0.2 | Slightly increase acceleration when positioned midpack or further back in the early part of late-race. (Late Surger) |
| 200612 | Outer Swell | 1 | 180 | 217 | 1 | 20061 | `running_style==3&is_finalcorner==1&corner!=0&is_behind_in==1&change_order_onetime<0` | `` | t27:0.15 | Slightly increase velocity when passing another runner on the outside on the final corner. (Late Surger) |
| 200622 | Standing By | 1 | 180 | 217 | 1 | 20062 | `running_style==4&phase_random==1&distance_diff_rate>=75` | `` | t9:0.015 | Slightly decrease fatigue mid-race. (End Closer) |
| 200632 | Masterful Gambit | 1 | 180 | 217 | 1 | 20063 | `running_style==4&phase_firsthalf_random==3&is_lastspurt==1` | `phase==2&distance_diff_rate>=50` | t27:0.15 | Slightly increase velocity during the last spurt when positioned toward the back late-race. (End Closer) |
| 200642 | Straightaway Spurt | 1 | 180 | 217 | 1 | 20064 | `running_style==4&is_lastspurt==1&corner==0` | `` | t31:0.2 | Slightly increase acceleration on a straight in the last spurt. (End Closer) |
| 200652 | Sprinting Gear | 1 | 160 | 217 | 1 | 20065 | `distance_type==1&phase_random==2` | `` | t31:0.2 | Slightly increase acceleration late-race. (Sprint) |
| 200662 | Wait-and-See | 1 | 160 | 217 | 1 | 20066 | `distance_type==1&phase_random==1&order_rate>50` | `` | t9:0.015 t31:0.1 | Slightly decrease fatigue and very slightly increase acceleration when positioned toward the back mid-race. (Sprint) |
| 200672 | Gap Closer | 1 | 160 | 217 | 1 | 20067 | `distance_type==1&phase_random==2&order_rate>50` | `` | t27:0.15 t31:0.05 | Slightly increase spurting ability when positioned toward the back late-race. (Sprint) |
| 200682 | Productive Plan | 1 | 160 | 217 | 1 | 20068 | `distance_type==2&phase_laterhalf_random==0&order_rate<=50` | `` | t27:0.15 | Slightly widen the margin when positioned toward the front upon approaching mid-race. (Mile) |
| 200692 | Watchful Eye | 1 | 160 | 217 | 1 | 20069 | `distance_type==2&phase_laterhalf_random==0&order_rate>50` | `` | t9:0.015 t21:-0.05 | Slightly decrease fatigue, then very slightly decrease velocity of runners ahead when positioned toward the back upon approaching mid-race. (Mile) |
| 200702 | Updrafters | 1 | 160 | 217 | 1 | 20070 | `distance_type==2&phase_random==2&order_rate>50` | `` | t31:0.2 | Slightly increase passing ability when positioned toward the back late-race. (Mile) |
| 200712 | Rosy Outlook | 1 | 160 | 217 | 1 | 20071 | `distance_type==3&phase_random==1&order<=3` | `` | t9:0.015 | Slightly decrease fatigue when positioned toward the front mid-race. (Medium) |
| 200722 | Up-Tempo | 1 | 160 | 217 | 1 | 20072 | `distance_type==3&phase_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase positioning ability when positioned toward the front mid-race. (Medium) |
| 200732 | Steadfast | 1 | 160 | 217 | 1 | 20073 | `distance_type==3&is_finalcorner==1&overtake_target_time>=2` | `` | t27:0.15 t31:0.05 | Slightly increase velocity and very minimally increase acceleration when pressured on the final corner or later. (Medium) |
| 200742 | Deep Breaths | 1 | 160 | 217 | 1 | 20074 | `distance_type==4&phase_random==1` | `` | t9:0.015 | Take a breather and slightly decrease fatigue mid-race. (Long) |
| 200752 | Inside Scoop | 1 | 160 | 217 | 1 | 20075 | `distance_type==4&is_finalcorner==1&corner!=0&lane_type==0` | `` | t27:0.15 | Slightly increase velocity when near the inner rail on the final corner. (Long) |
| 200762 | Extra Tank | 1 | 160 | 217 | 1 | 20076 | `distance_type==4&hp_per<=30` | `` | t9:0.015 | Slightly regain the energy to run when close to exhausting strength. (Long) |
| 200771 | Trick (Front) | 1 | 140 | 217 | 1 | 20077 | `phase==1&order_rate<=50&temptation_opponent_count_behind>=1` | `` | t9:-0.01 | Slightly increase fatigue for rushed runners behind when positioned toward the front mid-race. |
| 200781 | Trick (Rear) | 1 | 140 | 217 | 1 | 20078 | `phase==1&order_rate>50&temptation_opponent_count_infront>=1` | `` | t9:-0.01 | Slightly increase fatigue for rushed runners ahead when positioned toward the back mid-race. |
| 200791 | Frenzied Front Runners | 1 | 130 | 174 | 1 | 20079 | `running_style_temptation_opponent_count_nige>=1&is_temptation==0` | `` | t13:5 | Increase time needed for front runners to calm down when they become rushed. |
| 200801 | Frenzied Pace Chasers | 1 | 130 | 174 | 1 | 20080 | `running_style_temptation_opponent_count_senko>=1&is_temptation==0` | `` | t13:5 | Increase time needed for pace chasers to calm down when they become rushed. |
| 200811 | Frenzied Late Surgers | 1 | 130 | 174 | 1 | 20081 | `running_style_temptation_opponent_count_sashi>=1&is_temptation==0` | `` | t13:5 | Increase time needed for late surgers to calm down when they become rushed. |
| 200821 | Frenzied End Closers | 1 | 130 | 174 | 1 | 20082 | `running_style_temptation_opponent_count_oikomi>=1&is_temptation==0` | `` | t13:5 | Increase time needed for end closers to calm down when they become rushed. |
| 200831 | Subdued Front Runners | 1 | 130 | 217 | 1 | 20083 | `running_style_count_nige_otherself>=1&phase_random==0&accumulatetime>=5` | `` | t9:-0.01 | Slightly increase fatigue for front runners early-race. |
| 200841 | Flustered Front Runners | 1 | 130 | 217 | 1 | 20084 | `running_style_count_nige_otherself>=1&phase_random==1` | `` | t9:-0.01 | Slightly increase fatigue for front runners mid-race. |
| 200851 | Hesitant Front Runners | 1 | 130 | 217 | 1 | 20085 | `running_style_count_nige_otherself>=1&phase_random==2` | `` | t21:-0.15 | Slightly decrease velocity of front runners late-race. |
| 200861 | Subdued Pace Chasers | 1 | 130 | 217 | 1 | 20086 | `running_style_count_senko_otherself>=1&phase_random==0&accumulatetime>=5` | `` | t9:-0.01 | Slightly increase fatigue for pace chasers early-race. |
| 200871 | Flustered Pace Chasers | 1 | 130 | 217 | 1 | 20087 | `running_style_count_senko_otherself>=1&phase_random==1` | `` | t9:-0.01 | Slightly increase fatigue for pace chasers mid-race. |
| 200881 | Hesitant Pace Chasers | 1 | 130 | 217 | 1 | 20088 | `running_style_count_senko_otherself>=1&phase_random==2` | `` | t21:-0.15 | Slightly decrease velocity of pace chasers late-race. |
| 200891 | Subdued Late Surgers | 1 | 130 | 217 | 1 | 20089 | `running_style_count_sashi_otherself>=1&phase_random==0&accumulatetime>=5` | `` | t9:-0.01 | Slightly increase fatigue for late surgers early-race. |
| 200901 | Flustered Late Surgers | 1 | 130 | 217 | 1 | 20090 | `running_style_count_sashi_otherself>=1&phase_random==1` | `` | t9:-0.01 | Slightly increase fatigue for late surgers mid-race. |
| 200911 | Hesitant Late Surgers | 1 | 130 | 217 | 1 | 20091 | `running_style_count_sashi_otherself>=1&phase_random==2` | `` | t21:-0.15 | Slightly decrease velocity of late surgers late-race. |
| 200921 | Subdued End Closers | 1 | 130 | 217 | 1 | 20092 | `running_style_count_oikomi_otherself>=1&phase_random==0&accumulatetime>=5` | `` | t9:-0.01 | Slightly increase fatigue for end closers early-race. |
| 200931 | Flustered End Closers | 1 | 130 | 217 | 1 | 20093 | `running_style_count_oikomi_otherself>=1&phase_random==1` | `` | t9:-0.01 | Slightly increase fatigue for end closers mid-race. |
| 200941 | Hesitant End Closers | 1 | 130 | 217 | 1 | 20094 | `running_style_count_oikomi_otherself>=1&phase_random==2` | `` | t21:-0.15 | Slightly decrease velocity of end closers late-race. |
| 200951 | Oi Racecourse ◎ | 1 | 110 | 174 | 0 | 20095 | `track_id==10101` | `` | t2:60 | Increase performance at Oi Racecourse. |
| 200952 | Oi Racecourse ○ | 1 | 90 | 129 | 0 | 20095 | `track_id==10101` | `` | t2:40 | Moderately increase performance at Oi Racecourse. |
| 200953 | Oi Racecourse × | 1 | 50 | -129 | 0 | 20095 | `track_id==10101` | `` | t2:-40 | Moderately decrease performance at Oi Racecourse. |
| 200961 | Sprint Straightaways ◎ | 1 | 110 | 262 | 1 | 20096 | `distance_type==1&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Sprint) |
| 200962 | Sprint Straightaways ○ | 1 | 100 | 217 | 1 | 20096 | `distance_type==1&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Sprint) |
| 200971 | Sprint Corners ◎ | 1 | 110 | 262 | 1 | 20097 | `distance_type==1&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Sprint) |
| 200972 | Sprint Corners ○ | 1 | 100 | 217 | 1 | 20097 | `distance_type==1&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Sprint) |
| 200982 | Huge Lead | 1 | 170 | 262 | 1 | 20098 | `distance_type==1&phase==1&bashin_diff_behind>=3&order==1` | `` | t27:0.15 | Slightly increase ability to maintain the lead when leading by a large margin mid-race. (Sprint) |
| 200992 | Countermeasure | 1 | 160 | 217 | 1 | 20099 | `distance_type==1&phase_laterhalf_random==1&order>=2&order_rate<=50` | `` | t31:0.2 | Slightly increase passing ability when positioned toward the front upon approaching late-race. (Sprint) |
| 201002 | Meticulous Measures | 1 | 140 | 174 | 1 | 20100 | `distance_type==1&phase_random==1` | `` | t28:0.025 t31:0.2 | Moderately prepare to make for the finish line for a medium duration mid-race. (Sprint) |
| 201012 | Intimidate | 1 | 170 | 262 | 1 | 20101 | `distance_type==1&phase_random==0&order_rate<=50&accumulatetime>=5` | `` | t21:-0.2 | Moderately intimidate runners behind when positioned toward the front early-race. (Sprint) |
| 201022 | Stop Right There! | 1 | 170 | 262 | 1 | 20102 | `distance_type==1&phase_random==0&order_rate>50&accumulatetime>=5` | `` | t9:-0.01 t31:-0.05 | Slightly cause panic in and very slightly dull movement for runners ahead when positioned toward the back early-race. (Sprint) |
| 201031 | Mile Straightaways ◎ | 1 | 110 | 262 | 1 | 20103 | `distance_type==2&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Mile) |
| 201032 | Mile Straightaways ○ | 1 | 100 | 217 | 1 | 20103 | `distance_type==2&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Mile) |
| 201041 | Mile Corners ◎ | 1 | 110 | 262 | 1 | 20104 | `distance_type==2&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Mile) |
| 201042 | Mile Corners ○ | 1 | 100 | 217 | 1 | 20104 | `distance_type==2&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Mile) |
| 201052 | Shifting Gears | 1 | 160 | 217 | 1 | 20105 | `distance_type==2&phase_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase passing ability when positioned toward the front mid-race. (Mile) |
| 201062 | Acceleration | 1 | 160 | 217 | 1 | 20106 | `distance_type==2&distance_rate>=50&change_order_onetime<0` | `` | t31:0.2 | Slightly increase acceleration when passing another runner in the second half of the race. (Mile) |
| 201072 | Unyielding Spirit | 1 | 120 | 217 | 1 | 20107 | `distance_type==2&is_overtake==1&accumulatetime>=5` | `` | t27:0.15 | Slightly increase passing ability. (Mile) |
| 201082 | Speed Eater | 1 | 160 | 217 | 1 | 20108 | `distance_type==2&phase_random==1&order<=3` | `` | t21:-0.15 t27:0.15 | Slightly steal velocity from runners behind when positioned toward the front mid-race. (Mile) |
| 201092 | Opening Gambit | 1 | 160 | 217 | 1 | 20109 | `distance_type==2&phase_random==0&order_rate>50&accumulatetime>=3` | `` | t31:-0.1 | Slightly dull movement for runners ahead when positioned toward the back early-race. (Mile) |
| 201101 | Medium Straightaways ◎ | 1 | 110 | 262 | 1 | 20110 | `distance_type==3&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Medium) |
| 201102 | Medium Straightaways ○ | 1 | 100 | 217 | 1 | 20110 | `distance_type==3&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Medium) |
| 201111 | Medium Corners ◎ | 1 | 110 | 262 | 1 | 20111 | `distance_type==3&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Medium) |
| 201112 | Medium Corners ○ | 1 | 100 | 217 | 1 | 20111 | `distance_type==3&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Medium) |
| 201122 | Hawkeye | 1 | 110 | 129 | 1 | 20112 | `distance_type==3&phase_random==0` | `` | t8:10 | Moderately widen field of view with heightened observation early-race. (Medium) |
| 201132 | Thunderbolt Step | 1 | 140 | 174 | 1 | 20113 | `distance_type==3&phase_random==1` | `` | t28:0.025 t31:0.2 | Moderately avoid becoming surrounded for a medium duration mid-race. (Medium) |
| 201142 | Soft Step | 1 | 160 | 217 | 1 | 20114 | `distance_type==3&is_move_lane==1&accumulatetime>=10@distance_type==3&is_move_lane==2&accumulatetime>=10` | `` | t9:0.015 | Slightly decrease fatigue when moving sideways. (Medium) |
| 201152 | Tether | 1 | 160 | 217 | 1 | 20115 | `distance_type==3&phase_random==2&order_rate>50` | `` | t21:-0.15 | Slightly decrease velocity of runners ahead when positioned toward the back late-race. (Medium) |
| 201162 | Murmur | 1 | 160 | 217 | 1 | 20116 | `distance_type==3&phase==1&blocked_front_continuetime>=1` | `` | t9:-0.01 | Slightly disturb runners directly ahead mid-race. (Medium) |
| 201171 | Long Straightaways ◎ | 1 | 110 | 262 | 1 | 20117 | `distance_type==4&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Long) |
| 201172 | Long Straightaways ○ | 1 | 100 | 217 | 1 | 20117 | `distance_type==4&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Long) |
| 201181 | Long Corners ◎ | 1 | 110 | 262 | 1 | 20118 | `distance_type==4&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Long) |
| 201182 | Long Corners ○ | 1 | 100 | 217 | 1 | 20118 | `distance_type==4&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Long) |
| 201192 | Keeping the Lead | 1 | 160 | 217 | 1 | 20119 | `distance_type==4&phase_random==1&bashin_diff_behind>=1&order==1` | `` | t27:0.15 | Slightly increase ability to maintain the lead when leading by a fair margin mid-race. (Long) |
| 201202 | Passing Pro | 1 | 160 | 217 | 1 | 20120 | `distance_type==4&is_overtake==1&accumulatetime>=5` | `` | t9:0.015 | Slightly decrease fatigue when determined to pass another runner. (Long) |
| 201212 | Pressure | 1 | 160 | 217 | 1 | 20121 | `distance_type==4&phase==2&change_order_onetime<0` | `` | t27:0.15 t31:0.05 | Slightly increase velocity and very minimally increase acceleration after passing another runner late-race. (Long) |
| 201222 | Stamina Eater | 1 | 160 | 217 | 1 | 20122 | `distance_type==4&phase_random==1&order>=5` | `` | t9:-0.005 t9:0.015 | Very slightly steal endurance from runners ahead when positioned toward the back mid-race. (Long) |
| 201232 | Smoke Screen | 1 | 110 | 129 | 1 | 20123 | `distance_type==4&phase_random==2` | `` | t8:-5 | Moderately narrow the field of view for runners ahead late-race. (Long) |
| 201241 | Front Runner Straightaways ◎ | 1 | 140 | 262 | 1 | 20124 | `running_style==1&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Front Runner) |
| 201242 | Front Runner Straightaways ○ | 1 | 130 | 217 | 1 | 20124 | `running_style==1&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Front Runner) |
| 201251 | Front Runner Corners ◎ | 1 | 140 | 262 | 1 | 20125 | `running_style==1&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Front Runner) |
| 201252 | Front Runner Corners ○ | 1 | 130 | 217 | 1 | 20125 | `running_style==1&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Front Runner) |
| 201262 | Dodging Danger | 1 | 110 | 129 | 1 | 20126 | `running_style==1&phase==0&blocked_front_continuetime>=1@running_style==1&phase==0&blocked_side_continuetime>=1` | `` | t28:0.025 t35:0.5 | Moderately avoid becoming surrounded early-race. (Front Runner) |
| 201272 | Leader's Pride | 1 | 180 | 217 | 1 | 20127 | `running_style==1&phase<=1&change_order_onetime>0&accumulatetime>=5@running_style==1&phase<=1&blocked_side_continuetime>=2&accumulatetime>=5` | `` | t27:0.15 | Slightly increase ability to pass or challenge another runner early-race or mid-race. (Front Runner) |
| 201282 | Moxie | 1 | 180 | 217 | 1 | 20128 | `running_style==1&slope==1&accumulatetime>=10` | `` | t9:0.015 | Slightly reduce fatigue on an uphill. (Front Runner) |
| 201292 | Second Wind | 1 | 180 | 217 | 1 | 20129 | `running_style==1&phase_random==2` | `` | t31:0.2 t9:-0.02 | Moderately expend endurance to slightly increase acceleration late-race. (Front Runner) |
| 201302 | Restart | 1 | 130 | 217 | 1 | 20130 | `running_style==1&phase_random==0&order>=2&accumulatetime>=5` | `` | t31:-0.1 | Slightly dull movement for runners ahead when not in the lead early-race. (Front Runner) |
| 201311 | Pace Chaser Straightaways ◎ | 1 | 140 | 262 | 1 | 20131 | `running_style==2&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Pace Chaser) |
| 201312 | Pace Chaser Straightaways ○ | 1 | 130 | 217 | 1 | 20131 | `running_style==2&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Pace Chaser) |
| 201321 | Pace Chaser Corners ◎ | 1 | 140 | 262 | 1 | 20132 | `running_style==2&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Pace Chaser) |
| 201322 | Pace Chaser Corners ○ | 1 | 130 | 217 | 1 | 20132 | `running_style==2&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Pace Chaser) |
| 201332 | Shrewd Step | 1 | 120 | 217 | 1 | 20133 | `running_style==2&is_move_lane==1@running_style==2&is_move_lane==2` | `` | t31:0.2 | Slightly increase ability to navigate smoothly. (Pace Chaser) |
| 201342 | Straight Descent | 1 | 120 | 217 | 1 | 20134 | `running_style==2&down_slope_random==1` | `` | t31:0.2 | Slightly improve running on a downhill. (Pace Chaser) |
| 201352 | Hydrate | 1 | 180 | 217 | 1 | 20135 | `running_style==2&phase_random==1` | `` | t9:0.015 | Slightly recover endurance mid-race. (Pace Chaser) |
| 201362 | Tactical Tweak | 1 | 120 | 217 | 1 | 20136 | `running_style==2&phase_random==1&order_rate>40` | `` | t31:0.2 | Slightly increase acceleration when positioned toward the back mid-race. (Pace Chaser) |
| 201372 | Disorient | 1 | 110 | 85 | 1 | 20137 | `running_style==2&phase_random==2&order_rate<=50` | `` | t8:-3 | Slightly narrow the field of view for runners behind when positioned toward the front late-race. (Pace Chaser) |
| 201381 | Late Surger Straightaways ◎ | 1 | 140 | 262 | 1 | 20138 | `running_style==3&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (Late Surger) |
| 201382 | Late Surger Straightaways ○ | 1 | 130 | 217 | 1 | 20138 | `running_style==3&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (Late Surger) |
| 201391 | Late Surger Corners ◎ | 1 | 140 | 262 | 1 | 20139 | `running_style==3&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (Late Surger) |
| 201392 | Late Surger Corners ○ | 1 | 130 | 217 | 1 | 20139 | `running_style==3&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (Late Surger) |
| 201402 | Fighter | 1 | 120 | 217 | 1 | 20140 | `running_style==3&is_overtake==1&accumulatetime>=5` | `` | t31:0.2 | Slightly increase acceleration for a medium duration when trying to pass another runner. (Late Surger) |
| 201412 | 1,500,000 CC | 1 | 120 | 217 | 1 | 20141 | `running_style==3&up_slope_random==1` | `` | t27:0.15 | Slightly increase velocity on an uphill. (Late Surger) |
| 201422 | A Small Breather | 1 | 180 | 217 | 1 | 20142 | `running_style==3&phase_random==1&order_rate>=40` | `` | t9:0.015 | Slightly recover endurance when positioned midpack or further back mid-race. (Late Surger) |
| 201432 | Studious | 1 | 120 | 85 | 1 | 20143 | `running_style==3&phase_random==1` | `` | t8:5 | Slightly widen field of view with heightened observation mid-race. (Late Surger) |
| 201442 | Sharp Gaze | 1 | 180 | 217 | 1 | 20144 | `running_style==3&phase_random==2&order_rate>50` | `` | t9:-0.01 | Slightly startle other runners late-race. (Late Surger) |
| 201451 | End Closer Straightaways ◎ | 1 | 140 | 262 | 1 | 20145 | `running_style==4&straight_random==1` | `` | t27:0.25 | Moderately increase velocity on a straight. (End Closer) |
| 201452 | End Closer Straightaways ○ | 1 | 130 | 217 | 1 | 20145 | `running_style==4&straight_random==1` | `` | t27:0.15 | Slightly increase velocity on a straight. (End Closer) |
| 201461 | End Closer Corners ◎ | 1 | 140 | 262 | 1 | 20146 | `running_style==4&all_corner_random==1` | `` | t27:0.25 | Moderately increase velocity on a corner. (End Closer) |
| 201462 | End Closer Corners ○ | 1 | 130 | 217 | 1 | 20146 | `running_style==4&all_corner_random==1` | `` | t27:0.15 | Slightly increase velocity on a corner. (End Closer) |
| 201472 | I Can See Right Through You | 1 | 110 | 85 | 1 | 20147 | `running_style==4&is_move_lane==1@running_style==4&is_move_lane==2` | `` | t8:5 | Slightly widen field of view with situational awareness when moving sideways. (End Closer) |
| 201482 | After-School Stroll | 1 | 170 | 217 | 1 | 20148 | `running_style==4&slope==2&accumulatetime>=10` | `` | t9:0.015 | Slightly reduce fatigue on a downhill. (End Closer) |
| 201492 | Levelheaded | 1 | 180 | 217 | 1 | 20149 | `running_style==4&infront_near_lane_time>=1&accumulatetime>=10` | `` | t9:0.015 | Relax and slightly recover endurance when following directly behind a runner. (End Closer) |
| 201502 | Strategist | 1 | 110 | 85 | 1 | 20150 | `running_style==4&phase_random==2&order_rate>50` | `` | t8:5 | Slightly widen field of view when positioned toward the back late-race. (End Closer) |
| 201512 | Intense Gaze | 1 | 180 | 217 | 1 | 20151 | `running_style==4&phase_random==2&order>=2` | `` | t21:-0.15 | Slightly unnerve runners in focus late-race. (End Closer) |
| 201521 | Front Runner Savvy ◎ | 1 | 130 | 217 | 0 | 20152 | `running_style==1` | `` | t5:60 t8:10 | Increase ability to get into a good position. (Front Runner) |
| 201522 | Front Runner Savvy ○ | 1 | 110 | 174 | 0 | 20152 | `running_style==1` | `` | t5:40 t8:5 | Moderately increase ability to get into a good position. (Front Runner) |
| 201531 | Pace Chaser Savvy ◎ | 1 | 130 | 217 | 0 | 20153 | `running_style==2` | `` | t5:60 t8:10 | Increase ability to get into a good position. (Pace Chaser) |
| 201532 | Pace Chaser Savvy ○ | 1 | 110 | 174 | 0 | 20153 | `running_style==2` | `` | t5:40 t8:5 | Moderately increase ability to get into a good position. (Pace Chaser) |
| 201541 | Late Surger Savvy ◎ | 1 | 130 | 217 | 0 | 20154 | `running_style==3` | `` | t5:60 t8:10 | Increase ability to get into a good position. (Late Surger) |
| 201542 | Late Surger Savvy ○ | 1 | 110 | 174 | 0 | 20154 | `running_style==3` | `` | t5:40 t8:5 | Moderately increase ability to get into a good position. (Late Surger) |
| 201551 | End Closer Savvy ◎ | 1 | 130 | 217 | 0 | 20155 | `running_style==4` | `` | t5:60 t8:10 | Increase ability to get into a good position. (End Closer) |
| 201552 | End Closer Savvy ○ | 1 | 110 | 174 | 0 | 20155 | `running_style==4` | `` | t5:40 t8:5 | Moderately increase ability to get into a good position. (End Closer) |
| 201562 | Lucky Seven | 1 | 110 | 174 | 1 | 20156 | `random_lot==50&post_number==7` | `` | t1:40 t2:40 t3:40 | Moderately good things may happen when in bracket 7. |
| 201571 | Triple 7s | 1 | 160 | 217 | 1 | 20157 | `remain_distance<=778&remain_distance>=776` | `` | t9:0.015 | Slightly gain energy with 777m remaining. |
| 201581 | Highlander | 1 | 160 | 217 | 1 | 20158 | `up_slope_random==1` | `` | t31:0.2 | Slightly improve running on an uphill. |
| 201591 | Uma Stan | 1 | 160 | 217 | 1 | 20159 | `near_count>=3&accumulatetime>=5` | `` | t27:0.15 | Slightly increase velocity when close to many runners. |
| 201601 | Groundwork | 1 | 100 | 217 | 1 | 20160 | `activate_count_start>=3` | `` | t31:0.2 | Slightly increase acceleration after activating many skills early-race. |
| 201611 | Tail Held High | 1 | 100 | 217 | 1 | 20161 | `activate_count_middle>=3` | `` | t27:0.15 | Slightly increase velocity after activating many skills mid-race. |
| 201621 | Shake It Out | 1 | 100 | 217 | 1 | 20162 | `activate_count_end_after>=3` | `` | t9:0.015 | Slightly recover endurance after activating many skills late-race. |
| 201631 | Sympathy | 1 | 70 | 129 | 0 | 20163 | `same_skill_horse_count>=5` | `` | t1:40 | Moderately increase performance when many runners share a sympathetic heart. |
| 201641 | Lone Wolf | 1 | 70 | 129 | 0 | 20164 | `same_skill_horse_count==1` | `` | t1:40 | Moderately increase performance when no other runners have the heart of a lone wolf. |
| 201651 | Slipstream | 1 | 160 | 217 | 1 | 20165 | `infront_near_lane_time>=3&accumulatetime>=10` | `` | t27:0.15 | Slightly decrease wind resistance when following directly behind another runner. |
| 201661 | Playtime's Over! | 1 | 160 | 217 | 1 | 20166 | `behind_near_lane_time>=3&accumulatetime>=10` | `` | t27:0.15 | Slightly increase velocity when followed by another runner directly behind for a long time. |
| 201672 | Top Pick | 1 | 180 | 217 | 1 | 20167 | `ground_type==2&phase==1&blocked_side_continuetime>=2` | `` | t27:0.15 | Slightly increase velocity when engaged in a challenge mid-race. (Dirt) |
| 201682 | Forward, March! | 1 | 140 | 174 | 1 | 20168 | `ground_type==2&phase_random==2` | `` | t28:0.025 t31:0.2 | Moderately prepare to aim for the front late-race. (Dirt) |
| 201692 | Be Still | 1 | 180 | 217 | 1 | 20169 | `running_style==3&phase_laterhalf_random==0&order_rate>=40` | `` | t9:0.015 | Slightly recover endurance when positioned midpack or further back upon approaching mid-race. (Late Surger) |
| 201702 | All I've Got | 1 | 160 | 217 | 1 | 20170 | `distance_type==3&is_lastspurt==1&corner==0&order_rate>=20&order_rate<=60` | `` | t27:0.15 | Slightly increase velocity when well-positioned on a straight in the last spurt. (Medium) |
| 201801 | ♡ 3D Nail Art | 1 | 50 | -129 | 0 | 20180 | `ground_condition==1` | `` | t1:-40 | Moderately decrease performance on firm ground. |
| 201902 | Head-On | 1 | 180 | 217 | 1 | 20190 | `running_style==2&phase_firsthalf_random==2&order_rate<=50` | `` | t31:0.2 | Slightly increase acceleration when positioned toward the front in the early part of late-race. (Pace Chaser) |
| 202002 | Familiar Ground | 1 | 180 | 217 | 1 | 20200 | `ground_type==2&phase_random==1&order_rate>=50` | `` | t9:0.015 | Slightly recover endurance when positioned toward the back mid-race. (Dirt) |
| 202012 | Feature Act | 1 | 160 | 217 | 1 | 20201 | `distance_type==4&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front upon approaching late-race. (Long) |
| 202022 | Early Start | 1 | 180 | 217 | 1 | 20202 | `running_style==4&phase_random==1&order_rate>=50` | `` | t27:0.05 | Very slightly increase velocity for a medium duration when positioned toward the back mid-race. (End Closer) |
| 202032 | Risky Business | 1 | 120 | 129 | 1 | 20203 | `distance_rate_after_random==50` | `` | t27:0.25 t9:-1 | Moderately increase velocity in the second half of the race, but also greatly increase fatigue sometimes. |
| 202042 | Light as a Feather | 1 | 160 | 217 | 1 | 20204 | `distance_type==1&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front upon approaching late-race. (Sprint) |
| 202072 | Free-Spirited | 1 | 170 | 217 | 1 | 20207 | `distance_type==4&phase_firsthalf_random==1&order_rate>=40&order_rate<=80` | `` | t9:0.035 t21:-0.15 | Slightly decrease velocity and moderately recover endurance when positioned midpack in the early part of mid-race. (Long) |
| 202082 | Take the Chance | 1 | 160 | 217 | 1 | 20208 | `distance_type==3&phase_firsthalf_random==2&order_rate>=40` | `` | t31:0.2 | Slightly increase acceleration when positioned midpack or further back in the early part of late-race. (Medium) |
| 202092 | Fighting Spirit | 1 | 160 | 217 | 1 | 20209 | `distance_type==3&phase==1&order_rate<=80&order_rate>=30&blocked_side_continuetime>=2` | `` | t27:0.15 t9:0.005 | When engaged in a challenge midpack mid-race, very slightly recover endurance and slightly increase velocity. (Medium) |
| 202102 | Eager | 1 | 160 | 217 | 1 | 20210 | `distance_type==3&phase_random==1&order_rate>=50` | `` | t27:0.15 | When positioned toward the back mid-race, slightly increase velocity. (Medium) |
| 202112 | Pumped | 1 | 160 | 217 | 1 | 20211 | `distance_type==2&is_finalcorner_random==1&order_rate>=50` | `` | t27:0.15 | When positioned toward the back on the final corner, slightly increase velocity. (Mile) |
| 202122 | Fearless | 1 | 180 | 217 | 1 | 20212 | `running_style==3&distance_rate_after_random==50&order_rate>=30&order_rate<=80` | `` | t27:0.15 t31:0.05 | When positioned in the midpack during the second half of the race, slightly increase velocity and very minimally increase acceleration. (Late Surger) |
| 202132 | With All My Soul | 1 | 160 | 217 | 1 | 20213 | `distance_type==3&phase_random==1&order<=3` | `` | t27:0.15 t21:-0.035 | When positioned toward the front mid-race, slightly increase velocity and minimally decrease the velocity of runners behind the user. (Medium) |
| 202141 | You're Not the Boss of Me! | 1 | 0 | -174 | 0 | 20214 | `always==1` | `` | t14:0.085 t5:-40 | Increase time lost to slow starts and moderately decrease Wit. |
| 202152 | Full Throttle | 1 | 160 | 217 | 1 | 20215 | `running_style==3&phase_random==1` | `` | t27:0.25 t9:-0.02 | Moderately expend endurance to moderately increase velocity mid-race. (Late Surger) |
| 202161 | Restraint | 1 | 160 | 217 | 0 | 20216 | `always==1` | `` | t5:60 t29:-3 | Increase Wit and moderately decrease the chance of being Rushed. |
| 202172 | Downhill Speedster | 1 | 170 | 217 | 1 | 20217 | `down_slope_random==1` | `` | t27:0.15 | Slightly increase velocity on downhills. |
| 202181 | 99 Problems | 1 | 0 | -174 | 0 | 20218 | `always==1` | `` | t4:-40 t5:-40 | Get overwhelmed by powerful opponents, moderately decreasing Guts and Wit. |
| 202192 | All Set | 1 | 170 | 217 | 1 | 20219 | `is_badstart==0&running_style==2&distance_type==4&phase_firsthalf_random==1` | `` | t9:0.035 | If the skill user began the race without a late start, moderately recover endurance in the early part of mid-race. (Pace, Long) |
| 202201 | Kawasaki Racecourse ◎ | 1 | 90 | 174 | 0 | 20220 | `track_id==10103` | `` | t2:60 | Increase performance at Kawasaki Racecourse. |
| 202202 | Kawasaki Racecourse ○ | 1 | 70 | 129 | 0 | 20220 | `track_id==10103` | `` | t2:40 | Moderately increase performance at Kawasaki Racecourse. |
| 202203 | Kawasaki Racecourse × | 1 | 40 | -129 | 0 | 20220 | `track_id==10103` | `` | t2:-40 | Moderately decrease performance at Kawasaki Racecourse. |
| 202211 | Funabashi Racecourse ◎ | 1 | 90 | 174 | 0 | 20221 | `track_id==10104` | `` | t2:60 | Increase performance at Funabashi Racecourse. |
| 202212 | Funabashi Racecourse ○ | 1 | 70 | 129 | 0 | 20221 | `track_id==10104` | `` | t2:40 | Moderately increase performance at Funabashi Racecourse. |
| 202213 | Funabashi Racecourse × | 1 | 40 | -129 | 0 | 20221 | `track_id==10104` | `` | t2:-40 | Moderately decrease performance at Funabashi Racecourse. |
| 202221 | Morioka Racecourse ◎ | 1 | 90 | 174 | 0 | 20222 | `track_id==10105` | `` | t2:60 | Increase performance at Morioka Racecourse. |
| 202222 | Morioka Racecourse ○ | 1 | 70 | 129 | 0 | 20222 | `track_id==10105` | `` | t2:40 | Moderately increase performance at Morioka Racecourse. |
| 202223 | Morioka Racecourse × | 1 | 40 | -129 | 0 | 20222 | `track_id==10105` | `` | t2:-40 | Moderately decrease performance at Morioka Racecourse. |
| 202231 | Night Races ◎ | 1 | 90 | 174 | 0 | 20223 | `time==4` | `` | t5:60 | Increase performance at night. |
| 202232 | Night Races ○ | 1 | 70 | 129 | 0 | 20223 | `time==4` | `` | t5:40 | Moderately increase performance at night. |
| 202233 | Night Races × | 1 | 40 | -129 | 0 | 20223 | `time==4` | `` | t5:-40 | Moderately decrease performance at night. |
| 202241 | Sharp Turns ◎ | 1 | 90 | 174 | 0 | 20224 | `track_id==10001@track_id==10002@track_id==10004@track_id==10010@track_id==10103@track_id==10104` | `` | t5:60 | Increase performance on tracks with sharp turns. |
| 202242 | Sharp Turns ○ | 1 | 70 | 129 | 0 | 20224 | `track_id==10001@track_id==10002@track_id==10004@track_id==10010@track_id==10103@track_id==10104` | `` | t5:40 | Moderately increase performance on tracks with sharp turns. |
| 202243 | Sharp Turns × | 1 | 40 | -129 | 0 | 20224 | `track_id==10001@track_id==10002@track_id==10004@track_id==10010@track_id==10103@track_id==10104` | `` | t5:-40 | Moderately decrease performance on tracks with sharp turns. |
| 202251 | Collaborative Graded Races ◎ | 1 | 90 | 174 | 0 | 20225 | `is_dirtgrade==1` | `` | t1:60 | Increase performance in collaborative graded races. |
| 202252 | Collaborative Graded Races ○ | 1 | 70 | 129 | 0 | 20225 | `is_dirtgrade==1` | `` | t1:40 | Moderately increase performance in collaborative graded races. |
| 202253 | Collaborative Graded Races × | 1 | 40 | -129 | 0 | 20225 | `is_dirtgrade==1` | `` | t1:-40 | Moderately decrease performance in collaborative graded races. |
| 202262 | Sunny Sign | 1 | 180 | 217 | 1 | 20226 | `ground_type==2&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front upon approaching late-race. (Dirt) |
| 202272 | Comeback | 1 | 180 | 217 | 1 | 20227 | `ground_type==2&phase_random==1&order_rate>=50` | `` | t27:0.15 | Slightly increase velocity when positioned toward the back mid-race. (Dirt) |
| 202282 | Full Tilt | 1 | 180 | 217 | 1 | 20228 | `ground_type==2&phase_random==3&order_rate<=50&is_lastspurt==1` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front in the last spurt. (Dirt) |
| 202292 | Rational | 1 | 150 | 217 | 1 | 20229 | `ground_type==2&order_rate>=50&activate_count_heal>=1&distance_rate<=42&phase==1` | `` | t27:0.15 | Slightly increase velocity when positioned toward the back in the early part of mid-race after recovering endurance with a skill. (Dirt) |
| 202302 | Down in the Dirt ○ | 1 | 160 | 217 | 1 | 20230 | `ground_type==2&accumulatetime>=5&infront_near_lane_time>=3` | `` | t27:0.15 | Slightly increase velocity when following directly behind a runner. (Dirt) |
| 202303 | Down in the Dirt × | 1 | 100 | -262 | 1 | 20230 | `ground_type==2&accumulatetime>=5&infront_near_lane_time>=3` | `` | t21:-0.2 | Moderately decrease velocity when following directly behind a runner. (Dirt) |
| 202312 | Got the Spirit! | 1 | 180 | 217 | 1 | 20231 | `ground_type==2&phase_random==2&order_rate<=50` | `` | t31:0.2 | Slightly increase acceleration when positioned toward the front late-race. (Dirt) |
| 202322 | Rapid Gain | 1 | 180 | 217 | 1 | 20232 | `ground_type==2&phase_random==2&order_rate>=50` | `` | t31:0.2 | Slightly increase acceleration when positioned midpack or further back late-race. (Dirt) |
| 202332 | Solid Steps | 1 | 120 | 174 | 0 | 20233 | `ground_type==2&base_power>=1200 || ground_type==2&base_power>=1000&base_power<1200` | `` | t1:40 | Slightly increase Speed when the Power attribute exceeds a certain amount. If Power greatly exceeds that amount, increase Speed moderately instead. (Dirt) |
| 202342 | Muddy ◎ | 1 | 110 | 174 | 0 | 20234 | `ground_type==2&ground_condition==3@ground_type==2&ground_condition==4` | `` | t1:60 | Increase performance on soft and heavy ground, increasing Speed. (Dirt) |
| 202343 | Muddy ○ | 1 | 90 | 129 | 0 | 20234 | `ground_type==2&ground_condition==3@ground_type==2&ground_condition==4` | `` | t1:40 | Increase performance on soft and heavy ground, moderately increasing Speed. (Dirt) |
| 202344 | Muddy × | 1 | 50 | -129 | 0 | 20234 | `ground_type==2&ground_condition==3@ground_type==2&ground_condition==4` | `` | t1:-40 | Decrease performance on soft and heavy ground, moderately decreasing Speed. (Dirt) |
| 202352 | Dust Cloud | 1 | 120 | 174 | 1 | 20235 | `ground_type==2&accumulatetime>=10&phase==0&order<=1&bashin_diff_behind<=1` | `` | t21:-0.15 | Slightly decrease the velocity of a runner directly behind the skill user when leading early-race. (Dirt) |
| 202362 | Oppression | 1 | 180 | 217 | 1 | 20236 | `ground_type==2&distance_rate>=50&is_other_character_activate_advantage_skill==9` | `` | t21:-0.15 | Slightly intimidate a runner who used a recovery skill in the second half of the race. (Dirt) |
| 202372 | On the Attack | 1 | 180 | 217 | 1 | 20237 | `phase_random==1&running_style==2` | `` | t27:0.15 | Slightly increase velocity mid-race. (Pace Chaser) |
| 202382 | Breakin' Out | 1 | 180 | 217 | 1 | 20238 | `phase_random==1&running_style==4&order_rate>=75` | `` | t27:0.15 t28:0.015 | Slightly increase velocity and slightly increase navigation when positioned around the very back mid-race. (End Closer) |
| 202392 | Mad Dash | 1 | 180 | 217 | 1 | 20239 | `phase_firsthalf_random==1&running_style==1` | `` | t27:0.25 t9:-0.04 | Greatly expend endurance and moderately increase velocity in the early part of mid-race. (Front Runner) |
| 202402 | Leap Forward | 1 | 180 | 217 | 1 | 20240 | `distance_type==1&phase>=2&order_rate>=50&is_overtake==1@distance_type==2&phase>=2&order_rate>=50&is_overtake==1` | `` | t31:0.2 | Slightly increase acceleration when trying to pass another runner from the back late-race. (Sprint/Mile) |
| 202412 | Aspire | 1 | 180 | 217 | 1 | 20241 | `running_style==2&order>=2&distance_diff_top<=5&distance_rate>=60&phase==1` | `` | t27:0.05 | Very slightly increase velocity for a medium duration when positioned 2nd or later and within 2 lengths of the lead just before late-race. (Pace Chaser) |
| 202422 | Scramble | 1 | 180 | 217 | 1 | 20242 | `distance_type==4&running_style==3&is_lastspurt==1&order_rate>=40` | `` | t31:0.2 t9:-0.02 | Moderately expend endurance to slightly increase acceleration when positioned midpack or further back in the last spurt. (Late, Long) |
| 202432 | Steady Gait | 1 | 170 | 217 | 1 | 20243 | `distance_type==3&running_style==2&phase_laterhalf_random==1&distance_diff_top<=10` | `` | t27:0.05 t31:0.1 | Very slightly increase velocity and acceleration upon approaching late-race when leading or within 4 lengths of the lead. (Pace, Medium) |
| 202442 | Risk-Taker | 1 | 180 | 217 | 0 | 20244 | `popularity<=3&random_lot==15 || popularity>=4&random_lot==30` | `` | t1:40 t3:40 t4:40 | Very occasionally tap into untold inner strength, moderately increasing Speed, Power, and Guts. More likely to activate when skill user is unfavored. |
| 202452 | Pedal to the Metal | 1 | 180 | 217 | 1 | 20245 | `running_style==3&is_finalcorner==1&corner==0&order>=2&distance_diff_top<=10` | `` | t27:0.25 | Moderately increase velocity when positioned 2nd or further back within 4 lengths of the lead on the final straight. (Late Surger) |
| 202462 | Firm Resolve | 1 | 180 | 217 | 1 | 20246 | `running_style==1&is_finalcorner==1&corner==0&order==1&bashin_diff_behind<=1` | `` | t27:0.25 | Moderately increase velocity when leading on the final straight and there's another runner within 1 length behind. (Front Runner) |
| 202472 | Latch On | 1 | 180 | 217 | 1 | 20247 | `running_style==2&distance_rate>=50&is_overtake==1@running_style==3&distance_rate>=50&is_overtake==1` | `` | t27:0.15 | Slightly increase velocity when trying to pass another runner in the second half of the race. (Pace/Late) |
| 202482 | My True Strength | 1 | 180 | 217 | 1 | 20248 | `distance_type==4&running_style==2&phase==2` | `distance_diff_top<=10&distance_rate>=60&phase==1` | t31:0.2 | Slightly increase acceleration late-race if the skill user led or was within 4 lengths of the lead just before late-race. (Pace, Long) |
| 202492 | Sharp Steps | 1 | 180 | 217 | 1 | 20249 | `running_style==4&phase_firsthalf_random==2` | `distance_rate>=66&order_rate_out50_continue==1&temptation_count==0` | t31:0.2 | Slightly increase acceleration in the early part of late-race if the skill user stayed toward the back without rushing until the start of late-race. (End Closer) |
| 202502 | No Looking Back | 1 | 180 | 217 | 1 | 20250 | `distance_type==2&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front upon approaching late-race. (Mile) |
| 202511 | Gonna Be Ur #1 FRFR | 1 | 0 | -174 | 0 | 20251 | `always==1` | `` | t29:10 | Press coverage goes to the skill user's head, moderately increasing chance of rushing. |
| 210012 | Ignited Spirit SPD | 1 | 200 | 263 | 1 | 21001 | `phase_random==1` | `` | t27:0.15 | Burn bright with team spirit, slightly increasing velocity in proportion to the total Speed of racing team members mid-race. |
| 210022 | Ignited Spirit STA | 1 | 200 | 263 | 1 | 21002 | `phase_random==1` | `` | t9:0.015 | Burn bright with team spirit, slightly recovering endurance in proportion to the total Stamina of racing team members mid-race. |
| 210032 | Ignited Spirit PWR | 1 | 200 | 263 | 1 | 21003 | `phase_random==2` | `` | t31:0.2 | Burn bright with team spirit, slightly increasing acceleration in proportion to the total Power of racing team members late-race. |
| 210042 | Ignited Spirit GUTS | 1 | 200 | 263 | 1 | 21004 | `phase_random==2` | `` | t27:0.05 t31:0.1 | Burn bright with team spirit, very slightly increasing vigor in proportion to the total Guts of racing team members late-race. |
| 210052 | Ignited Spirit WIT | 1 | 200 | 263 | 1 | 21005 | `phase_random==0` | `` | t28:0.015 t8:5 | Burn bright with team spirit, slightly increasing strategic navigation for a medium duration in proportion to the total Wit of racing team members early-race. |
| 210062 | Glittering Star | 1 | 200 | 263 | 1 | 21006 | `distance_rate_after_random==50` | `` | t27:0.05 t31:0.1 t9:0.005 | Very slightly control breathing and kick forward in the second half of the race. Effect is increased in proportion to number of career wins. |
| 210072 | On the Way to Our Dream | 1 | 200 | 263 | 1 | 21007 | `distance_rate_after_random==50&order_rate<=65` | `` | t27:0.15 t31:0.07 | Slightly increase velocity and minimally increase acceleration when positioned toward the front in the second half of the race. Increase this skill's effectiveness based on the user's number of fans. |
| 210082 | Eyes on the Goal | 1 | 200 | 263 | 1 | 21008 | `is_lastspurt==1&phase_random==3` | `` | t27:0.15 | Slightly increase velocity in the last spurt. Increase this skill's effectiveness based on the value of the user's highest attribute. |
| 210091 | Racing Spirit: Speed | 1 | 150 | 174 | 1 | 21009 | `phase_laterhalf_random==1` | `` | t27:0.15 | Slightly increase velocity upon approaching late-race. |
| 210101 | Racing Spirit: Stamina | 1 | 150 | 174 | 1 | 21010 | `phase_random==3&hp_per>=2&is_lastspurt==1` | `` | t27:0.25 t9:-0.02 | Moderately expend endurance to moderately increase velocity in the last spurt. |
| 210111 | Racing Spirit: Power | 1 | 150 | 174 | 1 | 21011 | `phase==3&is_overtake==1&is_lastspurt==1` | `` | t27:0.15 | Slightly increase velocity for a medium duration when trying to pass another runner in the last spurt. |
| 210121 | Racing Spirit: Guts | 1 | 150 | 174 | 1 | 21012 | `compete_fight_count>0` | `` | t31:0.2 | Slightly increase acceleration when dueling. |
| 210131 | Racing Spirit: Wit | 1 | 150 | 174 | 1 | 21013 | `activate_count_later_half>=2` | `` | t27:0.15 | Slightly increase velocity upon activating 2 skills during the second half of the race. |
| 210141 | Racing Spirit: Mood | 1 | 150 | 174 | 1 | 21014 | `motivation>=4` | `` | t2:40 t4:40 t5:40 | Stamina, Guts, and Wit might moderately increase when mood is good or great. |
| 900011 | Shooting Star | 1 | 200 | 180 | 1 | 90001 | `phase>=2&order>=1&order_rate<=50&change_order_onetime<0` | `` | t22:0.15 t31:0.05 | After passing another runner toward the front late-race, slightly surge ahead, and very minimally increase acceleration. |
| 900021 | The View from the Lead Is Mine! | 1 | 200 | 180 | 1 | 90002 | `distance_rate>=50&order==1&bashin_diff_behind>=1` | `` | t27:0.15 | Slightly increase velocity when in the lead by a fair margin in the second half of the race. |
| 900031 | Sky-High Teio Step | 1 | 200 | 180 | 1 | 90003 | `is_finalcorner==1&corner==0` | `phase>=2&order<=3&bashin_diff_infront<=1&is_overtake==1` | t27:0.25 | Moderately increase velocity when closing the gap to runners ahead on the final straight late-race. |
| 900041 | Red Shift/LP1211-M | 1 | 200 | 180 | 1 | 90004 | `is_finalcorner==1&order<=5&order_rate<=50` | `` | t31:0.2 | Slightly increase acceleration when positioned toward the front on the final corner or later. |
| 900051 | Lights of Vaudeville | 1 | 200 | 180 | 1 | 90005 | `remain_distance<=300` | `phase>=2&order_rate<=40&behind_near_lane_time_set1>=1` | t27:0.25 | Moderately increase velocity when just breaking out of the pack toward the front late-race with 300m or less remaining. |
| 900061 | Triumphant Pulse | 1 | 200 | 180 | 1 | 90006 | `order>=2&order<=5&order_rate<=50&remain_distance<=201&remain_distance>=199` | `` | t27:0.25 | Moderately increase ability to break out of the pack when positioned toward the front with 200m remaining. |
| 900071 | Anchors Aweigh! | 1 | 200 | 180 | 1 | 90007 | `distance_rate>=50&distance_rate<=60&order_rate>50` | `` | t27:0.05 | Very slightly increase velocity steadily with a long spurt starting halfway through the race. |
| 900081 | Cut and Drive! | 1 | 200 | 180 | 1 | 90008 | `order>=3&order_rate<=50&remain_distance<=200&bashin_diff_infront<=1@order>=3&order_rate<=50&remain_distance<=200&bashin_diff_behind<=1` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front with 200m or less remaining. |
| 900091 | Resplendent Red Ace | 1 | 200 | 180 | 1 | 90009 | `distance_rate>=50&order==1&bashin_diff_behind<=1@distance_rate>=50&order==2&is_overtake==1` | `` | t27:0.05 t31:0.1 | Very slightly swell with the determination to be number one when positioned toward the front in the second half of the race. |
| 900101 | Shooting for Victory! | 1 | 200 | 180 | 1 | 90010 | `is_finalcorner_laterhalf==1&corner!=0&order>=3&order_rate<=40` | `` | t31:0.2 | Slightly increase acceleration when well-positioned upon approaching the final straight. |
| 900111 | Where There's a Will, There's a Way | 1 | 200 | 180 | 1 | 90011 | `is_finalcorner==1&corner==0&change_order_onetime<0&order>=3` | `` | t27:0.15 | Slightly increase velocity when passing another runner toward the back on the final straight. |
| 900121 | You and Me! One-on-One! | 1 | 200 | 180 | 1 | 90012 | `is_finalcorner==1&corner==0` | `is_finalcorner==1&is_behind_in==1&change_order_onetime<0&order_rate>=40` | t27:0.15 | Slightly increase velocity on the final straight after passing another runner on the outside toward the back on the final corner or later. |
| 900131 | The Duty of Dignity Calls | 1 | 200 | 180 | 1 | 90013 | `is_finalcorner==1&corner!=0&distance_diff_rate<=30&distance_type==4&lastspurt==2 || is_finalcorner==1&corner!=0&distance_diff_rate<=30` | `` | t27:0.25 | Slightly increase velocity when positioned toward the front on the final corner. If still going strong in a long-distance race, increase velocity moderately instead. |
| 900141 | Victoria por plancha ☆ | 1 | 200 | 180 | 1 | 90014 | `is_finalcorner==1&corner==0&hp_per>=30&order<=2` | `` | t27:0.05 t31:0.1 | Very slightly hang on to the advantage when positioned toward the front with energy to spare on the final straight. |
| 900151 | This Dance Is for Vittoria! | 1 | 200 | 180 | 1 | 90015 | `is_finalcorner==1&bashin_diff_behind<=1&order<=4@is_finalcorner==1&bashin_diff_infront<=1&order<=4` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front and close to the runner ahead or behind on the final corner or later. |
| 900161 | Shadow Break | 1 | 200 | 180 | 1 | 90016 | `is_finalcorner==1&order>=2&order_rate<=75&is_behind_in==1&change_order_onetime<0 || is_finalcorner==1&order>=2&order_rate<=75&is_behind_in==1&change_order_onetime<0` | `phase==1&blocked_side_continuetime>=2` | t27:0.25 | Slightly increase velocity when passing another runner on the outside on the final corner or later. If the skill user engaged in a challenge mid-race, moderately increase velocity instead. |
| 900171 | Behold Thine Emperor's Divine Might | 1 | 200 | 180 | 1 | 90017 | `is_finalcorner==1&change_order_up_end_after>=3&corner==0` | `` | t27:0.25 | Moderately increase velocity on the final straight after passing another runner 3 times late-race. |
| 900181 | Blazing Pride | 1 | 200 | 180 | 1 | 90018 | `is_finalcorner==1&corner!=0&order>=3&change_order_onetime<0` | `` | t27:0.15 | Slightly increase velocity when passing another runner from midpack or further back on the final corner. |
| 900191 | OMG! (ﾟ∀ﾟ)  The Final Sprint! ☆ | 1 | 200 | 180 | 1 | 90019 | `change_order_up_end_after>=2` | `` | t27:0.15 t28:0.015 | Slightly increase velocity and navigation after passing another runner 2 times late-race. |
| 900201 | Angling and Scheming | 1 | 200 | 180 | 1 | 90020 | `phase>=2&corner!=0&order==1` | `` | t31:0.2 | Slightly increase acceleration when in the lead on a corner late-race. |
| 900211 | White Lightning Comin' Through! | 1 | 200 | 180 | 1 | 90021 | `distance_rate>=50&corner==0&order_rate>=70&order_rate<=75&is_overtake==1@distance_rate>=50&corner==0&order_rate<=30&order_rate>=20` | `` | t27:0.15 t31:0.05 | Slightly bolt down the track when well-positioned or aiming for the front from midpack on a straight in the second half of the race. |
| 900221 | Fairy Tale | 1 | 200 | 180 | 1 | 90022 | `distance_rate>=50&order>=2&order_rate<=40&blocked_side_continuetime>=2` | `` | t27:0.15 | Slightly increase velocity when engaged in a challenge while well-positioned in the second half of the race. |
| 900231 | ∴win Q.E.D. | 1 | 200 | 180 | 1 | 90023 | `phase>=2&is_finalcorner==1&order<=4&temptation_count==0 || phase>=2&is_finalcorner==1&order<=4` | `` | t27:0.25 | Slightly increase velocity when positioned toward the front on the final corner or later late-race. If the skill user ran calmly, increase velocity moderately instead. |
| 900241 | Flashy☆Landing | 1 | 200 | 180 | 1 | 90024 | `is_finalcorner==1&blocked_side_continuetime>=2&order<=3` | `` | t27:0.05 t31:0.1 | Very slightly increase ability to break out of the pack on the straight after engaging in a challenge toward the front on the final corner or later. |
| 900251 | Chasing After You | 1 | 200 | 180 | 1 | 90025 | `distance_rate>=50&order_rate>=40&order_rate<=70` | `` | t27:0.05 t21:-0.025 | When positioned midpack in the second half of the race, very slightly increase velocity steadily and very minimally intimidate runners ahead. |
| 900261 | G00 1st. F∞; | 1 | 200 | 180 | 1 | 90026 | `is_badstart==0&order<=3&is_finalcorner==1&corner==0&order_rate_in20_continue==1 || is_badstart==0&order<=3&is_finalcorner==1&corner==0` | `` | t27:0.25 | If the user didn't have a late start, slightly increase velocity when toward the front on the final straight. If the user had kept position toward the front, moderately increase velocity instead. |
| 900271 | Let's Pump Some Iron! | 1 | 200 | 180 | 1 | 90027 | `phase>=2&corner!=0&order_rate>=65&order_rate<=70` | `` | t31:0.2 | Slightly increase acceleration in an attempt to move up on a corner late-race. |
| 900281 | YUMMY☆SPEED! | 1 | 200 | 180 | 1 | 90028 | `distance_rate>=45&distance_rate<=60&order>=3&order_rate<=50&hp_per<=70` | `` | t27:0.05 t31:0.1 | Very slightly kick forward when moderately tired while well-positioned halfway through the race. |
| 900291 | Snow Bright, Snow Flight | 1 | 200 | 180 | 1 | 90029 | `distance_diff_top<=5&remain_distance<=300&order_rate<=40` | `` | t27:0.15 | Slightly increase velocity when leading or positioned toward the front close to the lead runner with 300m or less remaining. |
| 900301 | Blue Rose Closer | 1 | 200 | 180 | 1 | 90030 | `is_finalcorner==1&corner==0` | `phase>=2&order<=4&change_order_onetime<0` | t27:0.15 | Slightly increase velocity on the final straight when the skill user has passed another runner late-race and has reached the front part of the pack. |
| 900311 | All Charged! It's Go Time! | 1 | 200 | 180 | 1 | 90031 | `remain_distance<=299&remain_distance>=295&order<=2&slope==0@remain_distance<=299&remain_distance>=295&order<=2&slope==2 || remain_distance<=299&remain_distance>=295&order<=2` | `remain_distance<=305&remain_distance>=300&slope==1` | t27:0.25 | Very slightly increase velocity when positioned toward the front with about 300m remaining. If coming out of an uphill, moderately increase velocity instead. |
| 900321 | U=ma2 | 1 | 200 | 180 | 1 | 90032 | `distance_rate>=50&corner!=0&order>=3&order_rate<=40` | `` | t9:0.015 t27:0.05 | Slightly recover endurance and very slightly increase velocity for a moderate duration when sitting off the pace on a corner in the second half of the race. |
| 900331 | Shooting Star of Dioskouroi | 1 | 200 | 180 | 1 | 90033 | `is_finalcorner==1&corner==0&distance_diff_top>=5&order_rate<80 || is_finalcorner==1&corner==0&distance_diff_top>=5&order_rate>=80` | `` | t27:0.15 | Slightly increase velocity when far from the lead on the final straight. If positioned around the very back, moderately increase velocity instead. |
| 900341 | Now We're Cruisin'! | 1 | 200 | 180 | 1 | 90034 | `compete_fight_count>0` | `distance_rate>=50&order_rate_out40_continue==1` | t27:0.25 | When competing for the lead if positioned in the midpack or further for the first half of the race, moderately increase velocity. |
| 900351 | Our Ticket to Win! | 1 | 200 | 180 | 1 | 90035 | `is_finalcorner==1&corner==0&order<=5` | `is_finalcorner==1&blocked_side_continuetime>=2` | t27:0.15 | Slightly increase velocity when positioned toward the front on the final straight after engaging in a challenge on the final corner or later. |
| 900361 | trigger:BEAT | 1 | 200 | 180 | 1 | 90036 | `is_finalcorner==1&corner==0` | `is_finalcorner==1&order_rate>=40&order_rate<=75&lane_type==0` | t27:0.15 t28:0.015 | When near the inner rail midpack on the final corner or later, slightly increase velocity and ability to navigate smoothly on the final straight. |
| 900371 | Schwarzes Schwert | 1 | 200 | 180 | 1 | 90037 | `temptation_count==0&order>=3&is_finalcorner==1&corner==0&order_rate_in80_continue==1&order_rate_out40_continue==1 || temptation_count==0&order>=3&is_finalcorner==1&corner==0` | `` | t27:0.25 | Slightly increase velocity when 3rd or worse on the final straight after racing calmly. If the user has maintained position in midpack, moderately increase velocity instead. |
| 900381 | #LookatCurren | 1 | 200 | 180 | 1 | 90038 | `distance_rate>=50&distance_rate<=65&order>=2&order_rate<=40&change_order_onetime<0` | `` | t27:0.05 t31:0.1 | Very slightly begin to advance when passing another runner while well-positioned around halfway through the race. |
| 900391 | A Princess Must Seize Victory! | 1 | 200 | 180 | 1 | 90039 | `is_finalcorner==1&corner==0&blocked_side_continuetime>=2` | `` | t27:0.15 | Slightly increase velocity when engaged in a challenge on the final straight. |
| 900401 | KEEP IT REAL. | 1 | 200 | 180 | 1 | 90040 | `distance_rate>=50&order_rate>=40&order_rate<=70&is_overtake==1` | `` | t31:0.1 | Very slightly increase acceleration continuously when starting to make a move from midpack in the second half of the race. |
| 900411 | Genius x Bakushin = Victory | 1 | 200 | 180 | 1 | 90041 | `distance_rate>=50&order<=3&blocked_side_continuetime>=2` | `` | t27:0.15 | Slightly increase velocity when engaged in a challenge toward the front in the second half of the race. |
| 900421 | I'm Possible! | 1 | 200 | 180 | 1 | 90042 | `remain_distance<=201&remain_distance>=199&distance_diff_top<=5&order>=2 || remain_distance<=201&remain_distance>=199&distance_diff_top<=10&order>=2` | `` | t27:0.25 | Slightly increase velocity when positioned 2nd or later within 4 lengths of the lead with 200m remaining. If within 2 lengths, increase velocity moderately instead. |
| 900441 | Victory belongs to me—Strelitzia! ☆ | 1 | 200 | 180 | 1 | 90044 | `remain_distance<=300` | `order_rate_out50_continue==1&temptation_count==0&is_finalcorner==1` | t27:0.15 | If positioned toward the back and racing calmly until the start of the final corner, when there are 300m remaining, slightly increase velocity continuously. |
| 900451 | Pure Heart | 1 | 200 | 180 | 1 | 90045 | `phase_random==1&order>=2&order_rate<=40` | `` | t9:0.035 | Moderately recover endurance when well-positioned mid-race. |
| 900461 | SPARKLY☆STARDOM | 1 | 200 | 180 | 1 | 90046 | `phase==1&corner==0&order<=2&bashin_diff_behind<=1` | `` | t27:0.05 t31:0.1 | Become very slightly empowered to keep the advantage when positioned toward the front and close to the runner behind on a straight mid-race. |
| 900471 | Raise My Soul's Blade! | 1 | 200 | 180 | 1 | 90047 | `phase>=2&remain_distance<=401&remain_distance>=399&order_rate<=40&grade==100&popularity<=3 || phase>=2&remain_distance<=401&remain_distance>=399&order_rate<=40` | `` | t27:0.25 | Slightly increase velocity when positioned toward the front late-race with 400m remaining. If it's a G1 or similarly major race and the skill user is favored, increase velocity moderately instead. |
| 900481 | Pop & Polish | 1 | 200 | 180 | 1 | 90048 | `is_finalcorner==1&corner==0&order_rate<=40&overtake_target_time>=1@is_finalcorner==1&corner==0&order_rate<=40&is_overtake==1` | `` | t27:0.15 | Slightly increase velocity when pressured or trying to pass another runner toward the front on the final straight. |
| 900491 | Laugh at the Odds | 1 | 200 | 180 | 1 | 90049 | `remain_distance<=400&order_rate>=30&order_rate<=50&popularity>=4 || remain_distance<=400&order_rate>=30&order_rate<=50&popularity<4` | `is_finalcorner==1&is_overtake==1 || is_finalcorner==1&is_overtake==1` | t27:0.25 | Slightly increase velocity when well-positioned with 400m or less remaining after trying to pass another runner on the final corner or later. If unfavored, moderately increase velocity instead. |
| 900501 | Nemesis | 1 | 200 | 180 | 1 | 90050 | `is_finalcorner==1&order_rate>=40&order_rate<=75&is_overtake==1` | `` | t27:0.15 | Slightly increase velocity when moving up from midpack on the final corner or later. |
| 900511 | Budding Blossom | 1 | 200 | 180 | 1 | 90051 | `phase>=2&is_finalcorner_laterhalf==1&order>=3&order_rate<=40@phase>=2&is_finalcorner==1&corner==0&order>=3&order_rate<=40` | `phase==1&blocked_side_continuetime>=2&corner!=0` | t31:0.2 | If the user engaged in a challenge on a mid-race corner, slightly increase acceleration when well-positioned late-race at least halfway through the final corner. |
| 900521 | Super-Duper Climax | 1 | 200 | 180 | 1 | 90052 | `is_finalcorner==1&corner!=0&order_rate>50&near_count>=1` | `` | t9:0.015 | Slightly recover endurance with a glance at nearby runners when positioned toward the back on the final corner. |
| 900531 | Red-Hot Discipline! | 1 | 200 | 180 | 1 | 90053 | `phase>=2&order_rate>=50&is_finalcorner==1&bashin_diff_infront<=1` | `` | t31:0.05 t31:0.05 | Very minimally increase acceleration for a brief duration when closing in from the back on the final corner or later late-race. Effect and duration increase when passing (up to 3 times). |
| 900561 | I See Victory in My Future! | 1 | 200 | 180 | 1 | 90056 | `phase>=2&order>=3&blocked_front==1` | `` | t27:0.15 t31:0.05 | Slightly clear a path forward depending on divination results when the way ahead is jammed late-race. |
| 900581 | I Never Goof Up! | 1 | 200 | 180 | 1 | 90058 | `phase>=2&change_order_onetime<0` | `` | t27:0.05 t31:0.1 | Very slightly aim for the front when passing another runner late-race. |
| 900591 | Moving Past, and Beyond | 1 | 200 | 180 | 1 | 90059 | `phase>=2&corner!=0&is_finalcorner==0&temptation_count==0&order_rate>=50&order_rate<=70@phase==1&corner!=0&is_finalcorner==1&temptation_count==0&order_rate>=50&order_rate<=70` | `` | t31:0.2 | Having run the race calmly, slightly increase acceleration when making a move mid-race, or on a crucial corner late-race whilst in midpack. |
| 900601 | Just a Little Farther! | 1 | 200 | 180 | 1 | 90060 | `phase>=2&order==3&bashin_diff_behind<=1` | `` | t27:0.15 | Slightly increase velocity when positioned 3rd and about to lose late-race. |
| 900611 | Prideful King | 1 | 200 | 180 | 1 | 90061 | `temptation_count==0&remain_distance<=201&remain_distance>=199&order>=4&order_rate<=70` | `` | t27:0.25 | Moderately increase velocity in a true display of skill with 200m remaining after racing calmly. |
| 900621 | Go, Go, Mun! | 1 | 200 | 180 | 1 | 90062 | `distance_rate>=50&phase==1&order>=3&order_rate<=70` | `` | t9:0.015 t27:0.05 | Slightly recover endurance and very slightly increase velocity when in midpack around halfway through the race. |
| 900641 | Keep Pushing Ahead | 1 | 200 | 180 | 1 | 90064 | `distance_rate>=50&order_rate_in20_continue==1` | `` | t9:0.015 t27:0.05 | If positioned toward the front from the start of the race until the second half of the race, slightly recover endurance and very slightly increase velocity steadily. |
| 900651 | Hands in the Air Like Ya Don't Care! | 1 | 200 | 180 | 1 | 90065 | `distance_type==1&phase_laterhalf_random==1&order_rate<=50@distance_type==2&phase_laterhalf_random==1&order_rate<=50 || distance_type==3&phase_laterhalf_random==1&order_rate<=50@distance_type==4&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.05 | Very slightly increase velocity when positioned toward the front sometime upon approaching late-race. If it's a sprint or mile race, very slightly increase velocity continuously. |
| 900671 | Eternal Encompassing Shine | 1 | 200 | 180 | 1 | 90067 | `is_last_straight_onetime==1&order>=2&order<=5&distance_diff_top<=5 || is_last_straight_onetime==1&order>=2&order<=5&distance_diff_top>5` | `` | t27:0.25 | If well-positioned at the start of the final straight, slightly increase velocity. If positioned near the front, moderately increase velocity instead. |
| 900681 | Victory Cheer! | 1 | 200 | 180 | 1 | 90068 | `phase==2&straight_front_type==2&order<=2 || distance_rate>=50&corner==3&order<=2` | `` | t27:0.05 t31:0.1 | Very slightly increase velocity when positioned toward the front on the third corner in the second half of the race. Or, very slightly kick forward when toward the front on the backstretch late-race. |
| 900691 | Ambition to Surpass the Sakura | 1 | 200 | 180 | 1 | 90069 | `remain_distance<=300&order_rate<=40&bashin_diff_infront<=1` | `` | t27:0.15 | Slightly increase velocity when well-positioned and close to the runner ahead with 300m or less remaining. |
| 900711 | A Lifelong Dream, A Moment's Flight | 1 | 200 | 180 | 1 | 90071 | `is_finalcorner==1&corner==0&bashin_diff_behind<=1` | `` | t27:0.25 t9:-0.01 | Slightly consume endurance to moderately increase velocity for a moderate duration when close to the runner behind on the final straight. |
| 900721 | Peerless Dance of Flowering Flames | 1 | 200 | 180 | 1 | 90072 | `remain_distance<=300&order_rate<=40` | `is_finalcorner==1&change_order_onetime<0` | t27:0.15 | If the user passed another runner on the final corner or later, slightly increase velocity when in the front part of the pack with 300m or less remaining. |
| 900741 | Lovely Spring Breeze | 1 | 200 | 180 | 1 | 90074 | `distance_rate>=50&order_rate>=40&order_rate<=80` | `` | t27:0.035 | From the midpack in the second half of the race, minimally increase velocity steadily for a duration based on remaining endurance. |
| 900781 | Sunny Breeze | 1 | 200 | 180 | 1 | 90078 | `is_finalcorner_laterhalf==1&distance_diff_rate<=50&order==2 || is_finalcorner_laterhalf==1&distance_diff_rate<=50` | `distance_rate>=50&order_rate_out20_continue==1 || distance_rate>=50&order_rate_out20_continue==1` | t31:0.07 | Very minimally increase acceleration continuously for a long duration when toward the front on the latter half of the final corner after biding time in the race's first half. Effect increases if 2nd. |
| 900871 | Silent Letter | 1 | 200 | 180 | 1 | 90087 | `remain_distance<=400&order<=2&overtake_target_time>=1` | `` | t27:0.05 t31:0.1 | Very slightly increase ability to break out of the pack�when pressured toward the front with 400m or less remaining. |
| 900981 | Luck Runs My Way | 1 | 200 | 180 | 1 | 90098 | `phase_laterhalf_random==1` | `` | t27:0.05 | Very slightly increase velocity sometime upon approaching late-race. |
| 900991 | Shine On, Tomakomai! ☆ | 1 | 200 | 180 | 1 | 90099 | `is_lastspurt==1&order_rate<=40&order_rate>=30&ground_type==2` | `phase==1&blocked_side_continuetime>=2&corner!=0` | t31:0.07 | Minimally increase acceleration when well-positioned in the last spurt after engaging in a challenge on a mid-race corner in a dirt race. |
| 901001 | Never Say Never | 1 | 200 | 180 | 1 | 90100 | `remain_distance>=299&remain_distance<=301&order_rate>=20&order_rate<=40&distance_diff_top<=5&ground_type==2 || remain_distance>=299&remain_distance<=301&order_rate>=20&order_rate<=40` | `` | t27:0.05 t22:0.05 | Very slightly increase velocity when positioned toward the front with 300m remaining. If it's a dirt race and the skill user is close to the lead, also very slightly surge ahead. |
| 910011 | Dazzl'n ♪ Diver | 1 | 200 | 180 | 1 | 91001 | `phase==1&order>=2&order_rate<=70&activate_count_middle>=2` | `` | t9:0.015 | Slightly recover endurance after activating 2 skills mid-race. |
| 910031 | Certain Victory | 1 | 200 | 180 | 1 | 91003 | `is_finalcorner==1&corner==0` | `is_finalcorner==1&is_overtake==1&order<=5&order_rate<=50&overtake_target_no_order_up_time>=2` | t27:0.25 | Moderately increase velocity on the final straight after being on the heels of another runner toward the front on the final corner or later. |
| 910041 | A Kiss for Courage | 1 | 200 | 180 | 1 | 91004 | `distance_rate>=50&activate_count_heal>=1&order<=3` | `` | t27:0.15 | Slightly increase velocity when positioned toward the front in the second half of the race after recovering endurance with a skill. |
| 910051 | Ravissant | 1 | 200 | 180 | 1 | 91005 | `is_finalcorner==1&change_order_onetime<0&order_rate<=40` | `` | t27:0.25 | When passing another racer at the front part of the pack on the final corner or later, moderately increase velocity for a moderate duration. |
| 910061 | Festive Miracle | 1 | 200 | 180 | 1 | 91006 | `activate_count_heal>=3&distance_rate>=50` | `` | t27:0.05 t31:0.1 t9:0.005 | Very slightly control breathing and kick forward toward victory in the second half of the race after recovering endurance with skills at least 3 times. |
| 910071 | 564 Escapades | 1 | 200 | 180 | 1 | 91007 | `distance_rate_after_random==50` | `` | t27:0.035 t37:1 | Minimally increase velocity sometime in the second half of the race and activate 1 rare skill regardless of its conditions. |
| 910081 | Into High Gear! | 1 | 200 | 180 | 1 | 91008 | `slope==0@slope==1 || slope==0@slope==1` | `phase>=1&slope==2&order_rate>=50&order_rate<=80&track_id==10006 || phase>=1&slope==2&order_rate>=50&order_rate<=80` | t27:0.15 t31:0.05 | If positioned midpack on a downhill mid-race or later, slightly increase velocity for a moderate duration after the downhill. If it's at Tokyo Racecourse, also kick into high gear. |
| 910091 | Queen's Lumination | 1 | 200 | 180 | 1 | 91009 | `distance_rate>=50&corner==0&order==1&bashin_diff_behind<=1 || distance_rate>=50&corner==0&order<=2` | `` | t27:0.15 | Very slightly increase velocity continuously when toward the front on a straight in the second half of the race. Effect increases if leading and close to the runner behind. |
| 910101 | Joyful Voyage! | 1 | 200 | 180 | 1 | 91010 | `distance_diff_top<=5&order>=2&order_rate<=40&remain_distance<=201&remain_distance>=199 || order>=2&order_rate<=40&remain_distance<=201&remain_distance>=199` | `` | t27:0.15 t22:0.035 | If positioned toward the front with 200m remaining, slightly increase velocity. Then, if also positioned near the leading Umamusume, move minimally forward. |
| 910111 | Superior Heal | 1 | 200 | 180 | 1 | 91011 | `phase==1&change_order_onetime>0&order_rate>=40` | `` | t9:0.035 | Moderately recover endurance when overtaken toward the back mid-race. |
| 910131 | Legacy of the Strong | 1 | 200 | 180 | 1 | 91013 | `phase>=2&is_finalcorner==1&order<=4&overtake_target_time>=1` | `` | t27:0.15 | Slightly increase velocity continuously when pressured toward the front late-race on the final corner or later. |
| 910141 | Condor's Fury | 1 | 200 | 180 | 1 | 91014 | `is_finalcorner==1&corner!=0&is_overtake==1&order>=4&order_rate<=75` | `` | t31:0.2 | Slightly increase acceleration when aiming for the front from midpack on the final corner. |
| 910151 | Barcarole of Blessings | 1 | 200 | 180 | 1 | 91015 | `remain_distance<=401&remain_distance>=399&order_rate<=40&activate_count_all>=7 || remain_distance<=401&remain_distance>=399&order_rate<=40&activate_count_all<=6` | `` | t27:0.25 | Slightly increase velocity when positioned in the front part of the pack with 400m remaining. If the skill user has activated at least 7 skills, increase velocity moderately instead. |
| 910161 | Free from the Ashes | 1 | 200 | 180 | 1 | 91016 | `phase>=2&is_finalcorner_laterhalf==1&order_rate<=40` | `` | t27:0.15 | Slightly increase velocity when positioned in the front part of the pack on the latter half of the final corner late-race. |
| 910171 | Arrows Whistle, Shadows Disperse | 1 | 200 | 180 | 1 | 91017 | `is_finalcorner==1` | `phase>=2&order_rate<=50&overtake_target_time>=2` | t27:0.15 | Slightly increase velocity continuously on the last corner and later when pressured while in the front of the pack late-race. |
| 910181 | Eternal Moments | 1 | 200 | 180 | 1 | 91018 | `phase==1&order>=3&order_rate<=50&is_overtake==1` | `` | t27:0.15 | Slightly increase velocity when starting to make a move from a position toward the front mid-race. |
| 910191 | THE MOE AAAA Thanks for My Life | 1 | 200 | 180 | 1 | 91019 | `near_count>=3&phase==1&corner!=0&order_rate>=40` | `` | t27:0.15 | Slightly increase velocity when positioned midpack or further back on a mid-race corner and there are at least 3 runners nearby. |
| 910201 | Break It Down! | 1 | 200 | 180 | 1 | 91020 | `phase>=2&corner==0&order<=2&straight_front_type==2 || phase>=2&corner==0&order<=2` | `` | t27:0.15 t31:0.07 | Slightly increase velocity when positioned toward the front on a late-race straight. If it's the backstretch, also minimally increase acceleration. |
| 910211 | Lightning Flare | 1 | 200 | 180 | 1 | 91021 | `activate_count_middle>=2` | `` | t27:0.05 t27:0.025 | Very slightly increase velocity continuously when the skill user activates 2 skills mid-race. Increase this skill's effectiveness if the user activates another skill while it's active (up to 2 times). |
| 910221 | Best day ever | 1 | 200 | 180 | 1 | 91022 | `remain_distance>=401&phase>=2&is_finalcorner==1&order_rate>=20&order_rate<=40 || phase>=2&is_finalcorner==1&order_rate>=20&order_rate<=40` | `` | t27:0.15 t31:0.05 | If well-positioned late-race on the final corner or later, slightly increase velocity. If there's a large distance left to the finish, also increase acceleration very minimally. |
| 910231 | Presents from X | 1 | 200 | 180 | 1 | 91023 | `order_rate_in50_continue==1&phase==1&distance_rate>=50&order>=2&order_rate<=40` | `` | t27:0.15 | Slightly increase velocity mid-race after staying well-positioned from the start of the race up until the second half. |
| 910241 | Flowery☆Maneuver | 1 | 200 | 180 | 1 | 91024 | `is_finalcorner==1&order_rate<=40&change_order_onetime<0 || is_finalcorner==1&order_rate>=50&order_rate<=80&change_order_onetime<0` | `` | t27:0.15 | Slightly increase velocity when passing another runner toward the front on the final corner or later. If passing toward the back, slightly increase acceleration instead. |
| 910261 | Operation Cacao | 1 | 200 | 180 | 1 | 91026 | `order<=4&phase==1&corner!=0&bashin_diff_behind<=3` | `` | t27:0.15 t9:0.0035 | Take a minimal breather and slightly increase velocity when in the front part of the pack and there's another runner coming from behind on a corner mid-race. |
| 910271 | A Warm Cup for You | 1 | 200 | 180 | 1 | 91027 | `distance_rate>=60&slope==2&phase==1&order>=2&distance_diff_top<=10&distance_type==3 || distance_rate>=60&slope==2&phase==1&order>=2&distance_diff_top<=10&distance_type!=3` | `` | t27:0.15 t31:0.05 | Slightly increase velocity for a moderate duration when 2nd or worse and within 4 lengths of the lead on a downhill just before late-race. If the race is medium, also very minimally increase acceleration. |
| 910301 | Every Rose Has Its Fangs | 1 | 200 | 180 | 1 | 91030 | `phase==1&order>=2&order_rate<=50` | `` | t9:0.015 t9:-0.0025 t27:0.05 | Slightly drain endurance from runners in front and very slightly increase velocity when well-positioned mid-race. |
| 910311 | Fresh☆Parlor | 1 | 200 | 180 | 1 | 91031 | `phase_firsthalf_random==1&order_rate<=30` | `` | t27:0.05 t9:0.005 | Very slightly increase velocity continuously and very slightly recover endurance when positioned toward the front in the early part of mid-race. |
| 910341 | Firelight | 1 | 200 | 180 | 1 | 91034 | `is_last_straight_onetime==1` | `phase>=2&corner!=0&order_rate>=60&is_overtake==1` | t27:0.15 | Slightly increase velocity on the final straight after pressuring a runner toward the back on a corner late-race. Effect increases for each time the user passed a runner on a corner late-race. |
| 910351 | Ticket to Your Dreams! | 1 | 200 | 180 | 1 | 91035 | `is_lastspurt==1&is_finalcorner==1&corner==0&order_rate>=40` | `` | t27:0.05 t27:0.05 | Very slightly increase velocity steadily when in midpack or further back on the final straight in the last spurt. Effect increases when activating a skill (up to 3 times). |
| 910371 | Guten Appetit ♪ | 1 | 200 | 180 | 1 | 91037 | `change_order_up_finalcorner_after>=2&is_finalcorner==1&corner==0` | `` | t27:0.15 | Slightly increase velocity continuously on the final straight if the skill user passed another runner at least 2 times on the final corner or later. |
| 910381 | One True Color | 1 | 200 | 180 | 1 | 91038 | `remain_distance<=350&order_rate<=40&order_rate>=20&bashin_diff_behind<=1` | `` | t27:0.05 t31:0.1 | If positioned toward the front with 350m remaining and there is another Umamusume close behind, break out of the pack slightly more easily. |
| 910401 | Dancing in the Leaves | 1 | 200 | 180 | 1 | 91040 | `is_finalcorner==1&corner!=0&order_rate>=30&order_rate<=70&blocked_side_continuetime>=2` | `` | t27:0.05 t31:0.1 | Very slightly increase ability to break out of the pack when engaged in a challenge in midpack on the final corner. |
| 910451 | Give Mummy a Hug ♡ | 1 | 200 | 180 | 1 | 91045 | `is_finalcorner==1&corner==0&order<=4&bashin_diff_infront<=1` | `` | t27:0.05 t31:0.1 | Very slightly increase ability to break out of the pack when well-positioned and close to the runner ahead on the final straight. |
| 910461 | α-star* | 1 | 200 | 180 | 1 | 91046 | `distance_rate>=40&distance_rate<=50&distance_diff_rate<=10&ground_type==2 || distance_rate>=40&distance_rate<=50&distance_diff_rate<=10` | `` | t27:0.05 t9:0.005 | Very slightly increase velocity steadily when positioned toward the lead around halfway through the race. Also very slightly recover endurance if it's a dirt race. |
| 910501 | Hephaestus | 1 | 200 | 180 | 1 | 91050 | `phase>=2&is_finalcorner_laterhalf==1&order_rate<=75&order_rate>=40` | `` | t27:0.15 | Slightly increase velocity from midpack upon approaching the final straight late-race. |
| 910521 | 114th Time's the Charm | 1 | 200 | 180 | 1 | 91052 | `is_finalcorner==1&corner!=0&distance_diff_top>=7` | `` | t27:0.05 | Give max effort when far from the lead on the final corner, very slightly increasing velocity steadily for a duration proportional to distance from the lead. |
| 910561 | Bountiful Harvest | 1 | 200 | 180 | 1 | 91056 | `distance_rate>=50&order_rate>=40&overtake_target_time>=2` | `` | t27:0.15 | Slightly increase velocity with a surge of fortune when pressured by another runner toward the back in the second half of the race. |
| 910581 | Spooky, Scary, Happy | 1 | 200 | 180 | 1 | 91058 | `is_last_straight_onetime==1&order_rate<=40` | `` | t27:0.15 t21:-0.025 t21:-0.025 | Slightly increase velocity and very minimally intimidate up to 2 runners ahead and up to 2 runners behind when positioned toward the front upon entering the final straight. |
| 910591 | Wherever This Wonder Leads | 1 | 200 | 180 | 1 | 91059 | `distance_rate>=60&slope==2&phase==1&order_rate>=40&order_rate<=80&remain_distance>=500` | `` | t27:0.15 | If positioned midpack on a downhill just before late-race and there's a large distance left to the finish, slightly increase velocity. |
| 910601 | Go☆Go☆Goal! | 1 | 200 | 180 | 1 | 91060 | `is_finalcorner==1&corner==0&order_rate>=40&order_rate<=70&popularity>=4 || is_finalcorner==1&corner==0&order_rate>=40&order_rate<=70&popularity<4` | `is_finalcorner==1&change_order_onetime<0 || is_finalcorner==1&change_order_onetime<0` | t27:0.15 | If the user passed another runner on the final corner or later, slightly increase velocity from the midpack onward on the final straight. If the user isn't one of the top favorites, keep steadily increasing velocity slightly. |
| 910611 | Louder! Tracen Cheer! | 1 | 200 | 180 | 1 | 91061 | `is_finalcorner==1&corner==0` | `distance_rate>=50&order_rate_out70_continue==1&temptation_count==0` | t31:0.2 | If the user stayed toward the very back during the first half of the race without being rushed, slightly increase acceleration on the final straight. |
| 910671 | Rain Cloud Bolt | 1 | 200 | 180 | 1 | 91067 | `distance_rate>=40&distance_rate<=50&order_rate>=40&order_rate<=80` | `` | t27:0.15 t9:0.005 | Slightly increase velocity and very slightly recover endurance when positioned midpack around halfway through the race. |
| 910681 | Bring on the Banquet! | 1 | 200 | 180 | 1 | 91068 | `phase>=2&corner!=0&remain_distance>=600&order<=3` | `` | t22:0.15 t31:0.05 | Slightly surge ahead for a moderate duration and very minimally increase acceleration when positioned toward the front on a late-race corner far from the finish. |
| 920011 | Dreams Donned with Pride! | 1 | 200 | 180 | 1 | 92001 | `phase>=2&is_finalcorner==1&corner!=0&is_activate_any_skill==1 || phase>=2&is_finalcorner==1&corner!=0&is_activate_any_skill==1` | `track_id==10005` | t27:0.25 | If the user activates another skill on the final corner late-race, very slightly increase velocity. If racing at Nakayama Racecourse, moderately increase velocity instead. |
| 920131 | Your Smile Sparkles as the Waves | 1 | 200 | 180 | 1 | 92013 | `distance_rate>=50&order_rate<=40` | `` | t27:0.035 | When positioned in the front part of the pack in the second half of the race, start a long spurt based on remaining endurance, minimally increasing velocity continuously. |
| 200014 | Right-Handed Demon | 2 | 130 | 461 | 0 | 20001 | `rotation==1` | `` | t1:60 t3:60 | Increase proficiency in right-handed tracks, increasing Speed and Power. |
| 200064 | Yodo Invicta | 2 | 130 | 461 | 0 | 20006 | `track_id==10008` | `` | t2:60 t5:60 t1:60 | Increase performance at Kyoto Racecourse, increasing Stamina, Wit, and Speed. |
| 200154 | Firm Course Menace | 2 | 130 | 461 | 0 | 20015 | `ground_condition==1` | `` | t3:60 t1:60 | Increase performance on firm ground, boosting Power and Speed. |
| 200174 | Spring Spectacle | 2 | 130 | 461 | 0 | 20017 | `season==1@season==5` | `` | t1:60 t3:60 | Increase performance in spring, boosting Speed and Power. |
| 200194 | Fall Frenzy | 2 | 130 | 461 | 0 | 20019 | `season==3` | `` | t1:60 t3:60 | Increase performance in fall, boosting Speed and Power. |
| 200331 | Professor of Curvature | 2 | 180 | 508 | 1 | 20033 | `all_corner_random==1` | `` | t27:0.35 | Increase velocity on a corner with skilled turning. |
| 200341 | Corner Connoisseur | 2 | 180 | 508 | 1 | 20034 | `all_corner_random==1` | `` | t31:0.4 | Increase acceleration on a corner with masterful turning. |
| 200351 | Swinging Maestro | 2 | 170 | 508 | 1 | 20035 | `corner_random==1@corner_random==2@corner_random==3@corner_random==4` | `` | t9:0.055 | Recover endurance on a corner with efficient turning. |
| 200361 | Beeline Burst | 2 | 170 | 508 | 1 | 20036 | `straight_random==1` | `` | t27:0.35 | Increase velocity on a straight. |
| 200371 | Rushing Gale! | 2 | 170 | 508 | 1 | 20037 | `straight_random==1` | `` | t31:0.4 t27:0.15 | Increase acceleration and slightly increase velocity on a straight. |
| 200381 | Breath of Fresh Air | 2 | 170 | 508 | 1 | 20038 | `phase==1&corner==0` | `` | t9:0.055 | Recover endurance on a mid-race straight. |
| 200431 | Concentration | 2 | 140 | 394 | 1 | 20043 | `always==1` | `` | t10:0.4 | Decrease time lost to slow starts. |
| 200441 | Iron Will | 2 | 160 | 508 | 1 | 20044 | `phase<=1&accumulatetime>=5&blocked_front_continuetime>=1` | `` | t9:0.055 t28:0.035 | When the way ahead is jammed early or mid-race, draw on firm willpower to recover endurance and increase navigation. |
| 200451 | Center Stage | 2 | 120 | 334 | 1 | 20045 | `phase_random==0` | `` | t28:0.045 | Greatly increase navigation early-race. |
| 200461 | It's On! | 2 | 170 | 508 | 1 | 20046 | `phase==1&change_order_onetime<0` | `` | t27:0.35 | Increase velocity when passing another runner mid-race. |
| 200471 | Indomitable | 2 | 170 | 508 | 1 | 20047 | `phase==1&change_order_onetime>0` | `` | t9:0.055 | Recover endurance when passed by another runner mid-race. |
| 200481 | Unruffled | 2 | 170 | 508 | 1 | 20048 | `phase==1&is_surrounded==1` | `` | t9:0.055 | Recover endurance when surrounded mid-race. |
| 200491 | No Stopping Me! | 2 | 150 | 394 | 1 | 20049 | `infront_near_lane_time>=1&is_lastspurt==1&hp_per>=1` | `` | t31:0.4 t28:0.025 | Increase maneuverability when the way ahead is blocked in the last spurt. |
| 200501 | Lane Legerdemain | 2 | 120 | 334 | 1 | 20050 | `phase_random==2` | `` | t28:0.035 | Increase navigation late-race. |
| 200511 | In Body and Mind | 2 | 170 | 508 | 1 | 20051 | `is_lastspurt==1&phase_firsthalf_random==3` | `` | t27:0.35 | Increase velocity in the last spurt. |
| 200531 | Taking the Lead | 2 | 120 | 334 | 1 | 20053 | `running_style==1&phase==0` | `` | t31:0.4 | Increase ability to go to the front early-race. (Front Runner) |
| 200541 | Escape Artist | 2 | 180 | 508 | 1 | 20054 | `running_style==1&phase_random==1&order_rate<=50` | `` | t27:0.35 | Increase ability to go to the front mid-race. (Front Runner) |
| 200551 | Unrestrained | 2 | 180 | 508 | 1 | 20055 | `running_style==1&is_finalcorner_random==1&order==1` | `` | t31:0.4 | Increase ability to keep the lead on the final corner. (Front Runner) |
| 200561 | Calm and Collected | 2 | 180 | 508 | 1 | 20056 | `running_style==2&phase_laterhalf_random==0&order_rate<=50` | `` | t9:0.055 | Decrease fatigue upon approaching mid-race. (Pace Chaser) |
| 200571 | Race Planner | 2 | 180 | 508 | 1 | 20057 | `running_style==2&phase_random==1&order_rate<=50` | `` | t9:0.055 | Decrease fatigue mid-race. (Pace Chaser) |
| 200581 | Speed Star | 2 | 180 | 508 | 1 | 20058 | `running_style==2&is_finalcorner_random==1&order_rate<=50` | `` | t27:0.35 | Increase ability to break out of the pack on the final corner. (Pace Chaser) |
| 200591 | Fast & Furious | 2 | 180 | 508 | 1 | 20059 | `running_style==3&phase_random==1&order_rate>=40` | `` | t27:0.35 | Increase velocity when positioned midpack or further back mid-race. (Late Surger) |
| 200601 | On Your Left! | 2 | 180 | 508 | 1 | 20060 | `running_style==3&phase_firsthalf_random==2&order_rate>=40` | `` | t31:0.4 | Increase acceleration when positioned midpack or further back in the early part of late-race. (Late Surger) |
| 200611 | Rising Dragon | 2 | 180 | 508 | 1 | 20061 | `running_style==3&is_finalcorner==1&corner!=0&is_behind_in==1&change_order_onetime<0` | `` | t27:0.35 | Increase velocity when passing another runner on the outside on the final corner. (Late Surger) |
| 200621 | Sleeping Lion | 2 | 180 | 508 | 1 | 20062 | `running_style==4&phase_random==1&distance_diff_rate>=75` | `` | t9:0.055 | Decrease fatigue mid-race. (End Closer) |
| 200631 | Sturm und Drang | 2 | 180 | 508 | 1 | 20063 | `running_style==4&phase_firsthalf_random==3&is_lastspurt==1` | `phase==2&distance_diff_rate>=50` | t27:0.35 | Increase velocity during the last spurt when positioned toward the back late-race. (End Closer) |
| 200641 | Encroaching Shadow | 2 | 180 | 508 | 1 | 20064 | `running_style==4&is_lastspurt==1&corner==0` | `` | t31:0.4 | Increase acceleration on a straight in the last spurt. (End Closer) |
| 200651 | Turbo Sprint | 2 | 160 | 508 | 1 | 20065 | `distance_type==1&phase_random==2` | `` | t31:0.4 | Increase acceleration late-race. (Sprint) |
| 200671 | Blinding Flash | 2 | 160 | 508 | 1 | 20067 | `distance_type==1&phase_random==2&order_rate>50` | `` | t27:0.35 t31:0.1 | Increase spurting ability when positioned toward the back late-race. (Sprint) |
| 200681 | Mile Maven | 2 | 160 | 508 | 1 | 20068 | `distance_type==2&phase_laterhalf_random==0&order_rate<=50` | `` | t27:0.35 | Widen the margin when positioned toward the front upon approaching mid-race. (Mile) |
| 200691 | Keen Eye | 2 | 160 | 508 | 1 | 20069 | `distance_type==2&phase_laterhalf_random==0&order_rate>50` | `` | t9:0.055 t21:-0.2 | Decrease fatigue, then moderately decrease velocity of runners ahead when positioned toward the back upon approaching mid-race. (Mile) |
| 200701 | Furious Feat | 2 | 160 | 508 | 1 | 20070 | `distance_type==2&phase_random==2&order_rate>50` | `` | t31:0.4 | Increase passing ability when positioned toward the back late-race. (Mile) |
| 200711 | Trackblazer | 2 | 160 | 508 | 1 | 20071 | `distance_type==3&phase_random==1&order<=3` | `` | t9:0.055 | Decrease fatigue when positioned toward the front mid-race. (Medium) |
| 200721 | Killer Tunes | 2 | 160 | 508 | 1 | 20072 | `distance_type==3&phase_random==1&order_rate<=50` | `` | t27:0.35 | Increase positioning ability when positioned toward the front mid-race. (Medium) |
| 200731 | Unyielding | 2 | 160 | 508 | 1 | 20073 | `distance_type==3&is_finalcorner==1&overtake_target_time>=2` | `` | t27:0.35 t31:0.1 | Increase velocity and very slightly increase acceleration when pressured on the final corner or later. (Medium) |
| 200741 | Cooldown | 2 | 160 | 508 | 1 | 20074 | `distance_type==4&phase_random==1` | `` | t9:0.055 | Take a breather and decrease fatigue mid-race. (Long) |
| 200751 | Innate Experience | 2 | 160 | 508 | 1 | 20075 | `distance_type==4&is_finalcorner==1&corner!=0&lane_type==0` | `` | t27:0.35 | Increase velocity when near the inner rail on the final corner. (Long) |
| 200761 | Adrenaline Rush | 2 | 160 | 508 | 1 | 20076 | `distance_type==4&hp_per<=30` | `` | t9:0.055 t27:0.35 | When endurance is running low, rekindle determination and increase velocity. (Long) |
| 200772 | Tantalizing Trick | 2 | 140 | 508 | 1 | 20077 | `phase==1&order_rate<=50&temptation_opponent_count_behind>=1` | `` | t9:-0.03 | Increase fatigue for rushed runners behind when positioned toward the front mid-race. |
| 200963 | Shocking Flash | 2 | 150 | 508 | 1 | 20096 | `distance_type==1&straight_random==1` | `` | t27:0.35 | Increase velocity on a straight. (Sprint) |
| 200981 | Staggering Lead | 2 | 170 | 508 | 1 | 20098 | `distance_type==1&phase==1&bashin_diff_behind>=3&order==1` | `` | t27:0.35 | Increase ability to maintain the lead when leading by a large margin mid-race. (Sprint) |
| 200991 | Plan X | 2 | 160 | 508 | 1 | 20099 | `distance_type==1&phase_laterhalf_random==1&order>=2&order_rate<=50` | `` | t31:0.4 | Increase passing ability when positioned toward the front upon approaching late-race. (Sprint) |
| 201001 | Perfect Prep! | 2 | 140 | 394 | 1 | 20100 | `distance_type==1&phase_random==1` | `` | t28:0.035 t31:0.3 | Prepare to make for the finish line for a medium duration mid-race. (Sprint) |
| 201011 | Adored by All | 2 | 170 | 508 | 1 | 20101 | `distance_type==1&phase_random==0&order_rate<=50&accumulatetime>=5` | `` | t21:-0.25 | Intimidate runners behind when positioned toward the front early-race. (Sprint) |
| 201021 | You've Got No Shot | 2 | 170 | 508 | 1 | 20102 | `distance_type==1&phase_random==0&order_rate>50&accumulatetime>=5` | `` | t9:-0.03 t31:-0.2 | Cause panic in and moderately dull movement for runners ahead when positioned toward the back early-race. (Sprint) |
| 201051 | Changing Gears | 2 | 160 | 508 | 1 | 20105 | `distance_type==2&phase_random==1&order_rate<=50` | `` | t27:0.35 | Increase passing ability when positioned toward the front mid-race. (Mile) |
| 201061 | Step on the Gas! | 2 | 160 | 508 | 1 | 20106 | `distance_type==2&distance_rate>=50&change_order_onetime<0` | `` | t31:0.4 | Increase acceleration when passing another runner in the second half of the race. (Mile) |
| 201071 | Big-Sisterly | 2 | 120 | 334 | 1 | 20107 | `distance_type==2&is_overtake==1&accumulatetime>=5` | `` | t27:0.35 | Increase passing ability. (Mile) |
| 201081 | Greed for Speed | 2 | 160 | 461 | 1 | 20108 | `distance_type==2&phase_random==1&order<=3` | `` | t21:-0.2 t27:0.25 | Moderately steal velocity from runners behind when positioned toward the front mid-race. (Mile) |
| 201091 | Battle Formation | 2 | 160 | 508 | 1 | 20109 | `distance_type==2&phase_random==0&order_rate>50&accumulatetime>=3` | `` | t31:-0.3 | Dull movement for runners ahead when positioned toward the back early-race. (Mile) |
| 201103 | Flash Forward | 2 | 150 | 508 | 1 | 20110 | `distance_type==3&straight_random==1` | `` | t27:0.35 | Increase velocity on a straight. (Medium) |
| 201113 | Refraction Arc | 2 | 150 | 508 | 1 | 20111 | `distance_type==3&all_corner_random==1` | `` | t27:0.35 | Increase velocity on corners. (Medium) |
| 201121 | Clairvoyance | 2 | 110 | 334 | 1 | 20112 | `distance_type==3&phase_random==0` | `` | t8:15 | Widen field of view with heightened observation early-race. (Medium) |
| 201131 | Lightning Step | 2 | 140 | 394 | 1 | 20113 | `distance_type==3&phase_random==1` | `` | t28:0.035 t31:0.3 | Avoid becoming surrounded for a medium duration mid-race. (Medium) |
| 201141 | Miraculous Step | 2 | 160 | 508 | 1 | 20114 | `distance_type==3&is_move_lane==1&accumulatetime>=10@distance_type==3&is_move_lane==2&accumulatetime>=10` | `` | t9:0.055 | Decrease fatigue when moving sideways. (Medium) |
| 201151 | Dominator | 2 | 160 | 508 | 1 | 20115 | `distance_type==3&phase_random==2&order_rate>50` | `` | t21:-0.25 | Decrease velocity of runners ahead when positioned toward the back late-race. (Medium) |
| 201161 | Mystifying Murmur | 2 | 160 | 508 | 1 | 20116 | `distance_type==3&phase==1&blocked_front_continuetime>=1` | `` | t9:-0.03 | Disturb runners directly ahead mid-race. (Medium) |
| 201173 | Blast Forward | 2 | 150 | 508 | 1 | 20117 | `distance_type==4&straight_random==1` | `` | t27:0.35 | Increase velocity on a straight. (Long) |
| 201191 | Vanguard Spirit | 2 | 160 | 508 | 1 | 20119 | `distance_type==4&phase_random==1&bashin_diff_behind>=1&order==1` | `` | t27:0.35 | Increase ability to maintain the lead when leading by a fair margin mid-race. (Long) |
| 201201 | VIP Pass | 2 | 160 | 508 | 1 | 20120 | `distance_type==4&is_overtake==1&accumulatetime>=5` | `` | t9:0.055 | Decrease fatigue when determined to pass another runner. (Long) |
| 201211 | Overwhelming Pressure | 2 | 160 | 508 | 1 | 20121 | `distance_type==4&phase==2&change_order_onetime<0` | `` | t27:0.35 t31:0.1 | Increase velocity and very slightly increase acceleration after passing another runner late-race. (Long) |
| 201221 | Stamina Siphon | 2 | 160 | 461 | 1 | 20122 | `distance_type==4&phase_random==1&order>=5` | `` | t9:-0.01 t9:0.035 | Slightly steal endurance from runners ahead when positioned toward the back mid-race. (Long) |
| 201231 | Illusionist | 2 | 110 | 334 | 1 | 20123 | `distance_type==4&phase_random==2` | `` | t8:-10 | Narrow the field of view for runners ahead late-race. (Long) |
| 201253 | Crescent Gale | 2 | 150 | 508 | 1 | 20125 | `running_style==1&all_corner_random==1` | `` | t27:0.35 | Increase velocity on a corner. (Front Runner) |
| 201261 | Sixth Sense | 2 | 110 | 334 | 1 | 20126 | `running_style==1&phase==0&blocked_front_continuetime>=1@running_style==1&phase==0&blocked_side_continuetime>=1` | `` | t28:0.035 t35:0.5 | Avoid becoming surrounded early-race. (Front Runner) |
| 201271 | Top Runner | 2 | 180 | 508 | 1 | 20127 | `running_style==1&phase<=1&change_order_onetime>0&accumulatetime>=5@running_style==1&phase<=1&blocked_side_continuetime>=2&accumulatetime>=5` | `` | t27:0.35 | Increase ability to pass or challenge another runner early-race or mid-race. (Front Runner) |
| 201281 | Restless | 2 | 180 | 508 | 1 | 20128 | `running_style==1&slope==1&accumulatetime>=10` | `` | t9:0.055 | Reduce fatigue on an uphill. (Front Runner) |
| 201291 | Reignition | 2 | 180 | 508 | 1 | 20129 | `running_style==1&phase_random==2` | `` | t31:0.4 t9:-0.02 | Moderately expend endurance to increase acceleration late-race. (Front Runner) |
| 201331 | Technician | 2 | 120 | 334 | 1 | 20133 | `running_style==2&is_move_lane==1@running_style==2&is_move_lane==2` | `` | t31:0.3 | Moderately increase ability to navigate smoothly. (Pace Chaser) |
| 201341 | Determined Descent | 2 | 120 | 334 | 1 | 20134 | `running_style==2&down_slope_random==1` | `` | t31:0.3 | Moderately improve running on a downhill. (Pace Chaser) |
| 201351 | Gourmand | 2 | 180 | 508 | 1 | 20135 | `running_style==2&phase_random==1` | `` | t9:0.055 | Recover endurance mid-race. (Pace Chaser) |
| 201361 | Shatterproof | 2 | 120 | 334 | 1 | 20136 | `running_style==2&phase_random==1&order_rate>40` | `` | t31:0.3 | Moderately increase acceleration when positioned toward the back mid-race. (Pace Chaser) |
| 201371 | Dazzling Disorientation | 2 | 110 | 334 | 1 | 20137 | `running_style==2&phase_random==2&order_rate<=50` | `` | t8:-5 | Moderately narrow the field of view for runners behind when positioned toward the front late-race. (Pace Chaser) |
| 201383 | Sharp Streak | 2 | 150 | 508 | 1 | 20138 | `running_style==3&straight_random==1` | `` | t27:0.35 | Increase velocity on a straight. (Late Surger) |
| 201393 | Sharp Arc | 2 | 150 | 508 | 1 | 20139 | `running_style==3&all_corner_random==1` | `` | t27:0.35 | Increase velocity on a corner. (Late Surger) |
| 201401 | Hard Worker | 2 | 120 | 334 | 1 | 20140 | `running_style==3&is_overtake==1&accumulatetime>=5` | `` | t31:0.3 | Moderately increase acceleration for a medium duration when trying to pass another runner. (Late Surger) |
| 201411 | 15,000,000 CC | 2 | 120 | 334 | 1 | 20141 | `running_style==3&up_slope_random==1` | `` | t27:0.35 | Increase velocity on an uphill. (Late Surger) |
| 201421 | Relax | 2 | 180 | 508 | 1 | 20142 | `running_style==3&phase_random==1&order_rate>=40` | `` | t9:0.055 | Recover endurance when positioned midpack or further back mid-race. (Late Surger) |
| 201431 | The Bigger Picture | 2 | 120 | 334 | 1 | 20143 | `running_style==3&phase_random==1` | `` | t8:15 | Widen field of view with heightened observation mid-race. (Late Surger) |
| 201441 | All-Seeing Eyes | 2 | 180 | 508 | 1 | 20144 | `running_style==3&phase_random==2&order_rate>50` | `` | t9:-0.03 | Startle other runners late-race. (Late Surger) |
| 201453 | Moonlit Flash | 2 | 150 | 508 | 1 | 20145 | `running_style==4&straight_random==1` | `` | t27:0.35 | Increase velocity on straights. (End Closer) |
| 201471 | The Coast Is Clear! | 2 | 110 | 334 | 1 | 20147 | `running_style==4&is_move_lane==1@running_style==4&is_move_lane==2` | `` | t8:10 | Moderately widen field of view with situational awareness when moving sideways. (End Closer) |
| 201481 | Go-Home Specialist | 2 | 170 | 508 | 1 | 20148 | `running_style==4&slope==2&accumulatetime>=10` | `` | t9:0.055 | Reduce fatigue on a downhill. (End Closer) |
| 201491 | Serenity | 2 | 180 | 508 | 1 | 20149 | `running_style==4&infront_near_lane_time>=1&accumulatetime>=10` | `` | t9:0.055 | Relax and recover endurance when following directly behind a runner. (End Closer) |
| 201501 | Crusader | 2 | 110 | 334 | 1 | 20150 | `running_style==4&phase_random==2&order_rate>50` | `` | t8:15 | Widen field of view when positioned toward the back late-race. (End Closer) |
| 201511 | Petrifying Gaze | 2 | 180 | 508 | 1 | 20151 | `running_style==4&phase_random==2&order>=2` | `` | t21:-0.25 | Unnerve runners in focus late-race. (End Closer) |
| 201561 | Super Lucky Seven | 2 | 110 | 334 | 1 | 20156 | `random_lot==50&post_number==7` | `` | t1:60 t2:60 t3:60 | Good things may happen when in bracket 7. |
| 201592 | Superstan | 2 | 160 | 508 | 1 | 20159 | `near_count>=3&accumulatetime>=5` | `` | t27:0.35 | Increase velocity when close to many runners. |
| 201612 | Tail Nine | 2 | 180 | 508 | 1 | 20161 | `activate_count_middle>=3` | `` | t27:0.35 | Increase velocity after activating many skills mid-race. |
| 201652 | Perfect Spot! | 2 | 160 | 508 | 1 | 20165 | `infront_near_lane_time>=3&accumulatetime>=10` | `` | t27:0.35 | Reduce wind resistance when following directly behind a runner. |
| 201662 | See Ya Later! | 2 | 160 | 508 | 1 | 20166 | `behind_near_lane_time>=3&accumulatetime>=10` | `` | t27:0.35 | Increase velocity when followed by another runner directly behind for a long time. |
| 201671 | Trending in the Charts! | 2 | 180 | 508 | 1 | 20167 | `ground_type==2&phase==1&blocked_side_continuetime>=2` | `` | t27:0.35 | Increase velocity when engaged in a challenge mid-race. (Dirt) |
| 201681 | Lead the Charge! | 2 | 140 | 394 | 1 | 20168 | `ground_type==2&phase_random==2` | `` | t28:0.035 t31:0.3 | Prepare to aim for the front late-race. (Dirt) |
| 201691 | Lie in Wait | 2 | 180 | 508 | 1 | 20169 | `running_style==3&phase_laterhalf_random==0&order_rate>=40` | `` | t9:0.055 | Recover endurance when positioned midpack or further back upon approaching mid-race. (Late Surger) |
| 201701 | Come What May | 2 | 160 | 508 | 1 | 20170 | `distance_type==3&is_lastspurt==1&corner==0&order_rate>=20&order_rate<=60` | `` | t27:0.35 | Increase velocity when well-positioned on a straight in the last spurt. (Medium) |
| 201901 | Neck and Neck | 2 | 180 | 508 | 1 | 20190 | `running_style==2&phase_firsthalf_random==2&order_rate<=50` | `` | t31:0.4 | Increase acceleration when positioned toward the front in the early part of late-race. (Pace Chaser) |
| 202001 | Master of the Sands | 2 | 200 | 508 | 1 | 20200 | `ground_type==2&phase_random==1&order_rate>=50` | `` | t9:0.055 t27:0.35 | Recover endurance and increase velocity when positioned toward the back mid-race. (Dirt) |
| 202011 | Headliner | 2 | 160 | 508 | 1 | 20201 | `distance_type==4&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.35 | Increase velocity when positioned toward the front upon approaching late-race. (Long) |
| 202021 | Daring Strike | 2 | 180 | 508 | 1 | 20202 | `running_style==4&phase_random==1&order_rate>=50` | `` | t27:0.25 | Moderately increase velocity for a medium duration when positioned toward the back mid-race. (End Closer) |
| 202031 | Nothing Ventured | 2 | 120 | 334 | 1 | 20203 | `distance_rate_after_random==50` | `` | t27:0.45 t9:-1 | Greatly increase velocity in the second half of the race, but also greatly increase fatigue sometimes. |
| 202041 | In High Spirits | 2 | 160 | 508 | 1 | 20204 | `distance_type==1&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.35 | Increase velocity when positioned toward the front upon approaching late-race. (Sprint) |
| 202051 | Runaway | 2 | 200 | 370 | 0 | 20205 | `running_style==1` | `` | t6:0 | Attempt to gain an especially large lead and keep it until the finish. (Front Runner) |
| 202061 | Best in Japan | 2 | 360 | 508 | 1 | 20206 | `distance_type==4&is_finalcorner_random==1` | `` | t27:0.35 | Everyone's expectations strongly inspire the user, increasing velocity on the final corner. (Long) |
| 202071 | Of Calm Mind | 2 | 170 | 508 | 1 | 20207 | `distance_type==4&phase_firsthalf_random==1&order_rate>=40&order_rate<=80` | `` | t9:0.075 t21:-0.15 | Slightly decrease velocity and greatly recover endurance when positioned midpack in the early part of mid-race. (Long) |
| 202081 | From the Brink | 2 | 160 | 508 | 1 | 20208 | `distance_type==3&phase_firsthalf_random==2&order_rate>=40` | `` | t31:0.4 | Increase acceleration when positioned midpack or further back in the early part of late-race. (Medium) |
| 202091 | Burning Soul | 2 | 160 | 508 | 1 | 20209 | `distance_type==3&phase==1&order_rate<=80&order_rate>=30&blocked_side_continuetime>=2` | `` | t27:0.35 t9:0.035 | Moderately recover endurance and increase velocity when engaging in a challenge midpack mid-race. (Medium) |
| 202101 | Elated | 2 | 160 | 508 | 1 | 20210 | `distance_type==3&phase_random==1&order_rate>=50` | `` | t27:0.35 | When positioned toward the back mid-race, increase velocity. (Medium) |
| 202111 | Full of Vigor | 2 | 160 | 508 | 1 | 20211 | `distance_type==2&is_finalcorner_random==1&order_rate>=50` | `` | t27:0.35 | When positioned toward the back on the final corner, increase velocity. (Mile) |
| 202121 | Dauntless | 2 | 180 | 508 | 1 | 20212 | `running_style==3&distance_rate_after_random==50&order_rate>=30&order_rate<=80` | `` | t27:0.35 t31:0.1 | When positioned in the midpack during the second half of the race, increase velocity and very slightly increase acceleration. (Late Surger) |
| 202131 | Wild Wind | 2 | 160 | 508 | 1 | 20213 | `distance_type==3&phase_random==1&order<=3` | `` | t27:0.35 t21:-0.15 | When positioned toward the front mid-race, increase velocity and slightly decrease the velocity of runners behind the user. (Medium) |
| 202151 | Keep Going! | 2 | 160 | 508 | 1 | 20215 | `running_style==3&phase_random==1` | `` | t27:0.45 t9:-0.02 | Moderately expend endurance to greatly increase velocity mid-race. (Late Surger) |
| 202171 | Master of Declines | 2 | 170 | 508 | 1 | 20217 | `down_slope_random==1` | `` | t27:0.35 | Increase velocity on a downhill. |
| 202191 | Heart All Set | 2 | 170 | 508 | 1 | 20219 | `is_badstart==0&running_style==2&distance_type==4&phase_firsthalf_random==1` | `` | t9:0.075 | If the skill user began the race without a late start, greatly recover endurance in the early part of mid-race. (Pace, Long) |
| 202261 | Chance of Victory | 2 | 180 | 508 | 1 | 20226 | `ground_type==2&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.35 | Increase velocity when positioned toward the front upon approaching late-race. (Dirt) |
| 202271 | Can't Keep Me Down | 2 | 180 | 508 | 1 | 20227 | `ground_type==2&phase_random==1&order_rate>=50` | `` | t27:0.35 | Increase velocity when positioned toward the back mid-race. (Dirt) |
| 202281 | Full Speed! | 2 | 180 | 508 | 1 | 20228 | `ground_type==2&phase_random==3&order_rate<=50&is_lastspurt==1` | `` | t27:0.35 | Increase velocity when positioned toward the front in the last spurt. (Dirt) |
| 202291 | Crystal Clear | 2 | 150 | 508 | 1 | 20229 | `ground_type==2&order_rate>=50&activate_count_heal>=1&distance_rate<=42&phase==1` | `` | t27:0.35 | Increase velocity when positioned toward the back in the early part of mid-race after recovering endurance with a skill. (Dirt) |
| 202301 | Dancer in the Dirt | 2 | 160 | 508 | 1 | 20230 | `ground_type==2&accumulatetime>=5&infront_near_lane_time>=3` | `` | t27:0.35 | Increase velocity when following directly behind a runner. (Dirt) |
| 202311 | Be the Center! | 2 | 180 | 508 | 1 | 20231 | `ground_type==2&phase_random==2&order_rate<=50` | `` | t31:0.4 | Increase acceleration when positioned toward the front late-race. (Dirt) |
| 202321 | Run Like Crazy! | 2 | 180 | 508 | 1 | 20232 | `ground_type==2&phase_random==2&order_rate>=50` | `` | t31:0.4 | Increase acceleration when positioned midpack or further back late-race. (Dirt) |
| 202331 | Strong Steps | 2 | 120 | 461 | 0 | 20233 | `ground_type==2&base_power>=1200 || ground_type==2&base_power>=1000&base_power<1200` | `` | t1:80 | Increase Speed when the Power attribute exceeds a certain amount. If Power greatly exceeds that amount, increase Speed greatly instead. (Dirt) |
| 202341 | Maestro of the Mud | 2 | 130 | 461 | 0 | 20234 | `ground_type==2&ground_condition==3@ground_type==2&ground_condition==4` | `` | t1:60 t3:60 | Increase performance on soft and heavy ground, increasing Speed and Power. (Dirt) |
| 202351 | Dust Cloud Idol | 2 | 120 | 461 | 1 | 20235 | `ground_type==2&accumulatetime>=10&phase==0&order<=1&bashin_diff_behind<=1` | `` | t21:-0.25 | Decrease the velocity of a runner directly behind the skill user when leading early-race. (Dirt) |
| 202361 | Catch 'Em Off Guard | 2 | 180 | 508 | 1 | 20236 | `ground_type==2&distance_rate>=50&is_other_character_activate_advantage_skill==9` | `` | t21:-0.25 | Intimidate a runner who used a recovery skill in the second half of the race. (Dirt) |
| 202371 | Unstoppable | 2 | 180 | 508 | 1 | 20237 | `phase_random==1&running_style==2` | `` | t27:0.35 | Increase velocity mid-race. (Pace Chaser) |
| 202381 | Breakin' Ahead | 2 | 180 | 508 | 1 | 20238 | `phase_random==1&running_style==4&order_rate>=75` | `` | t27:0.35 t28:0.035 | Increase velocity and increase navigation when positioned around the very back mid-race. (End Closer) |
| 202391 | Givin' It 1000% | 2 | 180 | 508 | 1 | 20239 | `phase_firsthalf_random==1&running_style==1` | `` | t27:0.45 t9:-0.04 | Greatly expend endurance and greatly increase velocity in the early part of mid-race. (Front Runner) |
| 202401 | Lightning Surge | 2 | 180 | 508 | 1 | 20240 | `distance_type==1&phase>=2&order_rate>=50&is_overtake==1@distance_type==2&phase>=2&order_rate>=50&is_overtake==1` | `` | t31:0.4 | Increase acceleration when trying to pass another runner from the back late-race. (Sprint/Mile) |
| 202411 | Ambitious Breeze | 2 | 180 | 508 | 1 | 20241 | `running_style==2&order>=2&distance_diff_top<=5&distance_rate>=60&phase==1` | `` | t27:0.25 | Moderately increase velocity for a medium duration when positioned 2nd or later and within 2 lengths of the lead just before late-race. (Pace Chaser) |
| 202421 | Claw Forward | 2 | 180 | 508 | 1 | 20242 | `distance_type==4&running_style==3&is_lastspurt==1&order_rate>=40` | `` | t31:0.4 t9:-0.02 | Moderately expend endurance to increase acceleration when positioned midpack or further back in the last spurt. (Late, Long) |
| 202431 | Solid Strike | 2 | 170 | 508 | 1 | 20243 | `distance_type==3&running_style==2&phase_laterhalf_random==1&distance_diff_top<=10` | `` | t27:0.25 t31:0.3 | Moderately increase velocity and acceleration upon approaching late-race when leading or within 4 lengths of the lead. (Pace, Medium) |
| 202441 | Risk-Maker | 2 | 180 | 508 | 0 | 20244 | `popularity<=3&random_lot==30 || popularity>=4&random_lot==60` | `` | t1:80 t3:80 t4:80 | Occasionally tap into untold inner strength, greatly increasing Speed, Power, and Guts. More likely to activate when skill user is unfavored. |
| 202451 | Top Gear | 2 | 180 | 508 | 1 | 20245 | `running_style==3&is_finalcorner==1&corner==0&order>=2&distance_diff_top<=10` | `` | t27:0.45 | Greatly increase velocity when positioned 2nd or further back within 4 lengths of the lead on the final straight. (Late Surger) |
| 202461 | Can't Even Catch My Shadow | 2 | 180 | 508 | 1 | 20246 | `running_style==1&is_finalcorner==1&corner==0&order==1&bashin_diff_behind<=1` | `` | t27:0.45 | Greatly increase velocity when leading on the final straight and there's another runner within 1 length behind. (Front Runner) |
| 202471 | Hot Pursuit | 2 | 180 | 508 | 1 | 20247 | `running_style==2&distance_rate>=50&is_overtake==1@running_style==3&distance_rate>=50&is_overtake==1` | `` | t27:0.35 | Increase velocity when trying to pass another runner in the second half of the race. (Pace/Late) |
| 202481 | Beast Mode | 2 | 180 | 508 | 1 | 20248 | `distance_type==4&running_style==2&phase==2` | `distance_diff_top<=10&distance_rate>=60&phase==1` | t31:0.4 | Increase acceleration late-race if the skill user led or was within 4 lengths of the lead just before late-race. (Pace, Long) |
| 202491 | Razor-Sharp Steps | 2 | 180 | 508 | 1 | 20249 | `running_style==4&phase_firsthalf_random==2` | `distance_rate>=66&order_rate_out50_continue==1&temptation_count==0` | t31:0.4 | Increase acceleration in the early part of late-race if the skill user stayed toward the back without rushing until the start of late-race. (End Closer) |
| 202501 | Reckless Charge | 2 | 180 | 508 | 1 | 20250 | `distance_type==2&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.35 | Increase velocity when positioned toward the front upon approaching late-race. (Mile) |
| 210011 | Burning Spirit SPD | 2 | 200 | 633 | 1 | 21001 | `phase_random==1` | `` | t27:0.35 | Burn bright with team spirit, increasing velocity in proportion to the total Speed of racing team members mid-race. |
| 210021 | Burning Spirit STA | 2 | 200 | 633 | 1 | 21002 | `phase_random==1` | `` | t9:0.055 | Burn bright with team spirit, recovering endurance in proportion to the total Stamina of racing team members mid-race. |
| 210031 | Burning Spirit PWR | 2 | 200 | 633 | 1 | 21003 | `phase_random==2` | `` | t31:0.4 | Burn bright with team spirit, increasing acceleration in proportion to the total Power of racing team members late-race. |
| 210041 | Burning Spirit GUTS | 2 | 200 | 633 | 1 | 21004 | `phase_random==2` | `` | t27:0.25 t31:0.3 | Burn bright with team spirit, increasing vigor in proportion to the total Guts of racing team members late-race. |
| 210051 | Burning Spirit WIT | 2 | 200 | 633 | 1 | 21005 | `phase_random==0` | `` | t28:0.035 t8:15 | Burn bright with team spirit, increasing strategic navigation for a medium duration in proportion to the total Wit of racing team members early-race. |
| 210061 | Radiant Star | 2 | 200 | 633 | 1 | 21006 | `distance_rate_after_random==50` | `` | t27:0.25 t31:0.3 t9:0.035 | Control breathing and kick forward in the second half of the race. Effect is increased in proportion to number of career wins. |
| 210071 | I Wanna Win with You | 2 | 200 | 633 | 1 | 21007 | `distance_rate_after_random==50&order_rate<=65` | `` | t27:0.35 t31:0.2 | Increase velocity and slightly increase acceleration when positioned toward the front in the second half of the race. Increase this skill's effectiveness based on the user's number of fans. |
| 210081 | Past My Limits | 2 | 200 | 633 | 1 | 21008 | `is_lastspurt==1&phase_random==3` | `` | t27:0.35 | Increase velocity in the last spurt. Increase this skill's effectiveness based on the value of the user's highest attribute. |
| 10071 | Warning Shot! | 3 | 0 | 240 | 0 | 10007 | `distance_rate>=50&distance_rate<=60&order_rate>50` | `` | t27:0.15 | Slightly increase velocity with a long spurt starting halfway through the race. |
| 10081 | Xceleration | 3 | 0 | 240 | 0 | 10008 | `order>=3&order_rate<=50&remain_distance<=200&bashin_diff_infront<=1@order>=3&order_rate<=50&remain_distance<=200&bashin_diff_behind<=1` | `` | t27:0.25 | Become stronger at challenging rivals and moderately increase velocity when positioned toward the front with 200m or less remaining. |
| 10091 | Red Ace | 3 | 0 | 240 | 0 | 10009 | `distance_rate>=50&order==1&bashin_diff_behind<=1@distance_rate>=50&order==2&is_overtake==1` | `` | t27:0.15 t31:0.2 | Slightly swell with the determination to be number one when positioned toward the front in the second half of the race. |
| 10111 | Focused Mind | 3 | 0 | 240 | 0 | 10011 | `is_finalcorner==1&corner==0&change_order_onetime<0&order>=3` | `` | t27:0.25 | Moderately increase velocity with a strong turn of foot when passing another runner toward the back on the final straight. |
| 10141 | Corazón ☆ Ardiente | 3 | 0 | 240 | 0 | 10014 | `is_finalcorner==1&corner==0&hp_per>=30&order<=2` | `` | t27:0.15 t31:0.2 | Slightly hang on to the advantage when positioned toward the front with energy to spare on the final straight. |
| 10181 | Empress's Pride | 3 | 0 | 240 | 0 | 10018 | `is_finalcorner==1&corner!=0&order>=3&change_order_onetime<0` | `` | t27:0.25 | Moderately increase velocity with the stride of an empress when passing another runner from midpack or further back on the final corner. |
| 10241 | 1st Place Kiss☆ | 3 | 0 | 240 | 0 | 10024 | `is_finalcorner==1&blocked_side_continuetime>=2&order<=3` | `` | t27:0.15 t31:0.2 | Slightly increase ability to break out of the pack on the straight after engaging in a challenge toward the front on the final corner or later. |
| 10271 | Feel the Burn! | 3 | 0 | 240 | 0 | 10027 | `phase>=2&corner!=0&order_rate>=65&order_rate<=70` | `` | t31:0.3 | Moderately increase acceleration in an attempt to move up on a corner late-race. |
| 10321 | Introduction to Physiology | 3 | 0 | 240 | 0 | 10032 | `distance_rate>=50&corner!=0&order>=3&order_rate<=40` | `` | t9:0.035 t27:0.15 | Moderately recover endurance and slightly increase velocity for a moderate duration when sitting off the pace on a corner in the second half of the race. |
| 10351 | V Is for Victory! | 3 | 0 | 240 | 0 | 10035 | `is_finalcorner==1&corner==0&order<=5` | `is_finalcorner==1&blocked_side_continuetime>=2` | t27:0.25 | Moderately increase velocity with winning ambition when positioned toward the front on the final straight after engaging in a challenge on the final corner or later. |
| 10411 | Class Rep + Speed = Bakushin | 3 | 0 | 240 | 0 | 10041 | `distance_rate>=50&order<=3&blocked_side_continuetime>=2` | `` | t27:0.25 | Moderately increase velocity with BAKUSHIN power when engaged in a challenge toward the front in the second half of the race. |
| 10451 | Clear Heart | 3 | 0 | 240 | 0 | 10045 | `phase_random==1&order>=2&order_rate<=40` | `` | t9:0.055 | Recover endurance when well-positioned mid-race. |
| 10521 | Super-Duper Stoked | 3 | 0 | 240 | 0 | 10052 | `is_finalcorner==1&corner!=0&order_rate>50&near_count>=1` | `` | t9:0.035 | Moderately recover endurance with a glance at nearby runners when positioned toward the back on the final corner. |
| 10561 | Luck Be with Me! | 3 | 0 | 240 | 0 | 10056 | `phase>=2&order>=3&blocked_front==1` | `` | t27:0.25 t31:0.1 | Moderately clear a path forward with the power of divination when the way ahead is jammed late-race. |
| 10601 | I Can Win Sometimes, Right? | 3 | 0 | 240 | 0 | 10060 | `phase>=2&order==3&bashin_diff_behind<=1` | `` | t27:0.25 | Moderately increase velocity with an arousal of fighting spirit when positioned 3rd and about to lose late-race. |
| 10611 | Call Me King | 3 | 0 | 240 | 0 | 10061 | `temptation_count==0&remain_distance<=201&remain_distance>=199&order>=4&order_rate<=70` | `` | t27:0.35 | Increase velocity in a true display of skill with 200m remaining after racing calmly. |
| 10621 | Ready, Go! | 3 | 0 | 240 | 0 | 10062 | `distance_rate>=50&phase==1&order>=3&order_rate<=70` | `` | t9:0.035 t27:0.15 | Moderately recover endurance and slightly increase velocity with newfound resolve when in midpack around halfway through the race. |
| 100071 | Anchors Aweigh! | 4 | 0 | 340 | 0 | 10007 | `distance_rate>=50&distance_rate<=60&order_rate>50` | `` | t27:0.25 | Moderately increase velocity steadily with a long spurt starting halfway through the race. |
| 100081 | Cut and Drive! | 4 | 0 | 340 | 0 | 10008 | `order>=3&order_rate<=50&remain_distance<=200&bashin_diff_infront<=1@order>=3&order_rate<=50&remain_distance<=200&bashin_diff_behind<=1` | `` | t27:0.35 | Become stronger at challenging rivals and increase velocity when positioned toward the front with 200m or less remaining. |
| 100091 | Resplendent Red Ace | 4 | 0 | 340 | 0 | 10009 | `distance_rate>=50&order==1&bashin_diff_behind<=1@distance_rate>=50&order==2&is_overtake==1` | `` | t27:0.25 t31:0.3 | Swell with the determination to be number one when positioned toward the front in the second half of the race. |
| 100111 | Where There's a Will, There's a Way | 4 | 0 | 340 | 0 | 10011 | `is_finalcorner==1&corner==0&change_order_onetime<0&order>=3` | `` | t27:0.35 | Increase velocity with a strong turn of foot when passing another runner toward the back on the final straight. |
| 100141 | Victoria por plancha ☆ | 4 | 0 | 340 | 0 | 10014 | `is_finalcorner==1&corner==0&hp_per>=30&order<=2` | `` | t27:0.25 t31:0.3 | Hang onto the advantage when positioned toward the front with energy to spare on the final straight. |
| 100181 | Blazing Pride | 4 | 0 | 340 | 0 | 10018 | `is_finalcorner==1&corner!=0&order>=3&change_order_onetime<0` | `` | t27:0.35 | Increase velocity with the stride of an empress when passing another runner from midpack or further back on the final corner. |
| 100241 | Flashy☆Landing | 4 | 0 | 340 | 0 | 10024 | `is_finalcorner==1&blocked_side_continuetime>=2&order<=3` | `` | t27:0.25 t31:0.3 | Increase ability to break out of the pack on the straight after engaging in a challenge toward the front on the final corner or later. |
| 100271 | Let's Pump Some Iron! | 4 | 0 | 340 | 0 | 10027 | `phase>=2&corner!=0&order_rate>=65&order_rate<=70` | `` | t31:0.4 | Increase acceleration in an attempt to move up on a corner late-race. |
| 100321 | U=ma2 | 4 | 0 | 340 | 0 | 10032 | `distance_rate>=50&corner!=0&order>=3&order_rate<=40` | `` | t9:0.055 t27:0.25 | Recover endurance and moderately increase velocity for a moderate duration when sitting off the pace on a corner in the second half of the race. |
| 100351 | Our Ticket to Win! | 4 | 0 | 340 | 0 | 10035 | `is_finalcorner==1&corner==0&order<=5` | `is_finalcorner==1&blocked_side_continuetime>=2` | t27:0.35 | Increase velocity with winning ambition when positioned toward the front on the final straight after engaging in a challenge on the final corner or later. |
| 100411 | Genius x Bakushin = Victory | 4 | 0 | 340 | 0 | 10041 | `distance_rate>=50&order<=3&blocked_side_continuetime>=2` | `` | t27:0.35 | Increase velocity with BAKUSHIN power when engaged in a challenge toward the front in the second half of the race. |
| 100451 | Pure Heart | 4 | 0 | 340 | 0 | 10045 | `phase_random==1&order>=2&order_rate<=40` | `` | t9:0.075 | Greatly recover endurance when well-positioned mid-race. |
| 100521 | Super-Duper Climax | 4 | 0 | 340 | 0 | 10052 | `is_finalcorner==1&corner!=0&order_rate>50&near_count>=1` | `` | t9:0.055 | Recover endurance with a glance at nearby runners when positioned toward the back on the final corner. |
| 100561 | I See Victory in My Future! | 4 | 0 | 340 | 0 | 10056 | `phase>=2&order>=3&blocked_front==1` | `` | t27:0.35 t31:0.1 | Clear a path forward with the power of divination when the way ahead is jammed late-race. |
| 100601 | Just a Little Farther! | 4 | 0 | 340 | 0 | 10060 | `phase>=2&order==3&bashin_diff_behind<=1` | `` | t27:0.35 | Increase velocity with flaring fighting spirit when positioned 3rd and about to lose late-race. |
| 100611 | Prideful King | 4 | 0 | 340 | 0 | 10061 | `temptation_count==0&remain_distance<=201&remain_distance>=199&order>=4&order_rate<=70` | `` | t27:0.45 | Greatly increase velocity in a true display of skill with 200m remaining after racing calmly. |
| 100621 | Go, Go, Mun! | 4 | 0 | 340 | 0 | 10062 | `distance_rate>=50&phase==1&order>=3&order_rate<=70` | `` | t9:0.055 t27:0.25 | Recover endurance and moderately increase velocity with newfound resolve when in midpack around halfway through the race. |
| 100011 | Shooting Star | 5 | 0 | 340 | 0 | 10001 | `phase>=2&order>=1&order_rate<=50&change_order_onetime<0` | `` | t22:0.35 t31:0.1 | Ride the momentum to surge ahead and very slightly increase acceleration after passing another runner toward the front late-race. |
| 100021 | The View from the Lead Is Mine! | 5 | 0 | 340 | 0 | 10002 | `distance_rate>=50&order==1&bashin_diff_behind>=1` | `` | t27:0.35 | Increase velocity by drawing on all remaining strength when in the lead by a fair margin in the second half of the race. |
| 100031 | Sky-High Teio Step | 5 | 0 | 340 | 0 | 10003 | `is_finalcorner==1&corner==0` | `phase>=2&order<=3&bashin_diff_infront<=1&is_overtake==1` | t27:0.45 | When closing the gap to runners ahead late-race, greatly increase velocity with flashy footwork on the final straight. |
| 100041 | Red Shift/LP1211-M | 5 | 0 | 340 | 0 | 10004 | `is_finalcorner==1&order<=5&order_rate<=50` | `` | t31:0.4 | Increase acceleration by shifting gears when positioned toward the front on the final corner or later. |
| 100051 | Lights of Vaudeville | 5 | 0 | 340 | 0 | 10005 | `remain_distance<=300` | `phase>=2&order_rate<=40&behind_near_lane_time_set1>=1` | t27:0.45 | When just breaking out of the pack toward the front late-race, dazzle everyone and greatly increase velocity with 300m remaining. |
| 100061 | Triumphant Pulse | 5 | 0 | 340 | 0 | 10006 | `order>=2&order<=5&order_rate<=50&remain_distance<=201&remain_distance>=199` | `` | t27:0.45 | Greatly increase ability to break out of the pack by opening up a path when positioned toward the front with 200m remaining. |
| 100101 | Shooting for Victory! | 5 | 0 | 340 | 0 | 10010 | `is_finalcorner_laterhalf==1&corner!=0&order>=3&order_rate<=40` | `` | t31:0.4 | Increase acceleration with a pow, a wow, and a bang when well-positioned upon approaching the final straight. |
| 100121 | You and Me! One-on-One! | 5 | 0 | 340 | 0 | 10012 | `is_finalcorner==1&corner==0` | `is_finalcorner==1&is_behind_in==1&change_order_onetime<0&order_rate>=40` | t27:0.35 | Increase velocity on the final straight after passing another runner on the outside toward the back on the final corner or later. |
| 100131 | The Duty of Dignity Calls | 5 | 0 | 340 | 0 | 10013 | `is_finalcorner==1&corner!=0&distance_diff_rate<=30&distance_type==4&lastspurt==2 || is_finalcorner==1&corner!=0&distance_diff_rate<=30` | `` | t27:0.45 | Increase velocity with determination to keep the lead when positioned toward the front on the final corner. If in a long-distance race and still going strong, increase velocity greatly instead. |
| 100151 | This Dance Is for Vittoria! | 5 | 0 | 340 | 0 | 10015 | `is_finalcorner==1&bashin_diff_behind<=1&order<=4@is_finalcorner==1&bashin_diff_infront<=1&order<=4` | `` | t27:0.35 | Increase velocity with royal brilliance when positioned toward the front and close to the runner ahead or behind on the final corner or later. |
| 100161 | Shadow Break | 5 | 0 | 340 | 0 | 10016 | `is_finalcorner==1&order>=2&order_rate<=75&is_behind_in==1&change_order_onetime<0 || is_finalcorner==1&order>=2&order_rate<=75&is_behind_in==1&change_order_onetime<0` | `phase==1&blocked_side_continuetime>=2` | t27:0.45 | Increase velocity with beastly strength when passing another runner on the outside on the final corner or later. If the skill user engaged in a challenge mid-race, greatly increase velocity instead. |
| 100171 | Behold Thine Emperor's Divine Might | 5 | 0 | 340 | 0 | 10017 | `is_finalcorner==1&change_order_up_end_after>=3&corner==0` | `` | t27:0.45 | Greatly increase velocity on the final straight after passing another runner 3 times late-race. |
| 100191 | OMG! (ﾟ∀ﾟ)  The Final Sprint! ☆ | 5 | 0 | 340 | 0 | 10019 | `change_order_up_end_after>=2` | `` | t27:0.35 t28:0.035 | Increase velocity and navigation with the pure euphoria of being within breathing distance of precious waifus after passing another runner 2 times late-race. |
| 100201 | Angling and Scheming | 5 | 0 | 340 | 0 | 10020 | `phase>=2&corner!=0&order==1` | `` | t31:0.4 | Increase acceleration at an opportune moment when in the lead on a corner late-race. |
| 100211 | White Lightning Comin' Through! | 5 | 0 | 340 | 0 | 10021 | `distance_rate>=50&corner==0&order_rate>=70&order_rate<=75&is_overtake==1@distance_rate>=50&corner==0&order_rate<=30&order_rate>=20` | `` | t27:0.35 t31:0.1 | Bolt down the track like lightning when well-positioned or aiming for the front from midpack on a straight in the second half of the race. |
| 100221 | Fairy Tale | 5 | 0 | 340 | 0 | 10022 | `distance_rate>=50&order>=2&order_rate<=40&blocked_side_continuetime>=2` | `` | t27:0.35 | Increase velocity with the excitement of running when engaged in a challenge while well-positioned in the second half of the race. |
| 100231 | ∴win Q.E.D. | 5 | 0 | 340 | 0 | 10023 | `phase>=2&is_finalcorner==1&order<=4&temptation_count==0 || phase>=2&is_finalcorner==1&order<=4` | `` | t27:0.45 | Increase velocity when positioned toward the front on the final corner or later late-race. If the skill user ran calmly, formulate the perfect plan and increase velocity greatly instead. |
| 100251 | Chasing After You | 5 | 0 | 340 | 0 | 10025 | `distance_rate>=50&order_rate>=40&order_rate<=70` | `` | t27:0.25 t21:-0.05 | When positioned midpack in the second half of the race, moderately increase velocity steadily to chase Cafe's friend, very slightly intimidating runners ahead. |
| 100261 | G00 1st. F∞; | 5 | 0 | 340 | 0 | 10026 | `is_badstart==0&order<=3&is_finalcorner==1&corner==0&order_rate_in20_continue==1 || is_badstart==0&order<=3&is_finalcorner==1&corner==0` | `` | t27:0.45 | If the user didn't have a late start, increase velocity when toward the front on the final straight. If the user had kept position toward the front, greatly increase velocity instead. |
| 100281 | YUMMY☆SPEED! | 5 | 0 | 340 | 0 | 10028 | `distance_rate>=45&distance_rate<=60&order>=3&order_rate<=50&hp_per<=70` | `` | t27:0.25 t31:0.3 | Kick forward hard with renewed vigor when starting to get tired while well-positioned halfway through the race. |
| 100291 | Snow Bright, Snow Flight | 5 | 0 | 340 | 0 | 10029 | `distance_diff_top<=5&remain_distance<=300&order_rate<=40` | `` | t27:0.35 | With 300m or less remaining, increase velocity when leading or positioned toward the front close to the lead runner. |
| 100301 | Blue Rose Closer | 5 | 0 | 340 | 0 | 10030 | `is_finalcorner==1&corner==0` | `phase>=2&order<=4&change_order_onetime<0` | t27:0.35 | When the skill user has passed another runner late-race and has reached the front part of the pack, draw on deep resolve to increase velocity on the final straight. |
| 100311 | All Charged! It's Go Time! | 5 | 0 | 340 | 0 | 10031 | `remain_distance<=299&remain_distance>=295&order<=2&slope==0@remain_distance<=299&remain_distance>=295&order<=2&slope==2 || remain_distance<=299&remain_distance>=295&order<=2` | `remain_distance<=305&remain_distance>=300&slope==1` | t27:0.45 | Moderately increase velocity when positioned toward the front with about 300m remaining. If coming out of an uphill, greatly increase velocity instead. |
| 100331 | Shooting Star of Dioskouroi | 5 | 0 | 340 | 0 | 10033 | `is_finalcorner==1&corner==0&distance_diff_top>=5&order_rate<80 || is_finalcorner==1&corner==0&distance_diff_top>=5&order_rate>=80` | `` | t27:0.35 | Increase velocity with guidance from the stars when far from the lead on the final straight. If positioned around the very back, greatly increase velocity instead. |
| 100341 | Now We're Cruisin'! | 5 | 0 | 340 | 0 | 10034 | `compete_fight_count>0` | `distance_rate>=50&order_rate_out40_continue==1` | t27:0.45 | When competing for the lead if positioned in the midpack or further for the first half of the race, show off some Edo spirit and greatly increase velocity. |
| 100361 | trigger:BEAT | 5 | 0 | 340 | 0 | 10036 | `is_finalcorner==1&corner==0` | `is_finalcorner==1&order_rate>=40&order_rate<=75&lane_type==0` | t27:0.35 t28:0.035 | When near the inner rail midpack on the final corner or later, calculate the path to victory, increasing velocity and ability to navigate smoothly on the final straight. |
| 100371 | Schwarzes Schwert | 5 | 0 | 340 | 0 | 10037 | `temptation_count==0&order>=3&is_finalcorner==1&corner==0&order_rate_in80_continue==1&order_rate_out40_continue==1 || temptation_count==0&order>=3&is_finalcorner==1&corner==0` | `` | t27:0.45 | Increase velocity when 3rd or worse on the final straight after racing calmly. If the user has maintained position in midpack, greatly increase velocity instead. |
| 100381 | #LookatCurren | 5 | 0 | 340 | 0 | 10038 | `distance_rate>=50&distance_rate<=65&order>=2&order_rate<=40&change_order_onetime<0` | `` | t27:0.25 t31:0.3 | Gain momentum and begin to advance when passing another runner while well-positioned around halfway through the race. |
| 100391 | A Princess Must Seize Victory! | 5 | 0 | 340 | 0 | 10039 | `is_finalcorner==1&corner==0&blocked_side_continuetime>=2` | `` | t27:0.35 | Increase velocity with pretty princess power when engaged in a challenge on the final straight. |
| 100401 | KEEP IT REAL. | 5 | 0 | 340 | 0 | 10040 | `distance_rate>=50&order_rate>=40&order_rate<=70&is_overtake==1` | `` | t31:0.3 | Moderately increase acceleration continuously with a captivating performance when starting to make a move from midpack in the second half of the race. |
| 100421 | I'm Possible! | 5 | 0 | 340 | 0 | 10042 | `remain_distance<=201&remain_distance>=199&distance_diff_top<=5&order>=2 || remain_distance<=201&remain_distance>=199&distance_diff_top<=10&order>=2` | `` | t27:0.45 | Increase velocity when positioned 2nd or later within 4 lengths of the lead with 200m remaining. If within 2 lengths, increase velocity greatly instead. |
| 100441 | Victory belongs to me—Strelitzia! ☆ | 5 | 0 | 340 | 0 | 10044 | `remain_distance<=300` | `order_rate_out50_continue==1&temptation_count==0&is_finalcorner==1` | t27:0.35 | If positioned toward the back and racing calmly until the start of the final corner, when there are 300m remaining, cast a magic spell to increase velocity continuously. |
| 100461 | SPARKLY☆STARDOM | 5 | 0 | 340 | 0 | 10046 | `phase==1&corner==0&order<=2&bashin_diff_behind<=1` | `` | t27:0.25 t31:0.3 | Become empowered to keep the spotlight when positioned toward the front and close to the runner behind on a straight mid-race. |
| 100471 | Raise My Soul's Blade! | 5 | 0 | 340 | 0 | 10047 | `phase>=2&remain_distance<=401&remain_distance>=399&order_rate<=40&grade==100&popularity<=3 || phase>=2&remain_distance<=401&remain_distance>=399&order_rate<=40` | `` | t27:0.45 | Increase velocity when positioned toward the front late-race with 400m remaining. Increase velocity greatly instead if it's a G1 or similarly major race and the skill user is favored. |
| 100481 | Pop & Polish | 5 | 0 | 340 | 0 | 10048 | `is_finalcorner==1&corner==0&order_rate<=40&overtake_target_time>=1@is_finalcorner==1&corner==0&order_rate<=40&is_overtake==1` | `` | t27:0.35 | Get pumped and increase velocity when pressured or trying to pass another runner toward the front on the final straight. |
| 100491 | Laugh at the Odds | 5 | 0 | 340 | 0 | 10049 | `remain_distance<=400&order_rate>=30&order_rate<=50&popularity>=4 || remain_distance<=400&order_rate>=30&order_rate<=50&popularity<4` | `is_finalcorner==1&is_overtake==1 || is_finalcorner==1&is_overtake==1` | t27:0.45 | Increase velocity when well-positioned with 400m or less remaining after trying to pass another runner on the final corner or later. If unfavored, greatly increase velocity instead. |
| 100501 | Nemesis | 5 | 0 | 340 | 0 | 10050 | `is_finalcorner==1&order_rate>=40&order_rate<=75&is_overtake==1` | `` | t27:0.35 | Increase velocity with smoldering ambition when moving up from midpack on the final corner or later. |
| 100511 | Budding Blossom | 5 | 0 | 340 | 0 | 10051 | `phase>=2&is_finalcorner_laterhalf==1&order>=3&order_rate<=40@phase>=2&is_finalcorner==1&corner==0&order>=3&order_rate<=40` | `phase==1&blocked_side_continuetime>=2&corner!=0` | t31:0.4 | If the user engaged in a challenge on a mid-race corner, increase acceleration when well-positioned late-race at least halfway through the final corner. |
| 100531 | Red-Hot Discipline! | 5 | 0 | 340 | 0 | 10053 | `phase>=2&order_rate>=50&is_finalcorner==1&bashin_diff_infront<=1` | `` | t31:0.1 t31:0.1 | Very slightly increase acceleration for a brief duration when closing in from the back on the final corner or later late-race. Effect and duration increase when passing another runner (up to 3 times). |
| 100581 | I Never Goof Up! | 5 | 0 | 340 | 0 | 10058 | `phase>=2&change_order_onetime<0` | `` | t27:0.25 t31:0.3 | Aim for the front with unwavering determination when passing another runner late-race. |
| 100591 | Moving Past, and Beyond | 5 | 0 | 340 | 0 | 10059 | `phase>=2&corner!=0&is_finalcorner==0&temptation_count==0&order_rate>=50&order_rate<=70@phase==1&corner!=0&is_finalcorner==1&temptation_count==0&order_rate>=50&order_rate<=70` | `` | t31:0.4 | Having run the race calmly, increase acceleration with hardened determination when making a move mid-race, or on a crucial corner late-race whilst in midpack. |
| 100641 | Keep Pushing Ahead | 5 | 0 | 340 | 0 | 10064 | `distance_rate>=50&order_rate_in20_continue==1` | `` | t9:0.055 t27:0.25 | If positioned toward the front from the start of the race until the second half of the race, good vibes recover endurance and moderately increase velocity steadily. |
| 100651 | Hands in the Air Like Ya Don't Care! | 5 | 0 | 340 | 0 | 10065 | `distance_type==1&phase_laterhalf_random==1&order_rate<=50@distance_type==2&phase_laterhalf_random==1&order_rate<=50 || distance_type==3&phase_laterhalf_random==1&order_rate<=50@distance_type==4&phase_laterhalf_random==1&order_rate<=50` | `` | t27:0.25 | Moderately crank the velocity when vibing toward the front sometime upon approaching late-race. If it's like a sprint or mile race or smth, moderately crank the velocity CONTINUOUSLY! |
| 100671 | Eternal Encompassing Shine | 5 | 0 | 340 | 0 | 10067 | `is_last_straight_onetime==1&order>=2&order<=5&distance_diff_top<=5 || is_last_straight_onetime==1&order>=2&order<=5&distance_diff_top>5` | `` | t27:0.45 | If well-positioned at the start of the final straight, her strong willpower to win increases velocity. If positioned near the front, greatly increase velocity instead. |
| 100681 | Victory Cheer! | 5 | 0 | 340 | 0 | 10068 | `phase==2&straight_front_type==2&order<=2 || distance_rate>=50&corner==3&order<=2` | `` | t27:0.25 t31:0.3 | Moderately increase velocity when positioned toward the front on the third corner in the second half of the race. Or, kick forward hard when toward the front on the backstretch late-race. |
| 100691 | Ambition to Surpass the Sakura | 5 | 0 | 340 | 0 | 10069 | `remain_distance<=300&order_rate<=40&bashin_diff_infront<=1` | `` | t27:0.35 | Increase velocity with blossoming ambition when well-positioned and close to the runner ahead with 300m or less remaining. |
| 100711 | A Lifelong Dream, A Moment's Flight | 5 | 0 | 340 | 0 | 10071 | `is_finalcorner==1&corner==0&bashin_diff_behind<=1` | `` | t27:0.45 t9:-0.01 | Seize the moment when close to the runner behind on the final straight, slightly consuming endurance to greatly increase velocity for a moderate duration. |
| 100721 | Peerless Dance of Flowering Flames | 5 | 0 | 340 | 0 | 10072 | `remain_distance<=300&order_rate<=40` | `is_finalcorner==1&change_order_onetime<0` | t27:0.35 | If the user passes another runner on the final corner or later, increase velocity with fiery fighting spirit when in the front part of the pack with 300m or less remaining. |
| 100741 | Lovely Spring Breeze | 5 | 0 | 340 | 0 | 10074 | `distance_rate>=50&order_rate>=40&order_rate<=80` | `` | t27:0.15 | From the midpack in the second half of the race, slightly increase velocity steadily for a duration based on remaining endurance. |
| 100781 | Sunny Breeze | 5 | 0 | 340 | 0 | 10078 | `is_finalcorner_laterhalf==1&distance_diff_rate<=50&order==2 || is_finalcorner_laterhalf==1&distance_diff_rate<=50` | `distance_rate>=50&order_rate_out20_continue==1 || distance_rate>=50&order_rate_out20_continue==1` | t31:0.2 | Very slightly increase acceleration continuously for a long duration when toward the front on the latter half of the final corner after biding time in the race's first half. Effect increases if 2nd. |
| 100871 | Silent Letter | 5 | 0 | 340 | 0 | 10087 | `remain_distance<=400&order<=2&overtake_target_time>=1` | `` | t27:0.25 t31:0.3 | Increase ability to break out of the pack with a strong desire to linger in fans' hearts when pressured toward the front with 400m or less remaining. |
| 100981 | Luck Runs My Way | 5 | 0 | 340 | 0 | 10098 | `phase_laterhalf_random==1` | `` | t27:0.25 t27:0.05 t31:0.05 | Moderately increase velocity sometime upon approaching late-race, then increase velocity and acceleration based on how many passive skills the skill user has in effect. |
| 100991 | Shine On, Tomakomai! ☆ | 5 | 0 | 340 | 0 | 10099 | `is_lastspurt==1&order_rate<=40&order_rate>=30&ground_type==2&lastspurt==2 || is_lastspurt==1&order_rate<=40&order_rate>=30&ground_type==2` | `phase==1&blocked_side_continuetime>=2&corner!=0 || phase==1&blocked_side_continuetime>=2&corner!=0` | t31:0.4 | Slightly increase acceleration when well-positioned in the last spurt after engaging in a challenge on a mid-race corner in a dirt race. Effect increases if still going strong. |
| 101001 | Never Say Never | 5 | 0 | 340 | 0 | 10100 | `remain_distance>=299&remain_distance<=301&order_rate>=20&order_rate<=40&distance_diff_top<=5&ground_type==2 || remain_distance>=299&remain_distance<=301&order_rate>=20&order_rate<=40` | `` | t27:0.25 t22:0.25 | Moderately increase velocity when positioned toward the front with 300m remaining. If it's a dirt race and the skill user is close to the lead, also moderately surge ahead. |
| 110011 | Dazzl'n ♪ Diver | 5 | 0 | 340 | 0 | 11001 | `phase==1&order>=2&order_rate<=70&activate_count_middle>=2` | `` | t9:0.055 | Recover endurance by relaxing after activating 2 skills when positioned midpack mid-race. |
| 110031 | Certain Victory | 5 | 0 | 340 | 0 | 11003 | `is_finalcorner==1&corner==0` | `is_finalcorner==1&is_overtake==1&order<=5&order_rate<=50&overtake_target_no_order_up_time>=2` | t27:0.45 | Greatly increase velocity with an indomitable fighting spirit on the final straight after being on the heels of another runner toward the front on the final corner or later. |
| 110041 | A Kiss for Courage | 5 | 0 | 340 | 0 | 11004 | `distance_rate>=50&activate_count_heal>=1&order<=3` | `` | t27:0.35 | Increase velocity enthusiastically when positioned toward the front in the second half of the race after recovering endurance with a skill. |
| 110051 | Ravissant | 5 | 0 | 340 | 0 | 11005 | `is_finalcorner==1&change_order_onetime<0&order_rate<=40` | `` | t27:0.45 | When passing another racer at the front part of the pack on the final corner or later, perform a dazzling display that greatly increases velocity for a moderate duration. |
| 110061 | Festive Miracle | 5 | 0 | 340 | 0 | 11006 | `activate_count_heal>=3&distance_rate>=50` | `` | t27:0.25 t31:0.3 t9:0.035 | Control breathing and kick forward hard toward victory in the second half of the race after recovering endurance with skills at least 3 times. |
| 110071 | 564 Escapades | 5 | 0 | 340 | 0 | 11007 | `distance_rate_after_random==50` | `` | t27:0.15 t37:2 | Slightly increase velocity sometime in the second half of the race. If you've got any cool rare skills lying around, go ahead and activate 2 regardless of their conditions�it's on the house. |
| 110081 | Into High Gear! | 5 | 0 | 340 | 0 | 11008 | `slope==0@slope==1 || slope==0@slope==1` | `phase>=1&slope==2&order_rate>=50&order_rate<=80&track_id==10006 || phase>=1&slope==2&order_rate>=50&order_rate<=80` | t27:0.35 t31:0.1 | If positioned midpack on a downhill mid-race or later, increase velocity for a moderate duration after the downhill. If it's at Tokyo Racecourse, also kick into high gear. |
| 110091 | Queen's Lumination | 5 | 0 | 340 | 0 | 11009 | `distance_rate>=50&corner==0&order==1&bashin_diff_behind<=1 || distance_rate>=50&corner==0&order<=2` | `` | t27:0.35 | Moderately increase velocity continuously when toward the front on a straight in the second half of the race. Effect increases if leading and close to the runner behind. |
| 110101 | Joyful Voyage! | 5 | 0 | 340 | 0 | 11010 | `distance_diff_top<=5&order>=2&order_rate<=40&remain_distance<=201&remain_distance>=199 || order>=2&order_rate<=40&remain_distance<=201&remain_distance>=199` | `` | t27:0.35 t22:0.15 | If positioned toward the front with 200m remaining, increase velocity. Then, if also positioned near the leading Umamusume, gather strength to move slightly forward. |
| 110111 | Superior Heal | 5 | 0 | 340 | 0 | 11011 | `phase==1&change_order_onetime>0&order_rate>=40` | `` | t9:0.075 | Greatly recover endurance with a gentle light when overtaken toward the back mid-race. |
| 110131 | Legacy of the Strong | 5 | 0 | 340 | 0 | 11013 | `phase>=2&is_finalcorner==1&order<=4&overtake_target_time>=1` | `` | t27:0.35 | Increase velocity continuously when pressured toward the front late-race on the final corner or later. |
| 110141 | Condor's Fury | 5 | 0 | 340 | 0 | 11014 | `is_finalcorner==1&corner!=0&is_overtake==1&order>=4&order_rate<=75` | `` | t31:0.4 | Increase acceleration with blazing passion when aiming for the front from midpack on the final corner. |
| 110151 | Barcarole of Blessings | 5 | 0 | 340 | 0 | 11015 | `remain_distance<=401&remain_distance>=399&order_rate<=40&activate_count_all>=7 || remain_distance<=401&remain_distance>=399&order_rate<=40&activate_count_all<=6` | `` | t27:0.45 | Increase velocity when positioned in the front part of the pack with 400m remaining. If the skill user has activated at least 7 skills, increase velocity greatly instead. |
| 110161 | Free from the Ashes | 5 | 0 | 340 | 0 | 11016 | `distance_type==4&phase>=2&is_finalcorner_laterhalf==1&order_rate<=40 || phase>=2&is_finalcorner_laterhalf==1&order_rate<=40` | `phase==1&blocked_side_continuetime>=2` | t27:0.55 | Increase velocity when in the front part of the pack on the latter half of the final corner late-race. If the race is long and the user engaged in a challenge mid-race, massively increase instead. |
| 110171 | Arrows Whistle, Shadows Disperse | 5 | 0 | 340 | 0 | 11017 | `is_finalcorner==1` | `phase>=2&order_rate<=50&overtake_target_time>=2` | t27:0.35 | Burning spirit increases velocity continuously on the last corner and later when pressured while in the front of the pack late-race. |
| 110181 | Eternal Moments | 5 | 0 | 340 | 0 | 11018 | `phase==1&order>=3&order_rate<=50&is_overtake==1` | `` | t27:0.35 | Increase velocity when starting to make a move from a position toward the front mid-race. |
| 110191 | THE MOE AAAA Thanks for My Life | 5 | 0 | 340 | 0 | 11019 | `near_count>=3&phase==1&corner!=0&order_rate>=40` | `` | t27:0.35 | Simp hard and increase velocity when positioned midpack or further back on a mid-race corner and there are at least 3 beautiful radiant Umamusume nearby. |
| 110201 | Break It Down! | 5 | 0 | 340 | 0 | 11020 | `phase>=2&corner==0&order<=2&straight_front_type==2 || phase>=2&corner==0&order<=2` | `` | t27:0.35 t31:0.2 | High spirits increase velocity when positioned toward the front on a late-race straight. If it's the backstretch, also slightly increase acceleration. |
| 110211 | Lightning Flare | 5 | 0 | 340 | 0 | 11021 | `activate_count_middle>=2` | `` | t27:0.25 t27:0.025 | Moderately increase velocity continuously when the skill user activates 2 skills mid-race. Increase this skill's effectiveness if the user activates another skill while it's active (up to 2 times). |
| 110221 | Best Day Ever | 5 | 0 | 340 | 0 | 11022 | `remain_distance>=401&phase>=2&is_finalcorner==1&order_rate>=20&order_rate<=40 || phase>=2&is_finalcorner==1&order_rate>=20&order_rate<=40` | `` | t27:0.35 t31:0.1 | If well-positioned late-race on the final corner or later, increase velocity. If there's a large distance left to the finish, also increase acceleration very slightly with perfect form. |
| 110231 | Presents from X | 5 | 0 | 340 | 0 | 11023 | `order_rate_in50_continue==1&phase==1&distance_rate>=50&order>=2&order_rate<=40` | `` | t27:0.35 | Increase velocity by deriving a path to victory mid-race after staying well-positioned from the start of the race up until the second half. |
| 110241 | Flowery☆Maneuver | 5 | 0 | 340 | 0 | 11024 | `is_finalcorner==1&order_rate<=40&change_order_onetime<0 || is_finalcorner==1&order_rate>=50&order_rate<=80&change_order_onetime<0` | `` | t27:0.35 | Increase velocity when passing another runner toward the front on the final corner or later. If passing toward the back, increase acceleration instead. |
| 110261 | Operation Cacao | 5 | 0 | 340 | 0 | 11026 | `order<=4&phase==1&corner!=0&bashin_diff_behind<=3` | `` | t27:0.35 t9:0.015 | Take a slight breather and increase velocity when in the front part of the pack and detecting another runner coming from behind on a corner mid-race. |
| 110271 | A Warm Cup for You | 5 | 0 | 340 | 0 | 11027 | `distance_rate>=60&slope==2&phase==1&order>=2&distance_diff_top<=10&distance_type==3 || distance_rate>=60&slope==2&phase==1&order>=2&distance_diff_top<=10&distance_type!=3` | `` | t27:0.35 t31:0.1 | Increase velocity for a moderate duration when 2nd or worse and within 4 lengths of the lead on a downhill just before late-race. If the race is medium, also very slightly increase acceleration. |
| 110301 | Every Rose Has Its Fangs | 5 | 0 | 340 | 0 | 11030 | `phase==1&order>=2&order_rate<=50` | `` | t9:0.055 t9:-0.005 t27:0.25 | Drain endurance from runners in front and moderately increase velocity when well-positioned mid-race. |
| 110311 | Fresh☆Parlor | 5 | 0 | 340 | 0 | 11031 | `phase_firsthalf_random==1&order_rate<=30` | `` | t27:0.25 t9:0.035 | Moderately increase velocity continuously when positioned toward the front in the early part of mid-race. Oh, and have a dollop of moderate endurance recovery too! |
| 110341 | Firelight | 5 | 0 | 340 | 0 | 11034 | `is_last_straight_onetime==1` | `phase>=2&corner!=0&order_rate>=60&is_overtake==1` | t27:0.35 | Increase velocity on the final straight after pressuring a runner toward the back on a corner late-race. Effect increases for each time the user passed a runner on a corner late-race. |
| 110351 | Ticket to Your Dreams! | 5 | 0 | 340 | 0 | 11035 | `is_lastspurt==1&is_finalcorner==1&corner==0&order_rate>=40` | `` | t27:0.25 t27:0.05 | Moderately increase velocity steadily when in midpack or further back on the final straight in the last spurt. Effect increases when activating a skill (up to 3 times). |
| 110371 | Guten Appetit ♪ | 5 | 0 | 340 | 0 | 11037 | `change_order_up_finalcorner_after>=2&is_finalcorner==1&corner==0` | `` | t27:0.35 | Draw extra strength from pride, increasing velocity continuously on the final straight if the skill user passed another runner at least 2 times on the final corner or later. |
| 110381 | One True Color | 5 | 0 | 340 | 0 | 11038 | `remain_distance<=350&order_rate<=40&order_rate>=20&bashin_diff_behind<=1` | `` | t27:0.25 t31:0.3 | If positioned toward the front with 350m or less remaining and there is another Umamusume close behind, the determination to stay ahead makes it easier to break out of the pack. |
| 110401 | Dancing in the Leaves | 5 | 0 | 340 | 0 | 11040 | `is_finalcorner==1&corner!=0&order_rate>=30&order_rate<=70&blocked_side_continuetime>=2` | `` | t27:0.25 t31:0.3 | Increase ability to break out of the pack when engaged in a challenge in midpack on the final corner. |
| 110451 | Give Mummy a Hug ♡ | 5 | 0 | 340 | 0 | 11045 | `is_finalcorner==1&corner==0&order<=4&bashin_diff_infront<=1` | `` | t27:0.25 t31:0.3 | Increase ability to break out of the pack when well-positioned and close to the runner ahead on the final straight. |
| 110461 | α-star* | 5 | 0 | 340 | 0 | 11046 | `distance_rate>=40&distance_rate<=50&distance_diff_rate<=10&ground_type==2 || distance_rate>=40&distance_rate<=50&distance_diff_rate<=10` | `` | t27:0.25 t9:0.035 | Moderately increase velocity steadily when positioned toward the lead around halfway through the race. Also moderately recover endurance if it's a dirt race. |
| 110501 | Hephaestus | 5 | 0 | 340 | 0 | 11050 | `phase>=2&is_finalcorner_laterhalf==1&order_rate<=75&order_rate>=40` | `` | t27:0.35 | Aim higher, increasing velocity from midpack upon approaching the final straight late-race. |
| 110521 | 114th Time's the Charm | 5 | 0 | 340 | 0 | 11052 | `is_finalcorner==1&corner!=0&distance_diff_top>=7` | `` | t27:0.25 | Give max effort when far from the lead on the final corner, moderately increasing velocity steadily for a duration proportional to distance from the lead. |
| 110561 | Bountiful Harvest | 5 | 0 | 340 | 0 | 11056 | `distance_rate>=50&order_rate>=40&overtake_target_time>=2` | `` | t27:0.35 | Increase velocity with a surge of great fortune when pressured by another runner toward the back in the second half of the race. |
| 110581 | Spooky, Scary, Happy | 5 | 0 | 340 | 0 | 11058 | `is_last_straight_onetime==1&order_rate<=40` | `` | t27:0.35 t21:-0.05 t21:-0.05 | Increase velocity and very slightly intimidate up to 2 runners ahead and up to 2 runners behind when positioned toward the front upon entering the final straight. |
| 110591 | Wherever This Wonder Leads | 5 | 0 | 340 | 0 | 11059 | `distance_rate>=60&slope==2&phase==1&order_rate>=40&order_rate<=80&remain_distance>=500` | `` | t27:0.35 | If positioned midpack on a downhill just before late-race and there's a large distance left to the finish, enjoy the race to the fullest, increasing velocity. |
| 110601 | Go☆Go☆Goal! | 5 | 0 | 340 | 0 | 11060 | `is_finalcorner==1&corner==0&order_rate>=40&order_rate<=70&popularity>=4 || is_finalcorner==1&corner==0&order_rate>=40&order_rate<=70&popularity<4` | `is_finalcorner==1&change_order_onetime<0 || is_finalcorner==1&change_order_onetime<0` | t27:0.35 | If the user passes another runner on the final corner or later, increase velocity from the midpack onward on the final straight. If the user isn't one of the top favorites, muster resolve to keep steadily increasing velocity. |
| 110611 | Louder! Tracen Cheer! | 5 | 0 | 340 | 0 | 11061 | `is_finalcorner==1&corner==0` | `distance_rate>=50&order_rate_out70_continue==1&temptation_count==0` | t31:0.4 | If the user stays toward the very back during the first half of the race without being rushed, unleash fighting spirit to increase acceleration on the final straight. |
| 110671 | Rain Cloud Bolt | 5 | 0 | 340 | 0 | 11067 | `distance_rate>=40&distance_rate<=50&order_rate>=40&order_rate<=80` | `` | t27:0.35 t9:0.035 | Shine brilliantly, increasing velocity and moderately recovering endurance when positioned midpack around halfway through the race. |
| 110681 | Bring on the Banquet! | 5 | 0 | 340 | 0 | 11068 | `phase>=2&corner!=0&remain_distance>=600&order<=3` | `` | t22:0.35 t31:0.1 | Surge ahead for a moderate duration and very slightly increase acceleration when positioned toward the front on a late-race corner far from the finish. |
| 120011 | Dreams Donned with Pride! | 5 | 0 | 340 | 0 | 12001 | `phase>=2&is_finalcorner==1&corner!=0&is_activate_any_skill==1 || phase>=2&is_finalcorner==1&corner!=0&is_activate_any_skill==1` | `track_id==10005` | t27:0.45 | If the user activates another skill on the final corner late-race, take the crowd's cheers to heart and moderately increase velocity. If racing at Nakayama Racecourse, greatly increase velocity instead. |
| 120131 | Your Smile Sparkles as the Waves | 5 | 0 | 340 | 0 | 12013 | `distance_rate>=50&order_rate<=40` | `` | t27:0.15 | When positioned in the front part of the pack in the second half of the race, start a long spurt based on remaining endurance, slightly increasing velocity continuously. |
| 300131 | Ruler of Japan | 5 | 0 | 340 | 0 | 30013 | `remain_distance>=350&remain_distance<=400` | `` | t27:0.35 | I'll tackle this with everything I've got! |
| 300141 | Indomitable | 5 | 0 | 340 | 0 | 30014 | `remain_distance>=350&remain_distance<=400` | `` | t27:0.35 | I'll rise up to the challenge! |

## D9. Epithets (titles) — name: requirement

Epithets grant stat/skill-hint rewards via events (big in Trackblazer). Full list from Global text_data 130/131:

- **Rainy Runner**: Run in Rainy weather at least 4 times and win 3 times
- **Miss Cloudy**: Run in Cloudy weather at least 4 times and win 3 times
- **Snow Queen**: Run in Snowy weather at least 3 times and win 2 times
- **Crownless Monarch**: Achieve Career rank C or higher having run in at least 1 G1 race but never winning any
- **Hard-Trying Haru Urara**: Obtain at least 550,000 fans
- **Miss All Dirt**: Complete a Career playthrough having run in at least 10 races, all on dirt
- **Miss All Turf**: Complete a Career playthrough having run in at least 10 races, all on turf
- **Rampaging Racer**: Win a race after becoming Rushed 3 times
- **Apple Far from the Tree**: Win a G1 after receiving Inspiration from two Legacies with no career graded race wins
- **Yokozuna**: Win 6 G1 or G2 races by at least 3 lengths as a Front Runner or Pace Chaser
- **Gold Hunter**: Win 2 of the Kyoto Kimpai, Nakayama Kimpai, and Kinko Sho
- **Power Lifter**: Reach Power Training Level 5
- **Miss Dolphin**: Perform Stamina Training 35 times
- **Guts of Steel**: Reach Guts Training Level 5
- **Quiz Queen**: Reach Wits Training Level 4
- **Unyielding**: Win a race after losing 5 or more times in a row
- **Nascent Legend**: Win a Make Debut by at least 7 lengths
- **Eccentric**: Win a Make Debut without training a single time
- **Sixth Sense**: Complete a Career playthrough after running in at least 10 races and never failing a Training
- **Divine Speed**: Win 6 times as Front Runner and attain Speed of 600 or higher
- **Powerhouse**: Win a G1 as Late Surger or End Closer and attain Power and Guts of 500 or higher
- **Well-Traveled**: Win a graded race at each of the 10 central racecourses
- **Derby Umamusume**: Win the Japanese Derby
- **Oaks Umamusume**: Win the Japanese Oaks
- **Double Crown**: Win 2 of the Satsuki Sho, Japanese Derby, and Kikuka Sho
- **Double Tiara**: Win 2 of the Oka Sho, Japanese Oaks, and Shuka Sho
- **Senior Spring Triple Crown**: Win the Osaka Hai, Tenno Sho (Spring), and Takarazuka Kinen
- **Senior Autumn Triple Crown**: Win the Tenno Sho (Autumn), Japan Cup, and Arima Kinen
- **Tenno Sweep**: Win the Tenno Sho (Spring) and Tenno Sho (Autumn)
- **Turf Terror**: Win 15 turf races
- **Iron Uma**: Run in 20 races
- **Dirt Devil**: Win 10 dirt races
- **Unstoppable**: Win 5 graded races in a row without ever losing at the OP level or below
- **Late Bloomer**: Win your first G1 in senior year
- **Bronze Collector**: Place 3rd in a G1 3 times
- **Silver Collector**: Place 2nd in a G1 3 times
- **Skill Collector**: Acquire 15 or more skills
- **Turf Sorceress**: Attain Speed of 800 or higher and run in at least 15 turf races
- **Eye of the Storm**: Win a G1 without having won a graded race before
- **Two-Way Runner**: Win at least 1 G1 on both turf and dirt
- **Place Perfect**: Complete a Career playthrough after running in at least 10 races and placing top 3 in all of them
- **Empress**: Receive Inspiration from a Legacy Umamusume with a career win in the Japanese Oaks,\nwin the Japanese Oaks and Tenno Sho (Autumn),\nand obtain at least 320,000 fans
- **Beauty of the Century**: Win the Hanshin J.F., run in all races with a Great mood, and complete the Career playthrough with all training levels at 3 or higher, and without Slow Metabolism, Skin Breakout, or Slacker
- **Sable Assassin**: Complete a Career playthrough having run in at least 23 graded races, including wins in the Kikuka Sho and Tenno Sho (Spring) as at least 2nd favorite, and having obtained at least 320,000 fans
- **Blinding Flash**: Win the Japanese Derby and Tenno Sho (Autumn) as a Late Surger and complete the playthrough with the Fast Learner condition
- **Herald of a New Age**: Win the Yayoi Sho, Satsuki Sho, Japanese Derby, and Kikuka Sho as favorite,\nwin the Arima Kinen (Classic Year), and obtain at least 240,000 fans
- **Faster than Light**: Receive Inspiration from a Legacy Umamusume with Career rank S or higher,\nwin the Hopeful Stakes, Yayoi Sho, and Satsuki Sho while undefeated,\nand attain at least 1,200 Speed
- **G1 Hunter**: Win 7 G1 races
- **Speed Star**: Win the Takamatsunomiya Kinen, Sprinters Stakes, Yasuda Kinen, and Mile Championship
- **Monstrous Debut**: Win 5 races, including 3 G1 races, while undefeated
- **Triple Crown**: Win the Satsuki Sho, Japanese Derby, and Kikuka Sho
- **The GOAT**: Complete a Career playthrough with a win rate of 85% or higher, 7 G1 wins, and at least 320,000 fans
- **Record Holder**: Win at least 7 G1 races while maintaining a winning streak
- **Fighting Spirit**: Win a G1 with an Awful Mood
- **Super Sprinter**: Win at least 7 graded races of 1,400 meters or less and attain Speed and Power of 1,200 or higher
- **Stamina Stockpile**: Win at least 7 graded races of 2,400 meters or more and\nattain at least 1,200 Stamina
- **Superb Stayer**: Win 4 G1 races over 2,400 meters or more
- **Mile Queen**: Win 3 G1 mile races by at least 5 lengths
- **Undefeated**: Complete a Career playthrough undefeated with at least 12 wins
- **Long Shot**: Win a graded race as the 6th to 9th favorite
- **Legendary Diva**: Win 5 G1 races, win the URA Finale, and obtain at least 320,000 fans
- **Skill Master**: Acquire at least 20 skills
- **Skill Savant**: Use at least 13 skills in a single race
- **Ruler of Japan**: Win the Japanese Derby by at least 5 lengths as favorite, and win the Tenno Sho (Spring), Tenno Sho (Autumn), and Japan Cup
- **Otherworldly Front-Runner**: Win at least 6 graded races as favorite using Front Runner while maintaining a winning streak, including a win in the Takarazuka Kinen while maintaining the lead 200 meters from the start until the finish
- **Phantom Bird**: Win the Japan Cup (Classic Year) with Pace Chaser and complete the playthrough having placed top 2 in all races and with at least 320,000 fans
- **Hot Rod**: Win at least 8 races in a row by an average of at least 7 lengths while undefeated
- **Free Spirit**: Win a G1 using Front Runner, Pace Chaser, Late Surger, and End Closer
- **Bakushin King**: Win at least 11 races of 1,400 meters or less, and win the Sprinters Stakes (Senior Year) as the favorite and by at least 4 lengths
- **Speedy Stayer**: Win the Kikuka Sho by at least 5 lengths and\nwin at least 6 graded races of 2,400 meters or more, including the Tenno Sho (Spring)
- **Phoenix**: Win the Asahi Hai F.S., Arima Kinen (Classic Year), Takarazuka Kinen (Senior Year), and Arima Kinen (Senior Year) with a Mood of Good or lower
- **Extraordinary Empress**: Win at least 7 G1 races, including the Japanese Derby, Yasuda Kinen, Japan Cup, Tenno Sho (Autumn), and Victoria Mile
- **Miss Perfect**: Receive Inspiration from a Legacy Umamusume with a Career win in the Satsuki Sho, win at least 10 graded races, including the Oka Sho, Shuka Sho, and Queen Elizabeth II Cup, and place top 2 in all races
- **Monarch**: Receive Inspiration from a Legacy Umamusume with at least 7 career G1 wins,\nwin at least 4 G1 races as favorite, win the Satsuki Sho and Japanese Derby while undefeated,\nand win the Arima Kinen (Senior Year)
- **Unpredictable**: Win at least 6 G1 races, including the Satsuki Sho, Kikuka Sho, and Takarazuka Kinen and obtain at least 480,000 fans
- **Emperor**: Win the Satsuki Sho, Japanese Derby, and Kikuka Sho while undefeated, win the Japan Cup and Tenno Sho (Spring), and win the Arima Kinen twice in a row
- **Fortune's Smile**: Run in G1 or G2 races at least 15 times with a Mood of Great and win at least 3 G2 or above races in a row, including the Kikuka Sho
- **Enchanting Triple Crown**: Win a Make Debut by at least 8 lengths and win the Asahi Hai F.S., Satsuki Sho, Japanese Derby, and Kikuka Sho as favorite
- **Supporting Star**: Place 3rd in a G1 race 3 times and obtain at least 320,000 fans
- **Mesmerizing Muscle**: Win at least 1 G1 race against an Umamusume with the Mejiro name, win the Kikuka Sho, Takarazuka Kinen, and Arima Kinen, and obtain at least 240,000 fans
- **Mightiest Miler**: Win at least 5 graded mile races, including the Unicorn Stakes and Yasuda Kinen, with at least 1 win in Rainy weather, and win the Mile Championship by at least 5 lengths
- **Ideal Idol**: Run in at least 6 G1 races as favorite, win the Mile Championship, Yasuda Kinen, and Arima Kinen, and obtain at least 240,000 fans
- **Queen of the Amazons**: Win at least 6 graded races as favorite using End Closer while maintaining a winning streak, including at least 2 wins by overtaking at least 5 runners in the final stretch
- **Centurial Overlord**: Win at least 8 graded races while maintaining a winning streak, including the Tenno Sho (Spring), Takarazuka Kinen, Tenno Sho (Autumn), Japan Cup, and Arima Kinen
- **Incline Invicta**: Win the Asahi Hai F.S., Satsuki Sho, and Japanese Derby as favorite using Front Runner while undefeated\nand attain at least 1,200 Stamina
- **Sand Falcon**: Win at least 9 graded dirt races using Front Runner while maintaining a winning streak, including the JBC Classic, Teio Sho, and Tokyo Daishoten
- **Sprint Sweetheart**: Win at least 9 races over 1,200 meters, including the Sprinters Stakes and Takamatsunomiya Kinen, and obtain at least 240,000 fans
- **All-Rounder**: Win at least 3 G1 races on turf and dirt each
- **Mile Magnet**: Win the Oka Sho, NHK Mile C., Victoria Mile, Mile Championship, and Yasuda Kinen as favorite
- **Make Debut**: Run in a Make Debut race
- **Steamy Solidarity**: Experience a moment where you feel an irreplaceable bond
- **Finals Champion**: Win the URA Finale finals
- **Triple Tiara**: Win the Oka Sho, Japanese Oaks, and Shuka Sho
- **Straightaway Supreme**: Win the Ibis Summer Dash, Lumiere Autumn Dash, and Idaten Stakes
- **Visiting the Greats**: Win the Shinzan Kinen, Kyodo News Hai, Yayoi Sho, and St. Lite Kinen
- **Jinx Breaker**: Win the Aoba Sho and Japanese Derby
- **Speed Queen**: Attain at least 1,200 Speed
- **December Domination**: Win the Hopeful Stakes and win the Arima Kinen 2 times in a row
- **Hanshin Harmony**: Win the Hanshin J.F. or Asahi Hai F.S. and win the Osaka Hai, Oka Sho, and Takarazuka Kinen
- **Divergent Double Crown**: Win the NHK Mile Cup and Japanese Derby
- **Power & Perseverance**: Attain at least 1,000 Power and Guts
- **Impeccable**: Accomplish all Career goals and complete the playthrough undefeated
- **Miler in the Making**: Win the Yasuda Kinen (Classic Year)
- **Rising Star**: Win the Takarazuka Kinen (Classic Year)
- **Sprinter Stayer**: Win both a long and sprint G1 race
- **Fan Favorite**: Obtain at least 500,000 fans
- **Epoch Pioneer**: Win 10 G1 races
- **Trainaholic**: Complete a Career playthrough with all Trainings level 3 or higher
- **Super Uma**: Win a sprint, mile, medium, long, and dirt graded race
- **Steely Mentality**: Win 5 G1 races with a Bad Mood or lower
- **Oi Overlord**: Win 4 G1 races at Oi Racecourse
- **Freestyle**: Win at least 1 graded race using Front Runner, Pace Chaser, Late Surger, and End Closer
- **Derby Dreamer**: Receive Inspiration from a Legacy Umamusume with a career win in the Japanese Derby and win the Japanese Derby
- **Kikuka Krazy**: Receive Inspiration from a Legacy Umamusume with a career win in the Kikuka Sho and win the Kikuka Sho
- **Satsuki Spirit**: Receive Inspiration from a Legacy Umamusume with a career win in the Satsuki Sho and win the Satsuki Sho
- **Sakura Seeker**: Receive Inspiration from a Legacy Umamusume with a career win in the Oka Sho and win the Oka Sho
- **Oaks Obsessed**: Receive Inspiration from a Legacy Umamusume with a career win in the Japanese Oaks and win the Japanese Oaks
- **Unexpected**: Receive Inspiration from a Legacy Umamusume with Sprint-Distance Aptitude A or higher and win a G1 of 3,000 meters or more
- **Generation King**: Receive Inspiration from 2 Legacy Umamusume with at least 11 combined G1 wins and\nwin against Special Week, Seiun Sky, Grass Wonder,\nand El Condor Pasa at least 3 times each
- **Best Actress**: Win the Kikuka Sho and Tenno Sho (Spring), attain at least 1,200 Stamina, and obtain at least 320,000 fans
- **Graded Giant**: Win a graded race
- **G2 Winner**: Win a G2 race
- **G1 Winner**: Win a G1 race
- **Consistent**: Run in at least 10 races and have a win rate of 80% or higher
- **Peak Condition**: Run in at least 10 races and complete the playthrough with a Great Mood in all races
- **Undeniable**: Win at least 2 graded races by a distance
- **Shared Smarts**: Receive Inspiration from 2 Legacy Umamusume with at least 600 Wit and attain at least 600 Wit
- **Golden Cleat**: Receive Inspiration from 2 Legacy Umamusume with at least 1,200 Speed and\nattain at least 1,200 Speed
- **Perpetual Motion**: Receive Inspiration from 2 Legacy Umamusume with at least 1,200 Stamina and attain at least 1,200 Stamina
- **Muscle Machine**: Receive Inspiration from 2 Legacy Umamusume with at least 1,200 Power and\nattain at least 1,200 Power
- **Got Guts**: Receive Inspiration from 2 Legacy Umamusume with at least 1,200 Guts and attain at least 1,200 Guts
- **Inspired Intellect**: Receive Inspiration from 2 Legacy Umamusume with at least 1,200 Wit and attain at least 1,200 Wit
- **Next-Gen Grandmaster**: Receive Inspiration from a Legacy Umamusume with\ncareer wins in the Arima Kinen and Takarazuka Kinen and\nwin the Arima Kinen and Takarazuka Kinen
- **Mismatched**: Receive Inspiration from a Legacy Umamusume with at least 1,200 Wit and a Legacy Umamusume with under 400 Wit
- **Nepo Uma**: Receive Inspiration from a Legacy Umamusume with the Classic Triple Crown and a Legacy Umamusume with the Triple Tiara
- **Lossless Lineage**: Receive Inspiration from 2 Legacy Umamusume who were undefeated in their careers and complete a playthrough undefeated with at least 10 wins
- **Rebellious Phase**: Receive Inspiration from 2 Legacy Umamusume with at least 1,200 Wit and attain below 400 Wit
- **Way of Kings**: Receive Inspiration from a Legacy Umamusume with career wins in the Satsuki Sho, Japanese Derby, and Kikuka Sho and win the Satsuki Sho, Japanese Derby, and Kikuka Sho
- **True Way of Kings**: Receive Inspiration from a Legacy Umamusume with career wins in the Satsuki Sho, Japanese Derby, and Kikuka Sho while undefeated and win the Satsuki Sho, Japanese Derby, and Kikuka Sho while undefeated
- **Mutation**: Receive Inspiration from 2 Legacy Umamusume with Career rank C or lower and achieve Career rank A or higher
- **Way of Queens**: Receive Inspiration from a Legacy Umamusume with career wins in the Oka Sho, Japanese Oaks, and Shuka Sho and\nwin the Oka Sho, Japanese Oaks, and Shuka Sho
- **True Way of Queens**: Receive Inspiration from a Legacy Umamusume with career wins in the Oka Sho, Japanese Oaks, and Shuka Sho while undefeated and\nwin the Oka Sho, Japanese Oaks, and Shuka Sho while undefeated
- **Sensation Succession**: Receive Inspiration from 2 Legacy Umamusume with at least 460,000 fans and obtain at least 480,000 fans
- **Victory Derived**: Win the Kikuka Sho, Tenno Sho (Spring), and Takarazuka Kinen and complete the playthrough having accomplished all goals and placed top 2 in all races
- **Hearts United**: Activate Unity Training with at least 3 characters simultaneously and complete the playthrough (Unity Cup only)
- **Team Player**: Activate Unity Training at least 50 times and complete the playthrough (Unity Cup only)
- **Witness to Legend**: Obtain the team title "Superstardom" (Unity Cup only)
- **Dream Team**: Activate Unity Training at least 65 times and complete the playthrough (Unity Cup only)
- **Comeback Champion**: Win the Satsuki Sho by overtaking at least 4 runners in the final stretch using End Closer,\nwin the Tenno Sho (Spring) using End Closer,\nand attain at least 1,200 Guts
- **Monster in the Shadows**: Win the Satsuki Sho by at least 3 1/2 lengths, win the Japanese Derby by at least 5 lengths, win the Kikuka Sho by at least 7 lengths, and win the Arima Kinen 2 times in a row
- **Team Player Star Slayer**: Win against the duo in the URA Final (Unity Cup only)
- **Spirit Burst**: Trigger at least 10 Spirit Bursts (Unity Cup only)
- **Trickster**: Win the Satsuki Sho, Kikuka Sho, Arima Kinen (Classic Year), and Tenno Sho (Spring) as a Front Runner, maintaining the lead from 200 meters from the start until the finish in the Kikuka Sho
- **Unrelenting Challenger**: Win at least 9 graded races while maintaining a winning streak, including the Tenno Sho (Spring), Takarazuka Kinen, and Arima Kinen
- **Colossus**: Win the Yasuda Kinen and Mile Ch., win the Sprinters Stakes 2 times in a row, and attain at least 1,200 Power
- **All-Around Otaku**: Win the Japan Dirt Derby, Mile Ch., February Stakes, Yasuda Kinen, Tenno Sho (Autumn), and Arima Kinen (Senior Year)
- **Precocious Princess**: Receive Inspiration from a Legacy Umamusume with a career win in the Takamatsunomiya Kinen and win the Japanese Oaks, Shuka Sho, and Queen Elizabeth II Cup while undefeated
- **Looming Shadow**: Win the Kikuka Sho, Arima Kinen (Classic Year), Tenno Sho (Spring), and Arima Kinen (Senior Year) using Late Surger and attain at least 1,200 Stamina
- **L Hater**: Win the Japan Cup and Tenno Sho (Spring), win the Tenno Sho (Autumn) with a Great mood 2 times in a row, and win against Gold Ship at least 3 times
- **Coolheaded Beauty**: As a late surger and the number one favorite, win the Hanshin J.F., Oka Sho, Japanese Oaks, and Shuka Sho, win the Queen Elizabeth II Cup 2 times in a row, and obtain at least 240,000 fans
- **Capricious Clover**: As the number one favorite, win the Shuka Sho, Queen Elizabeth II Cup, and Arima Kinen (Classic Year) while undefeated, in particular winning the Shuka Sho by at least 3 1/2 lengths
- **Now That's White Lightning!**: Win at least 8 graded races, including the Tenno Sho (Spring), Takarazuka Kinen (Senior Year), and Tenno Sho (Autumn) (Senior Year), and obtain at least 240,000 fans
- **Blooming Sakura**: Receive Inspiration from a Legacy Umamusume with a career win in the Asahi Hai F.S. and at least 1,200 Speed and win the Asahi Hai F.S., Satsuki Sho, Japanese Derby, and Japan Cup
- **Unbreakable**: Win the Japanese Derby, win the Tenno Sho (Autumn) 2 times in a row, run in all races with a Great mood, and complete the Career playthrough without failing a single training
- **Brightest Star**: Win the Satsuki Sho, Japanese Derby, and Takarazuka Kinen as favorite and win against T.M. Opera O, Narita Top Road, and Meisho Doto at least 3 times each
- **Talent Takes Time**: Run in at least 12 G1 races and win at least 4 graded races of 2,500 meters or more, including the Kikuka Sho and Arima Kinen (Senior Year)
- **Bring Down the House**: Win at least 7 G1 races, including the Kikuka Sho, Tenno Sho (Spring), Takarazuka Kinen,Tenno Sho (Autumn) (Senior Year), and Arima Kinen (Senior Year), and obtain at least 480,000 fans
- **Gem of Dreams**: Receive Inspiration from a Legacy Umamusume with Career rank S or higher, win the Kikuka Sho, Tenno Sho (Spring), and Japan Cup (Senior Year), and win the Arima Kinen twice in a row
- **Leading the Charge**: Complete a Career playthrough with at least 1,000 Result Pts\n(Trackblazer only)
- **Product Power**: Complete a Career playthrough having purchased at least 20 items from the Pro Shop\n(Trackblazer only)
- **Climax King**: Complete a Career playthrough having won all 3 races of the TS Climax\n(Trackblazer only)
- **Victorious**: Complete a Career playthrough with at least 20 G1 wins
- **Moneymaker**: Complete a Career playthrough having earned at least 1,000 Pro Shop coins\n(Trackblazer only)
- **First Step to Glory**: Complete a Career playthrough with at least 15 G1 wins
- **Stress-Free Stayer**: Receive Inspiration from a Legacy Umamusume with the Mejiro name, win at least 4 G2 or G1 races of 3,000 meters or more, including the Tenno Sho (Spring), and obtain at least 240,000 fans
- **Legendary**: Obtain the Spring Champion and Fall Champion epithets, and either the Stunning or Lady epithet\n(Trackblazer only).
- **Mile a Minute**: Win the NHK Mile Cup, Oka Sho, Yasuda Kinen, Victoria Mile, and Mile Ch., and either Hanshin J.F. or Asahi Hai F.S.\n(Trackblazer only)
- **Breakneck Miler**: Win the NHK Mile Cup, Yasuda Kinen, and Mile Championship\n(Trackblazer only)
- **Phenomenal**: Get Stunning epithet & win 2: Tenno Sho (Spring/Autumn), Takarazuka Kinen, Japan Cup, Osaka Hai, Arima Kinen\n(Trackblazer only)
- **Incredible**: Obtain the Stunning epithet and win the Japan Cup (Classic Year) or Arima Kinen (Classic Year)\n(Trackblazer only)
- **Stunning**: Win the Satsuki Sho, Japanese Derby, and Kikuka Sho\n(Trackblazer only)
- **Sprint Go-Getter**: Win the Takamatsunomiya Kinen and Sprinters Stakes\n(Trackblazer only)
- **Dirt G1 Dominator**: Win 9 G1 dirt races\n(Trackblazer only)
- **Dirt G1 Powerhouse**: Win 5 G1 dirt races\n(Trackblazer only)
- **Dirt G1 Star**: Win 4 G1 dirt races\n(Trackblazer only)
- **Dirt G1 Achiever**: Win 3 G1 dirt races\n(Trackblazer only)
- **Goddess**: Obtain the Lady epithet, win the Victoria Mile and Hanshin J.F., and win the Queen Elizabeth II Cup 2 times in a row\n(Trackblazer only)
- **Heroine**: Obtain the Lady epithet and win the Queen Elizabeth II Cup (Classic Year)\n(Trackblazer only)
- **Lady**: Win the Oka Sho, Japanese Oaks, and Shuka Sho\n(Trackblazer only)
- **Sprint Speedster**: Win the Takamatsunomiya Kinen, Sprinters Stakes, Yasuda Kinen, and Mile Ch.\n(Trackblazer only)
- **Shield Bearer**: Win the Tenno Sho (Spring) and Tenno Sho (Autumn)\n(Trackblazer only)
- **Spring Champion**: Win the Osaka Hai, Tenno Sho (Spring), and Takarazuka Kinen\n(Trackblazer only)
- **Fall Champion**: Win the Tenno Sho (Autumn), Japan Cup, and Arima Kinen\n(Trackblazer only)
- **Eat My Dust**: Win 15 dirt races\n(Trackblazer only)
- **Playing Dirty**: Win 10 dirt races\n(Trackblazer only)
- **Dirty Work**: Win 5 dirt races\n(Trackblazer only)
- **Standard Distance Leader**: Win 10 standard distance races\n(Trackblazer only)
- **Non-Standard Distance Leader**: Win 10 non-standard distance races\n(Trackblazer only)
- **Dirt Sprinter**: Win the JBC Sprint 2 times in a row\n(Trackblazer only)
- **Umatastic**: Win 3 races that have Umamusume Stakes in the name\n(Trackblazer only)
- **Kicking Up Dust**: Win the Unicorn Stakes, Leopard Stakes, and Japan Dirt Derby\n(Trackblazer only)
- **Globe-Trotter**: Win 3 races that have a country in the name\n(Trackblazer only)
- **Junior Jewel**: Win 3 races that have Junior Stakes in the name\n(Trackblazer only)
- **Turf Tussler**: Win a turf sprint, mile, medium, and long race\n(Trackblazer only)
- **Dirt Dancer**: Win a dirt sprint, mile, and medium race\n(Trackblazer only)
- **Pro Racer**: Win 10 OP level or higher races\n(Trackblazer only)
- **Hokkaido Hotshot**: Win 3 graded races held at Sapporo or Hakodate\n(Trackblazer only)
- **Tohoku Top Dog**: Win 3 graded races held at Fukushima, Niigata, or Morioka\n(Trackblazer only)
- **Kanto Conqueror**: Win 3 graded races held at Tokyo, Nakayama, Oi, Kawasaki, or Funabashi\n(Trackblazer only)
- **West Japan Whiz**: Win 3 graded races held at Chukyo, Hanshin, or Kyoto\n(Trackblazer only)
- **Kokura Constable**: Win 2 graded races held at Kokura\n(Trackblazer only)
- **Little Miss Prodigy**: Receive Inspiration from a Legacy Umamusume with no Career G1 wins, win the Hanshin J.F. and Oka Sho, win the Sprinters Stakes twice in a row, and obtain at least 100,000 fans in classic year
- **Will of Steel**: Win the Satsuki Sho without having won a turf G1 before, then win the Osaka Hai, Yasuda Kinen, Takarazuka Kinen, and Arima Kinen in senior year, and attain at least 1,200 Power
- **God of Wind**: Win the Asahi Hai F.S., Satsuki Sho, Japanese Derby, and Japan Cup (Senior Year) using Front Runner, and attain at least 1,200 Speed and Guts
- **Stormy Front Runner**: Win a G1 using Front Runner when 4th favorite or below, win the Tenno Sho (Spring), Takarazuka Kinen, and Arima Kinen using Front Runner in senior year, and attain at least S in Front Runner aptitude
- **Warlord from Oi**: Win at least 4 turf and 4 dirt G1 races, including the Tokyo Daishoten and Takarazuka Kinen (Senior Year) using Pace Chaser, and the Tenno Sho (Spring) and Arima Kinen using Late Surger or End Closer
- **Pouty Witch**: Win the Tulip Sho and Shuka Sho using End Closer, and the Takarazuka Kinen, Queen Elizabeth II Cup, and Arima Kinen in senior year using Late Surger or End Closer
- **Barrier-Breaking Genius**: Win the Satsuki Sho, Japanese Derby, and Kikuka Sho, win the Tenno Sho (Spring), Takarazuka Kinen, Tenno Sho (Autumn), and Arima Kinen in senior year, and attain at least 1,200 Wit
- **Embodiment of Dreams**: Run in at least 23 graded races and win the Yasuda Kinen (Senior Year), Takarazuka Kinen, Sprinters Stakes, and Mile Championship
- **Talisman of Victory**: Complete a Career playthrough having won at least 11 G1 dirt races, while running in all races with a Great Mood
- **Iwate's Natural Beauty**: Win a graded race at Morioka Racecourse, win the Oka Sho, Japanese Oaks, and Shuka Sho, and obtain at least 320,000 fans
- **Virtuoso Vocalist**: Complete a Career playthrough having obtained at least 10 songs\n(Our Grand Concert only)
- **Born to Perform**: Complete a Career playthrough having scored a total of at least 1,500 performance points\n(Our Grand Concert only)
- **The Key to Success**: End the Grand Concert with a Great Success rating\n(Our Grand Concert only)
- **Legendary Reprise**: Put on a special Grand Concert\n(Our Grand Concert only)
- **Queen of Dance**: Complete a Career playthrough with a total score of at least 300 in Dance\n(Our Grand Concert only)
- **Popping with Passion**: Complete a Career playthrough with a total score of at least 300 in Passion\n(Our Grand Concert only)
- **Divine Songster**: Complete a Career playthrough with a total score of at least 300 in Vocals\n(Our Grand Concert only)
- **Visual Kei**: Complete a Career playthrough with a total score of at least 300 in Visuals\n(Our Grand Concert only)
- **Cool and Composed**: Complete a Career playthrough with a total score of at least 300 in Composure\n(Our Grand Concert only)
- **Regional Roundabout**: Win a graded race at 4 or more different regional racecourses
- **Local Sightseer**: Win 3 regional races
- **Late Show**: Run at least 4 nighttime races and win 3
- **Sunset Seeker**: Run at least 4 evening races and win 3
- **Seeking Fame Afar**: Win the Diolite Kinen, Empress Hai, Sparking Lady Cup, and Mercury Cup
- **Dirt Specialist**: Obtain at least 5 skills that activate only in dirt races
- **Kawasaki's Iron Foot**: Win 5 graded races at Kawasaki Racecourse
- **Nighttime Parade**: Win 5 nighttime races
- **Twilighter**: Win 5 evening races
- **Dirt Demon**: Win 15 dirt races
- **Speedster of the Sands**: Win the Procyon Stakes, Cluster Cup, Capella Stakes, and JBC Sprint
- **Dual Track Queen**: Win the Japanese Oaks and Kanto Oaks
- **Dirt Mile Hero**: Win the Zen-Nippon Junior Yushun, M.C. Nambu Hai, and February Stakes
- **Master of Many Locales**: Win the Marine Cup, Kanto Oaks, Sparking Lady Cup, Ladies' Prelude, JBC Ladies' Classic, TCK Jo-o Hai, and Empress Hai
- **Sand Transcender**: Win 12 G1 dirt races
- **Darling of the Sand**: Win 7 G1 dirt races
- **Twinkling Pearl**: Win the Oka Sho, NHK Mile Cup, Japanese Oaks, Shuka Sho, Takamatsunomiya Kinen, and Sprinters Stakes (Senior Year)
- **Undying Machan**: Complete a Career playthrough with all Career goals completed, having won the Sprinters Stakes, won at least 2 times each against Daiwa Scarlet and Vodka, and having obtained at least 320,000 fans
- **Wind Incarnate**: Win the Yasuda Kinen 2 times in a row, win the Sprinters Stakes and Tenno Sho (Autumn) (Senior Year), and attain at least 1,200 Speed
- **Trueborn Gambler**: Complete a Career playthrough without failing a single training, having won the Takarazuka Kinen (Senior Year) and Japan Cup, and having successfully completed a training while the failure rate is at least 30%
- **Stalwart Silver**: Win the Tokyo Daishoten (Classic Year), Kashiwa Kinen, Teio Sho, and JBC Classic (Senior Year), and attain at least 1,200 Guts
- **Hero of Great Talent**: Win the Tenno Sho (Autumn) (Senior Year), Japan Cup, and Arima Kinen all as favorite, and obtain at least 320,000 fans
- **The Star of Tomakomai**: Win at least 10 G1 dirt races and obtain at least 320,000 fans
- **Ultra-Hyped Partyer**: Complete a Career playthrough having won the Milers Cup, won the Mile Championship 2 times in a row, having run in all races with a Great Mood, and having attained at least 1,200 Power
- **Bitey Menace**: Win the February Stakes, win at least 2 races after becoming Rushed, and attain at least 1,200 Power
- **All-Out Front Runner**: Win the Arima Kinen (Senior Year) using Runaway while maintaining the lead 200 meters from the start until the finish, and attain at least 1,200 Speed
- **Turf Artiste**: Win the Satsuki Sho, Japanese Derby, Kikuka Sho, and Tenno Sho (Autumn) as favorite while using End Closer, including a win in the Kikuka Sho by at least 3 lengths, and obtain at least 320,000 fans
- **The Inheritor**: Complete a Career playthrough having obtained each Goddess's Divine Wisdom 1 time.\n(Grandmasters only)
- **Collector of Knowledge**: Complete a Career playthrough having obtained 60 Insight Fragments\n(Grandmasters only)
- **Surpassing the Master**: Win the GUR, WBC, SWBC, and Grandmasters\n(Grandmasters only)
- **GM Champion**: Win against the Three Goddesses in the Grandmasters\n(Grandmasters only)
- **A Polished Talent**: Win the GUR, WBC, and SWBC\n(Grandmasters only)
- **Inheritor of Wisdom**: Complete a Career playthrough having attained at least 9 Insight Lvls total.\n(Grandmasters only)
- **Individuality Inheritor**: Max out Darley Arabian's Insight Lvl\n(Grandmasters only)
- **Conveyor of Heart**: Max out Godolphin Barb's Insight Lvl\n(Grandmasters only)
- **Advocate of Strength**: Max out Byerley Turk's Insight Lvl\n(Grandmasters only)
- **A Grand Scion**: Receive Inspiration from a Legacy Umamusume with a Career win in the Oka Sho and Queen Elizabeth II Cup, and win the Yasuda Kinen (Senior Year) and Sprinters Stakes (Senior Year)
- **Jet-Black Emperor**: Win the Tenno Sho (Autumn) and Arima Kinen 2 times in a row, including a win in the Arima Kinen (Senior Year) by at least 9 lengths, and attain at least 1,200 Power
- **Superhero**: Run in the Extra Stage of League of Heroes
- **Late-Blooming Sakura**: Win the Tenno Sho (Spring) by at least 2 1/2 lengths, win the Arima Kinen (Senior Year), and attain at least 1,200 Stamina
- **Cosmic Omni-naut**: Win the Satsuki Sho, Japanese Derby, Takarazuka Kinen (Classic Year), Kikuka Sho, Japan Cup (Classic Year), Osaka Hai, and Tenno Sho (Spring), and attain at least 1,200 Wit
- **Oasis of Calm**: Complete a Career playthrough without Night Owl, having won the Kikuka Sho, Tenno Sho (Spring), and Takarazuka Kinen (Senior Year), and having rested at least 7 times
- **Divine Destroyer**: Win the Satsuki Sho, NHK Mile Cup, and Japanese Derby using End Closer while undefeated, and attain at least 1,200 Power
- **Preacher of Marvelous**: Complete a Career playthrough having run all races with a Great Mood, including wins in the Osaka Hai (Senior Year) and Takarazuka Kinen, and having obtained at least 240,000 fans
- **World-Dominating Ace**: Win the Tenno Sho (Autumn) (Senior Year), Japan Cup, and Arima Kinen, including a win in the Arima Kinen using Runaway, and obtain at least 320,000 fans
- **Glorious Dog Star**: Win the Japanese Derby by at least 3 lengths, win against Symboli Rudolf at least 2 times, and obtain at least 320,000 fans
- **Independent Learner**: Complete a Career with Independent Training

## D10. Inheritance affinity (compatibility) data

Algorithm: affinity(A,B) = Σ relation_point over every relation_type whose member list contains both A and B. For a parent slot: total = aff(child,parent) + Σ over that parent's two grandparents g of aff3(child,parent,g), where aff3 = Σ points of relation types containing all three. Displayed symbol: total ≤50 = △, 51-150 = ○, ≥151 = ◎ (succession_relation_rank). Higher affinity → higher chance each spark triggers at the two inheritance events (Classic & Senior early April) and more sparks. Use chara_id (4-digit) not card id.

```json
{"relation_points":{"101":2,"102":2,"103":2,"104":2,"105":2,"106":2,"107":2,"201":2,"202":2,"203":2,"204":2,"205":2,"301":2,"302":2,"303":2,"304":2,"305":2,"306":2,"307":2,"308":2,"309":2,"310":2,"311":2,"312":2,"313":2,"314":2,"315":2,"316":2,"317":2,"318":2,"319":2,"320":2,"321":2,"322":2,"323":2,"324":2,"325":2,"326":2,"327":2,"328":2,"329":2,"330":2,"331":2,"332":2,"333":2,"334":2,"335":2,"336":2,"337":2,"338":2,"339":2,"340":2,"341":2,"342":2,"343":2,"344":2,"345":2,"346":2,"347":2,"348":2,"349":2,"350":2,"351":2,"352":2,"353":2,"354":2,"355":2,"356":2,"357":2,"358":2,"359":2,"360":2,"361":2,"362":2,"363":2,"364":2,"365":2,"366":2,"367":2,"368":2,"369":2,"370":2,"371":2,"372":2,"373":2,"374":2,"375":2,"376":2,"377":2,"378":2,"379":2,"380":2,"381":2,"382":2,"383":2,"384":2,"385":2,"386":2,"387":2,"388":2,"401":2,"402":2,"403":2,"404":2,"405":2,"406":2,"407":2,"408":2,"409":2,"410":2,"411":2,"412":2,"413":2,"414":2,"415":2,"416":2,"417":2,"418":2,"419":2,"420":2,"501":2,"502":2,"503":2,"504":2,"505":2,"506":2,"507":2,"508":8,"509":8,"510":8,"511":2,"512":2,"513":2,"514":2,"515":2,"516":2,"517":2,"518":2,"519":2,"520":2,"521":2,"522":2,"523":2,"524":2,"525":2,"526":2,"527":8,"528":8,"529":8,"530":8,"531":8,"532":8,"533":8,"534":8,"535":8,"536":8,"537":8,"538":8,"539":8,"540":8,"541":8,"542":8,"543":8,"544":8,"545":8,"546":8,"547":8,"548":8,"549":8,"550":8,"551":8,"2001":1,"2002":1,"2003":1,"2004":1,"2005":1,"2006":1,"2007":1,"2008":1,"2009":1,"2010":1,"2101":1,"2102":1,"2103":1,"2104":1,"2105":1,"2106":1,"2107":1,"2108":1,"2109":1,"2110":1,"2111":1,"2112":1,"2113":1,"2114":1,"2201":1,"2202":1,"2203":1,"2204":1,"2205":1,"2206":1,"2207":1,"2208":1,"2209":1,"2301":1,"2302":1,"2303":1,"2401":1,"2402":1,"2403":1,"2404":1,"2405":1,"2406":1,"2407":1,"2408":1,"2409":1,"2410":1,"2411":1,"2501":1,"2502":1,"2503":1,"2504":1,"2505":1,"2506":1,"2507":1,"2508":1,"2509":1,"2510":1,"2511":1,"2512":1,"2513":1,"2514":1,"2515":1,"2516":1,"2517":1,"2518":1,"2519":1,"2520":1,"2521":1,"2522":1,"2523":1,"2524":1,"2525":1,"2526":1,"2527":1,"2528":1,"2529":1,"2530":1,"2531":1,"2532":1,"2533":1,"2534":1,"2601":1,"2602":1,"2603":1,"2604":1,"2701":1,"2702":1,"2703":1,"2704":1,"2705":1,"2706":1,"2707":1,"2708":1,"2709":1,"2710":1,"2711":1,"2712":1,"2713":1,"2714":1,"2715":1,"2716":1,"2717":1,"2718":1,"2719":1,"2720":1,"2721":1,"2722":1,"2723":1,"2724":1,"2725":1,"2726":1,"2727":1,"2801":1,"2802":1,"2803":1,"2804":1,"2805":1,"2806":1,"2807":1,"2808":1,"2809":1,"2810":1,"2811":1,"2812":1,"2813":1,"2814":1,"2815":1,"2816":1,"2817":1,"2818":1,"2819":1,"2820":1,"2821":1,"2822":1,"2823":1,"2824":1,"2825":1,"2826":1,"2827":1,"2828":1,"2901":7,"2902":7,"2903":7,"2904":7,"3001":7,"3002":7,"3003":7,"3004":7,"3101":7,"3102":7,"3201":1,"3202":1,"3203":1,"3204":1,"3205":1,"3206":1,"3301":1,"3401":1,"3501":1,"3502":1,"3503":1,"3504":1,"3505":2,"3506":2,"3507":1,"3508":2,"3509":1,"5001":1,"5002":1,"7000":1,"7001":1,"7002":1,"7003":1,"7004":1,"7005":1,"7006":1,"7007":1,"7008":1,"7009":1,"7010":1,"7011":1,"7012":1,"7013":1,"7014":1,"7015":1,"7016":1,"7017":1,"7018":1,"7019":1,"7020":1,"7021":1,"7022":1,"7023":1,"7024":1,"7025":1,"7026":1,"7027":1,"7028":1,"7029":1,"7030":1,"7031":1,"7032":1,"7033":1,"7034":1,"7035":1,"7036":1,"7037":1,"7038":1,"7039":1,"7040":1,"7041":1,"7042":1,"7043":1,"7044":1,"7045":1,"7046":1,"8001":1,"8002":1,"8003":1,"8004":1,"8005":1,"8006":1,"8007":1,"8008":1,"8009":1,"8010":1,"8011":1,"8012":1,"8013":1,"8014":1,"8015":1,"8016":1,"8017":1,"8018":1,"8019":1,"8020":1,"8021":1,"8022":1,"8023":1,"8024":1,"8025":1,"8026":1,"8027":1,"8028":1,"8029":1,"8030":1,"8031":1,"8032":1,"8033":1,"8034":1,"8035":1,"8036":1,"8037":1,"8038":1,"8039":1,"8040":1,"8041":1,"8042":1,"8043":1,"8044":1,"8045":1,"8046":1,"8047":1,"8048":1,"8049":1,"8050":1,"8051":1,"8052":1,"8053":1,"8054":1,"8055":1,"8056":1,"8057":1,"8058":1,"8059":1,"8060":1,"8061":1,"8062":1,"8063":1,"8064":1,"8065":1,"8066":1,"8067":1,"8068":1,"8069":1,"8070":1,"8071":1,"8072":1,"8073":1,"8074":1,"8075":1,"8076":1,"8077":1,"8078":1,"8079":1,"8080":1,"8081":1,"8082":1,"8083":1,"8084":1,"8085":1,"8086":1,"8087":1,"8088":1,"8089":1,"8090":1,"8091":1,"8092":1,"8093":1,"8094":1,"8095":1,"8096":1,"8097":1,"8098":1,"8099":1,"8100":1,"8101":1,"8102":1,"8103":1,"8104":1,"8105":1,"8106":1,"8107":1,"8108":1,"8109":1,"8110":1,"8111":1,"8112":1,"8113":1,"8114":1,"8115":1,"8116":1,"8117":1,"8118":1,"8119":1,"8120":1,"8121":1,"8122":1,"8123":1,"8124":1,"8125":1,"8126":1,"8127":1,"8128":1,"8129":1,"8130":1,"8131":1,"8132":1,"8133":1,"8134":1,"8135":1,"8136":1,"8137":1,"8138":1,"8139":1,"8140":1,"8141":1,"8142":1,"8143":1,"8144":1,"8145":1,"8146":1,"8147":1,"8148":1,"8149":1,"8150":1,"8151":1,"8152":1,"8153":1,"8154":1,"8155":1,"8156":1,"8157":1,"8158":1,"8159":1,"8160":1,"8161":1,"8162":1,"8163":1,"8164":1,"8165":1,"8166":1,"8167":1,"8168":1,"8169":1,"8170":1,"8171":1,"8172":1,"8173":1,"8174":1,"8175":1,"8176":1,"8177":1,"8178":1,"8179":1,"8180":1,"8181":1,"8182":1,"8183":1,"8184":1,"8185":1,"8186":1,"8187":1,"8188":1,"8189":1,"8190":1,"8191":1,"8192":1,"8193":1,"8194":1,"8195":1,"8196":1,"8197":1,"8198":1,"8199":1,"8200":1,"8201":1,"8202":1,"8203":1,"8204":1,"8205":1,"8206":1,"8207":1,"8208":1,"8209":1,"8210":1,"8211":1,"8212":1,"8213":1,"8214":1,"8215":1,"8216":1,"8217":1,"8218":1,"8219":1,"8220":1,"8221":1,"8222":1,"8223":1,"8224":1,"8225":1,"8226":1,"8227":1,"8228":1,"8229":1,"8230":1,"8231":1,"8232":1,"8233":1,"8234":1,"8235":1,"8236":1,"8237":1,"8238":1,"8239":1,"8240":1,"8241":1,"8242":1,"8243":1,"8244":1,"8245":1,"8246":1,"8247":1,"8248":1,"8249":1,"8250":1,"8251":1,"8252":1,"8253":1,"8254":1,"8255":1,"8256":1,"8257":1,"8258":1,"8259":1,"8260":1,"8261":1,"8262":1,"8263":1,"8264":1,"8265":1,"8266":1,"8267":1,"8268":1,"8269":1,"8270":1,"8271":1,"8272":1,"8273":1,"8274":1,"8275":1,"8276":1,"8277":1,"8278":1,"8279":1,"8280":1,"8281":1,"8282":1,"8283":1,"8284":1,"8285":1,"8286":1,"8287":1,"8288":1,"8289":1,"8290":1,"8291":1,"8292":1,"8293":1,"8294":1,"8295":1,"8296":1,"8297":1,"8298":1,"8299":1,"8300":1,"8301":1,"8302":1,"8303":1,"8304":1,"8305":1,"8306":1,"8307":1,"8308":1,"8309":1,"8310":1,"8311":1,"8312":1,"8313":1,"8314":1,"8315":1,"8316":1,"8317":1,"8318":1,"8319":1,"8320":1,"8321":1,"8322":1,"8323":1,"8324":1,"8325":1,"8326":1,"8327":1,"8328":1,"8329":1,"8330":1,"8331":1,"8332":1,"8333":1,"8334":1,"8335":1,"8336":1,"8337":1,"8338":1,"8339":1,"8340":1,"8341":1,"8342":1,"8343":1,"8344":1,"8345":1,"8346":1,"8347":1,"8348":1,"8349":1,"8350":1,"8351":1,"8352":1,"8353":1,"8354":1,"8355":1,"8356":1,"8357":1,"8358":1,"8359":1,"8360":1,"8361":1,"8362":1,"8363":1,"8364":1,"8365":1,"8366":1,"8367":1,"8368":1,"8369":1,"8370":1,"8371":1,"8372":1,"8373":1,"8374":1,"8375":1,"8376":1,"8377":1,"8378":1,"8379":1,"8380":1,"8381":1,"8382":1,"8383":1,"8384":1,"8385":1,"8386":1,"8387":1,"8388":1,"8389":1,"8390":1,"8391":1,"8392":1,"8393":1,"8394":1,"8395":1,"8396":1,"8397":1,"8398":1,"8399":1,"8400":1,"8401":1,"8402":1,"8403":1,"8404":1,"8405":1,"8406":1,"8407":1,"8408":1,"8409":1,"8410":1,"8411":1,"8412":1,"8413":1,"8414":1,"8415":1,"8416":1,"8417":1,"8418":1,"8419":1,"8420":1,"8421":1,"8422":1,"8423":1,"8424":1,"8425":1,"8426":1,"8427":1,"8428":1,"8429":1,"8430":1,"8431":1,"8432":1,"8433":1,"8434":1,"8435":1,"8436":1,"8437":1,"8438":1,"8439":1,"8440":1,"8441":1,"8442":1,"8443":1,"8444":1,"8445":1,"8446":1,"8447":1,"8448":1,"8449":1,"8450":1,"8451":1,"8452":1,"8453":1,"8454":1,"8455":1,"8456":1,"8457":1,"8458":1,"8459":1,"8460":1,"8461":1,"8462":1,"8463":1,"8464":1,"8465":1,"8466":1,"8467":1,"8468":1,"8469":1,"8470":1,"8471":1,"8472":1,"8473":1,"8474":1,"8475":1,"8476":1,"8477":1,"8478":1,"8479":1,"8480":1,"8481":1,"8482":1,"8483":1,"8484":1,"8485":1,"8486":1,"8487":1,"8488":1,"8489":1,"8490":1,"8491":1,"8492":1,"8493":1,"8494":1,"8495":1,"8496":1,"8497":1,"8498":1,"8499":1,"8500":1,"8501":1,"8502":1,"8503":1,"8504":1,"8505":1,"8506":1,"8507":1,"8508":1,"8509":1,"8510":1,"8511":1,"8512":1,"8513":1,"8514":1,"8515":1,"8516":1,"8517":1,"8518":1,"8519":1,"8520":1,"8521":1,"8522":1,"8523":1,"8524":1,"8525":1,"8526":1,"8527":1,"8528":1,"8529":1,"8530":1,"8531":1,"8532":1,"8533":1,"8534":1,"8535":1,"8536":1,"8537":1,"8538":1,"8539":1,"8540":1,"8541":1,"8542":1,"8543":1,"8544":1,"8545":1,"8546":1,"8547":1,"8548":1,"8549":1,"8550":1,"8551":1,"8552":1,"8553":1,"8554":1,"8555":1,"8556":1,"8557":1,"8558":1,"8559":1,"8560":1,"8561":1,"8562":1,"8563":1,"8564":1,"8565":1,"8566":1,"8567":1,"8568":1,"8569":1,"8570":1,"8571":1,"8572":1,"8573":1,"8574":1,"8575":1,"8576":1,"8577":1,"8578":1,"8579":1,"8580":1,"8581":1,"8582":1,"8583":1,"8584":1,"8585":1,"8586":1,"8587":1,"8588":1,"8589":1,"8590":1,"8591":1,"8592":1,"8593":1,"8594":1,"8595":1,"8596":1,"8597":1,"8598":1,"8599":1,"8600":1,"8601":1,"8602":1,"8603":1,"8604":1,"8605":1,"8606":1,"8607":1,"8608":1,"8609":1,"8610":1,"8611":1,"8612":1,"8613":1,"8614":1,"8615":1,"8616":1,"8617":1,"8618":1,"8619":1,"8620":1,"8621":1,"8622":1,"8623":1,"8624":1,"8625":1,"8626":1,"8627":1,"8628":1,"8629":1,"8630":1,"8631":1,"8632":1,"8633":1,"8634":1,"8635":1,"8636":1,"8637":1,"8638":1,"8639":1,"8640":1,"8641":1,"8642":1,"8643":1,"8644":1,"8645":1,"8646":1,"8647":1,"8648":1,"8649":1,"8650":1,"8651":1,"8652":1,"8653":1,"8654":1,"8655":1,"8656":1,"8657":1,"8658":1,"8659":1,"8660":1,"8661":1,"8662":1,"8663":1,"8664":1,"8665":1,"8666":1,"8667":1,"8668":1,"8669":1,"8670":1,"8671":1,"8672":1,"8673":1,"8674":1,"8675":1,"8676":1,"8677":1,"8678":1,"8679":1,"8680":1,"8681":1,"8682":1,"8683":1,"8684":1,"8685":1,"8686":1,"8687":1,"8688":1,"8689":1,"8690":1,"8691":1,"8692":1,"8693":1,"8694":1,"8695":1,"8696":1,"8697":1,"8698":1,"8699":1,"8700":1,"8701":1,"8702":1,"8703":1,"8704":1,"8705":1,"8706":1,"8707":1,"8708":1,"8709":1,"8710":1,"8711":1,"8712":1,"8713":1,"8714":1,"8715":1,"8716":1,"8717":1,"8718":1,"8719":1,"8720":1,"8721":1,"8722":1,"8723":1,"8724":1,"8725":1,"8726":1,"8727":1,"8728":1,"8729":1,"8730":1,"8731":1,"8732":1,"8733":1,"8734":1,"8735":1,"8736":1,"8737":1,"8738":1,"8739":1,"8740":1,"8741":1,"8742":1,"8743":1,"8744":1,"8745":1,"8746":1,"8747":1,"8748":1,"8749":1,"8750":1,"8751":1,"8752":1,"8753":1,"8754":1,"8755":1,"8756":1,"8757":1,"8758":1,"8759":1,"8760":1,"8761":1,"8762":1,"8763":1,"8764":1,"8765":1,"8766":1,"8767":1,"8768":1,"8769":1,"8770":1,"8771":1,"8772":1,"8773":1,"8774":1,"8775":1,"8776":1,"8777":1,"8778":1,"8779":1,"8780":1,"8781":1,"8782":1,"8783":1,"8784":1,"8785":1,"8786":1,"8787":1,"8788":1,"8789":1,"8790":1,"8791":1,"8792":1,"8793":1,"8794":1,"8795":1,"8796":1,"8797":1,"8798":1,"8799":1,"8800":1,"8801":1,"8802":1,"8803":1,"8804":1,"8805":1,"8806":1,"8807":1,"8808":1,"8809":1,"8810":1,"8811":1,"8812":1,"8813":1,"8814":1,"8815":1,"8816":1,"8817":1,"8818":1,"8819":1,"8820":1,"8821":1,"8822":1,"8823":1,"8824":1,"8825":1,"8826":1,"8827":1,"8828":1,"8829":1,"8830":1,"8831":1,"8832":1,"8833":1,"8834":1,"8835":1,"8836":1,"8837":1,"8838":1,"8839":1,"8840":1,"8841":1,"8842":1,"8843":1,"8844":1,"8845":1,"8846":1,"8847":1,"8848":1,"8849":1,"8850":1,"8851":1,"8852":1,"8853":1,"8854":1,"8855":1,"8856":1,"8857":1,"8858":1,"8859":1,"8860":1,"8861":1,"8862":1,"8863":1,"8864":1,"8865":1,"8866":1,"8867":1,"8868":1,"8869":1,"8870":1,"8871":1,"8872":1,"8873":1,"8874":1,"8875":1,"8876":1,"8877":1,"8878":1,"8879":1,"8880":1,"8881":1,"8882":1,"8883":1,"8884":1,"8885":1,"8886":1,"8887":1,"8888":1,"8889":1,"8890":1,"8891":1,"8892":1,"8893":1,"8894":1,"8895":1,"8896":1,"8897":1,"8898":1,"8899":1,"8900":1,"8901":1,"8902":1,"8903":1,"8904":1,"8905":1,"8906":1,"8907":1,"8908":1,"8909":1,"8910":1,"8911":1,"8912":1,"8913":1,"8914":1,"8915":1,"8916":1,"8917":1,"8918":1,"8919":1,"8920":1,"8921":1,"8922":1,"8923":1,"8924":1,"8925":1,"8926":1,"8927":1,"8928":1,"8929":1,"8930":1,"8931":1,"8932":1,"8933":1,"8934":1,"8935":1,"8936":1,"8937":1,"8938":1,"8939":1,"8940":1,"8941":1,"8942":1,"8943":1,"8944":1,"8945":1,"8946":1,"8947":1,"8948":1,"8949":1,"8950":1,"8951":1,"8952":1,"8953":1,"8954":1,"8955":1,"8956":1,"8957":1,"8958":1,"8959":1,"8960":1,"8961":1,"8962":1,"8963":1,"8964":1,"8965":1,"8966":1,"8967":1,"8968":1,"8969":1,"8970":1,"8971":1,"8972":1,"8973":1,"8974":1,"8975":1,"8976":1,"8977":1,"8978":1,"8979":1,"8980":1,"8981":1,"8982":1,"8983":1,"8984":1,"8985":1,"8986":1,"8987":1,"8988":1,"8989":1,"8990":1,"8991":1,"8992":1,"8993":1,"8994":1,"8995":1,"8996":1,"8997":1,"8998":1,"8999":1,"9000":1,"9001":1,"9002":1,"9003":1,"9004":1,"9005":1,"9006":1,"9007":1,"9008":1,"9009":1,"9010":1,"9011":1,"9012":1,"9013":1,"9014":1,"9015":1,"9016":1,"9017":1,"9018":1,"9019":1,"9020":1,"9021":1,"9022":1,"9023":1,"9024":1,"9025":1,"9026":1,"9027":1,"9028":1,"9029":1,"9030":1,"9031":1,"9032":1,"9033":1,"9034":1,"9035":1,"9036":1,"9037":1,"9038":1,"9039":1,"9040":1,"9041":1,"9042":1,"9043":1,"9044":1,"9045":1,"9046":1,"9047":1,"9048":1,"9049":1,"9050":1,"9051":1,"9052":1,"9053":1,"9054":1,"9055":1,"9056":1,"9057":1,"9058":1,"9059":1,"9060":1,"9061":1,"9062":1,"9063":1,"9064":1,"9065":1,"9066":1,"9067":1,"9068":1,"9069":1,"9070":1,"9071":1,"9072":1,"9073":1,"9074":1,"9075":1,"9076":1,"9077":1,"9078":1,"9079":1,"9080":1,"9081":1,"9082":1,"9083":1,"9084":1,"9085":1,"9086":1,"9087":1,"9088":1,"9089":1,"9090":1,"9091":1,"9092":1,"9093":1,"9094":1,"9095":1,"9096":1,"9097":1,"9098":1,"9099":1,"9100":1,"9101":1,"9102":1,"9103":1,"9104":1,"9105":1,"9106":1,"9107":1,"9108":1,"9109":1,"9110":1,"9111":1,"9112":1,"9113":1,"9114":1,"9115":1,"9116":1,"9117":1,"9118":1,"9119":1,"9120":1,"9121":1,"9122":1,"9123":1,"9124":1,"9125":1,"9126":1,"9127":1,"9128":1,"9129":1,"9130":1,"9131":1,"9132":1,"9133":1,"9134":1,"9135":1,"9136":1,"9137":1,"9138":1,"9139":1,"9140":1,"9141":1,"9142":1,"9143":1,"9144":1,"9145":1,"9146":1,"9147":1,"9148":1,"9149":1,"9150":1,"9151":1,"9152":1,"9153":1,"9154":1,"9155":1,"9156":1,"9157":1,"9158":1,"9159":1,"9160":1,"9161":1,"9162":1,"9163":1,"9164":1,"9165":1,"9166":1,"9167":1,"9168":1,"9169":1,"9170":1,"9171":1,"9172":1,"9173":1,"9174":1,"9175":1,"9176":1,"9177":1,"9178":1,"9179":1,"9180":1,"9181":1,"9182":1,"9183":1,"9184":1,"9185":1,"9186":1,"9187":1,"9188":1,"9189":1,"9190":1,"9191":1,"9192":1,"9193":1,"9194":1,"9195":1,"9196":1,"9197":1,"9198":1,"9199":1,"9200":1,"9201":1,"9202":1,"9203":1,"9204":1,"9205":1,"9206":1,"9207":1,"9208":1,"9209":1,"9210":1,"9211":1,"9212":1,"9213":1,"9214":1,"9215":1,"9216":1,"9217":1,"9218":1,"9219":1,"9220":1,"9221":1,"9222":1,"9223":1,"9224":1,"9225":1,"9226":1,"9227":1,"9228":1,"9229":1},"members":{"101":[1024,1044,1051,1067,1068],"102":[1029,1003,1008,1009,1013,1019,1038,1066,1078,1087],"103":[1011,1014,1020,1052,1001,1015,1028,1039,1058,1060,1061,1062,1098],"104":[1010,1025,1030,1041,1059,1002,1022,1026,1032,1036,1040,1048,1056,1069,1074],"105":[1012,1027,1031,1005,1007,1016,1018,1023,1033,1035,1037,1046,1050,1053,1072,1064],"106":[1004,1017,1034,1006,1021,1042,1045,1071,1057],"201":[1010,1011,1012,1014,1017,1020,1025,1027,1029,1030,1031,1034,1041,1059,1069,1071,1066,1078],"205":[1057],"202":[1001,1002,1003,1005,1006,1007,1008,1009,1013,1015,1016,1018,1019,1021,1022,1023,1024,1026,1028,1032,1033,1035,1036,1037,1038,1039,1040,1042,1044,1045,1046,1048,1050,1051,1053,1056,1058,1060,1061,1052,1072,1062,1064,1067,1068,1074,1087,1098],"203":[1004],"301":[1001,1002],"302":[1006,1021],"303":[1008,1009],"304":[1010,1059],"305":[1011,1014],"306":[1015,1023],"307":[1018,1022],"308":[1024,1003],"309":[1025,1029],"310":[1026,1051],"311":[1027,1031],"312":[1028],"313":[1030],"314":[1032,1019],"315":[1033,1038],"316":[1035,1048],"317":[1036,1058],"318":[1037,1046],"319":[1039,1042],"320":[1040,1053],"321":[1045,1050],"322":[1052,1061],"323":[1060],"401":[1001,1011,1014,1020,1061],"402":[1002,1010,1056,1022,1059,1074],"403":[1003,1008,1009,1013,1066,1087],"404":[1023,1050,1035,1018,1033,1043],"501":[1017,1018,1016],"502":[1001,1011,1014,1020],"503":[1013,1027,1059,1071,1064,1074],"504":[1061,1013,1022,1067,1071],"505":[1012,1005],"506":[1006,1021,1045,1034],"507":[1023,1050,1035],"2001":[1002,1001,1005,1025,1036,1032],"2002":[1018,1035],"2003":[1041,1029],"2101":[1007,1009,1046,1098],"2102":[1001,1035],"2103":[1011,1024],"2104":[1015,1024],"2105":[1031,1040],"2106":[1018,1009,1041,1048],"2107":[1032,1029],"2201":[1017,1003],"2301":[1001,1004],"2302":[1004,1035],"2303":[1013,1007],"2601":[1001,1002,1003,1004,1005,1006,1007,1010,1011,1013,1014,1015,1016,1017,1019,1020,1021,1023,1024,1025,1026,1027,1028,1030,1031,1032,1033,1034,1035,1036,1037,1040,1041,1045,1046,1048,1050,1053,1056,1057,1058,1060,1061,1069,1071,1072,1062,1064,1066,1067,1068,1074,1078,1098],"2602":[1008,1009,1012,1018,1022,1029,1038,1039,1042,1044,1051,1052,1059,1087],"7000":[1002,1014],"7001":[1002,1018],"7002":[1002,1056],"7003":[1001,1011],"7004":[1001,1014],"7005":[1001,1015],"7006":[1001,1020],"7007":[1001,1061],"7008":[1003,1013],"7009":[1006,1021],"7010":[1006,1027],"7011":[1006,1045],"7012":[1008,1009],"7013":[1011,1002],"7014":[1012],"7015":[1012,1002],"7016":[1013,1007],"7017":[1021,1045],"7018":[1023,1035],"7019":[1023,1050],"7020":[1027,1031],"7021":[1035,1050],"7022":[1060,1003],"7023":[1061,1011],"7024":[1061,1020],"2701":[1006,1037],"2702":[1015,1017],"2703":[1023,1029,1068],"2704":[1025,1030,1087],"2705":[1008,1046],"2706":[1060,1042,1040],"2801":[1021,1034,1040],"2802":[1006,1045,1053,1069,1071,1072],"2803":[1013,1027,1031,1064],"2804":[1003,1060,1066,1078],"2805":[1026,1030,1041,1051,1062],"2806":[1023,1029,1035,1050],"2807":[1012,1016],"2808":[1005,1024,1028],"2809":[1018],"2810":[1002,1010,1042,1056,1059,1074],"2811":[1001,1011,1014,1020,1061],"2812":[1015,1033,1052,1058],"2813":[1019,1036],"2814":[1025,1032],"2815":[1008,1009,1087],"2816":[1048],"2817":[1037,1038],"2901":[1002,1004,1020,1024,1026,1031,1046,1064,1066,1068,1098,1087],"2902":[1003,1005,1009,1010,1013,1014,1015,1017,1018,1019,1022,1023,1028,1029,1030,1038,1040,1041,1045,1048,1051,1058,1069,1071,1072,1078],"2903":[1001,1006,1008,1011,1016,1025,1027,1032,1035,1037,1039,1042,1053,1056,1059,1060,1061,1062,1067,1074],"2904":[1034,1007,1012,1021,1033,1036,1044,1050,1052,1057],"3001":[1004,1010,1041,1052,1061,1026,1028,1038,1042,1051,1053,1078,1087],"3002":[1004,1005,1006,1008,1009,1010,1011,1014,1040,1019,1026,1029,1031,1039,1042,1046,1051,1053,1059,1069,1078,1098],"3003":[1001,1002,1003,1006,1007,1008,1009,1011,1012,1013,1014,1015,1017,1018,1020,1024,1027,1030,1032,1035,1045,1056,1060,1016,1019,1021,1022,1023,1026,1029,1031,1033,1034,1036,1037,1039,1044,1046,1048,1050,1057,1058,1059,1069,1071,1072,1064,1066,1068,1098],"3004":[1001,1007,1013,1015,1017,1020,1024,1030,1045,1060,1016,1021,1023,1025,1034,1062,1064,1068,1067,1074],"3101":[1001,1002,1003,1004,1005,1006,1007,1008,1009,1010,1011,1012,1013,1014,1015,1017,1018,1020,1024,1027,1030,1032,1035,1040,1041,1045,1056,1060,1061,1016,1019,1021,1022,1023,1025,1026,1028,1029,1031,1033,1034,1036,1037,1038,1039,1042,1044,1048,1050,1051,1053,1057,1058,1059,1071,1072,1062,1064,1066,1067,1068,1074,1069,1087,1078],"3102":[1052,1019,1034,1046,1098],"2523":[1003,1006,1007,1009,1011,1015,1016,1024,1025,1034,1017,1064,1067,1068],"2509":[1018,1039,1059],"2512":[1002,1007,1011,1013,1015,1021,1023,1024,1027,1034,1044,1058,1064],"2510":[1001,1003,1008,1016,1026,1031,1033,1035,1037,1017,1057,1069],"2530":[1046,1034,1098],"2506":[1001,1007,1013,1015,1021,1023,1024,1025,1030,1034,1045,1017,1068,1074],"2516":[1001,1008,1015,1018,1019,1021,1037,1045,1048,1057,1072,1068,1078],"2525":[1046,1098],"2522":[1005,1011,1016,1026,1031,1004,1069],"2531":[1046],"2514":[1009,1022,1039,1044,1059],"2505":[1003,1007,1015,1016,1020,1026,1032,1036,1050,1017,1057,1072],"2504":[1009,1051],"2521":[1008,1012,1051,1059,1040],"2502":[1038,1061],"2515":[1007,1013,1016,1020,1023,1024,1025,1030,1036,1045,1056,1017,1057,1067,1068],"2511":[1006,1008,1010,1019,1053,1078],"2518":[1006,1010,1019],"2501":[1019,1098],"2513":[1010,1028,1038,1041,1051,1053,1087],"2519":[1001,1003,1008,1014,1015,1017,1068],"2517":[1009,1012,1022,1044,1059],"2508":[1008],"2507":[1014,1042],"2529":[1046,1098],"3201":[1022,1067],"3204":[1042,1003,1005,1008,1013,1018,1020,1026,1027,1031,1032,1040,1041,1046,1057,1060,1061,1072,1066,1074,1051],"3202":[1011,1036,1052,1069,1028,1048],"3203":[1006,1007,1010,1012,1014,1015,1017,1023,1024,1025,1029,1030,1035,1037,1071,1064,1068,1087,1098,1033,1038,1058],"3205":[1001,1002,1004,1009,1016,1019,1021,1045,1056,1062,1078,1034,1044,1053,1059],"3206":[1050,1039],"8001":[1001,1003],"8002":[1001,1004],"8003":[1001,1013],"8004":[1001,1015],"8005":[1001,1017],"8006":[1001,1022],"8007":[1001,1027],"8008":[1001,1038],"8009":[1001,1040],"8010":[1001],"8011":[1001,1045],"8012":[1001],"8013":[1001,1056],"8014":[1001,1058],"8015":[1001,1059],"8016":[1001,1060],"8017":[1002,1003],"8018":[1002,1004],"8019":[1002,1013],"8020":[1002,1015],"8021":[1002,1017],"8022":[1002,1022],"8023":[1002,1027],"8024":[1002,1038],"8025":[1002,1040],"8026":[1002],"8027":[1002,1045],"8028":[1002],"8029":[1002,1056],"8030":[1002,1058],"8031":[1002,1059],"8032":[1002,1060],"8033":[1003,1007],"8034":[1003,1009],"8035":[1003,1018],"8036":[1003,1021],"8037":[1003,1023],"8038":[1003,1035],"8039":[1003,1046],"8040":[1003,1048],"8041":[1003],"8042":[1003,1050],"8043":[1004,1007],"8044":[1004,1009],"8045":[1004,1018],"8046":[1004,1021],"8047":[1004,1023],"8048":[1004,1035],"8049":[1004,1046],"8050":[1004,1048],"8051":[1004],"8052":[1005,1003],"8053":[1005,1004],"8054":[1005,1013],"8055":[1005,1015],"8056":[1005,1017],"8057":[1005,1022],"8058":[1005,1027],"8059":[1005,1038],"8060":[1005,1040],"8061":[1005],"8062":[1005,1045],"8063":[1005],"8064":[1005,1056],"8065":[1005,1058],"8066":[1005,1059],"8067":[1005,1060],"8068":[1006,1004],"8069":[1006,1022],"8070":[1006,1045],"8071":[1006],"8072":[1007,1018],"8073":[1007,1021],"8074":[1007,1023],"8075":[1007,1035],"8076":[1007,1048],"8077":[1009,1018],"8078":[1009,1021],"8079":[1009,1023],"8080":[1009,1035],"8081":[1009,1048],"8082":[1010,1003],"8083":[1010,1004],"8084":[1010,1013],"8085":[1010,1015],"8086":[1010,1017],"8087":[1010,1022],"8088":[1010,1027],"8089":[1010,1038],"8090":[1010,1040],"8091":[1010],"8092":[1010,1045],"8093":[1010],"8094":[1010,1056],"8095":[1010,1058],"8096":[1010,1059],"8097":[1010,1060],"8098":[1013,1007],"8099":[1013,1009],"8100":[1013,1018],"8101":[1013,1021],"8102":[1013,1023],"8103":[1013,1035],"8104":[1013,1046],"8105":[1013,1048],"8106":[1013],"8107":[1013,1050],"8108":[1014,1004],"8109":[1014,1007],"8110":[1014,1009],"8111":[1014,1022],"8112":[1014,1045],"8113":[1014,1046],"8114":[1014],"8115":[1014],"8116":[1015,1006],"8117":[1015,1050],"8118":[1016,1003],"8119":[1016,1004],"8120":[1016,1013],"8121":[1016,1015],"8122":[1016,1017],"8123":[1016,1022],"8124":[1016,1027],"8125":[1016,1038],"8126":[1016,1040],"8127":[1016],"8128":[1016,1045],"8129":[1016],"8130":[1016,1056],"8131":[1016,1058],"8132":[1016,1059],"8133":[1016,1060],"8134":[1017,1007],"8135":[1017,1009],"8136":[1017,1018],"8137":[1017,1021],"8138":[1017,1023],"8139":[1017,1035],"8140":[1017,1046],"8141":[1017,1048],"8142":[1017],"8143":[1017,1050],"8144":[1019,1004],"8145":[1019,1007],"8146":[1019,1009],"8147":[1019,1022],"8148":[1019,1045],"8149":[1019,1046],"8150":[1019],"8151":[1019],"8152":[1020,1004],"8153":[1020,1015],"8154":[1020,1027],"8155":[1020,1038],"8156":[1020,1040],"8157":[1020],"8158":[1020,1045],"8159":[1020,1058],"8160":[1020,1059],"8161":[1020,1060],"8162":[1025,1003],"8163":[1025,1004],"8164":[1025,1013],"8165":[1025,1015],"8166":[1025,1017],"8167":[1025,1022],"8168":[1025,1027],"8169":[1025,1038],"8170":[1025,1040],"8171":[1025],"8172":[1025,1045],"8173":[1025],"8174":[1025,1056],"8175":[1025,1058],"8176":[1025,1059],"8177":[1025,1060],"8178":[1027,1006],"8179":[1027,1050],"8180":[1028,1004],"8181":[1028,1007],"8182":[1028,1009],"8183":[1028,1022],"8184":[1028,1045],"8185":[1028,1046],"8186":[1028],"8187":[1028],"8188":[1029,1004],"8189":[1029,1015],"8190":[1029,1018],"8191":[1029,1021],"8192":[1029,1023],"8193":[1029,1027],"8194":[1029,1035],"8195":[1029,1038],"8196":[1029,1040],"8197":[1029],"8198":[1029,1045],"8199":[1029,1048],"8200":[1029,1058],"8201":[1029,1059],"8202":[1029,1060],"8203":[1030,1003],"8204":[1030,1004],"8205":[1030,1013],"8206":[1030,1015],"8207":[1030,1017],"8208":[1030,1022],"8209":[1030,1027],"8210":[1030,1038],"8211":[1030,1040],"8212":[1030],"8213":[1030,1045],"8214":[1030],"8215":[1030,1056],"8216":[1030,1058],"8217":[1030,1059],"8218":[1030,1060],"8219":[1032,1003],"8220":[1032,1004],"8221":[1032,1013],"8222":[1032,1015],"8223":[1032,1017],"8224":[1032,1022],"8225":[1032,1027],"8226":[1032,1038],"8227":[1032,1040],"8228":[1032],"8229":[1032,1045],"8230":[1032],"8231":[1032,1056],"8232":[1032,1058],"8233":[1032,1059],"8234":[1032,1060],"8235":[1033,1003],"8236":[1033,1004],"8237":[1033,1013],"8238":[1033,1015],"8239":[1033,1017],"8240":[1033,1022],"8241":[1033,1027],"8242":[1033,1038],"8243":[1033,1040],"8244":[1033],"8245":[1033,1045],"8246":[1033],"8247":[1033,1056],"8248":[1033,1058],"8249":[1033,1059],"8250":[1033,1060],"8251":[1036,1003],"8252":[1036,1004],"8253":[1036,1013],"8254":[1036,1015],"8255":[1036,1017],"8256":[1036,1022],"8257":[1036,1027],"8258":[1036,1038],"8259":[1036,1040],"8260":[1036],"8261":[1036,1045],"8262":[1036],"8263":[1036,1056],"8264":[1036,1058],"8265":[1036,1059],"8266":[1036,1060],"8267":[1037,1004],"8268":[1037,1007],"8269":[1037,1009],"8270":[1037,1022],"8271":[1037,1045],"8272":[1037,1046],"8273":[1037],"8274":[1037],"8275":[1038,1006],"8276":[1038,1050],"8277":[1039,1003],"8278":[1039,1007],"8279":[1039,1009],"8280":[1039,1013],"8281":[1039,1017],"8282":[1039,1046],"8283":[1039],"8284":[1039,1050],"8285":[1040,1006],"8286":[1040,1050],"8287":[1041,1004],"8288":[1041,1015],"8289":[1041,1018],"8290":[1041,1021],"8291":[1041,1023],"8292":[1041,1027],"8293":[1041,1035],"8294":[1041,1038],"8295":[1041,1040],"8296":[1041],"8297":[1041,1045],"8298":[1041,1048],"8299":[1041,1058],"8300":[1041,1059],"8301":[1041,1060],"8302":[1042,1004],"8303":[1042,1007],"8304":[1042,1009],"8305":[1042,1022],"8306":[1042,1045],"8307":[1042,1046],"8308":[1042],"8309":[1042],"8310":[1006],"8311":[1050],"8312":[1044,1004],"8313":[1044,1007],"8314":[1044,1009],"8315":[1044,1022],"8316":[1044,1045],"8317":[1044,1046],"8318":[1044],"8319":[1044],"8320":[1045,1007],"8321":[1045,1009],"8322":[1045,1018],"8323":[1045,1021],"8324":[1045,1023],"8325":[1045,1035],"8326":[1045,1046],"8327":[1045,1048],"8328":[1045],"8329":[1046,1018],"8330":[1046,1021],"8331":[1046,1023],"8332":[1046,1035],"8333":[1046,1048],"8334":[1003],"8335":[1004],"8336":[1013],"8337":[1015],"8338":[1017],"8339":[1022],"8340":[1027],"8341":[1038],"8342":[1040],"8344":[1045],"8346":[1056],"8347":[1058],"8348":[1059],"8349":[1060],"8350":[1018],"8351":[1021],"8352":[1023],"8353":[1035],"8354":[1048],"8355":[1050,1004],"8356":[1050,1045],"8357":[1051,1012],"8358":[1051,1015],"8359":[1051,1027],"8360":[1051,1031],"8361":[1051,1038],"8362":[1051,1039],"8363":[1051,1040],"8364":[1051],"8365":[1051,1050],"8366":[1051,1052],"8367":[1051,1053],"8368":[1051,1058],"8369":[1051,1059],"8370":[1051,1060],"8371":[1051,1061],"8372":[1052,1003],"8373":[1052,1007],"8374":[1052,1009],"8375":[1052,1013],"8376":[1052,1017],"8377":[1052,1046],"8378":[1052],"8379":[1052,1050],"8380":[1003],"8381":[1004],"8382":[1013],"8383":[1015],"8384":[1017],"8385":[1022],"8386":[1027],"8387":[1038],"8388":[1040],"8390":[1045],"8392":[1056],"8393":[1058],"8394":[1059],"8395":[1060],"8396":[1056,1004],"8397":[1056,1045],"8398":[1057,1004],"8399":[1057,1015],"8400":[1057,1018],"8401":[1057,1021],"8402":[1057,1023],"8403":[1057,1027],"8404":[1057,1035],"8405":[1057,1038],"8406":[1057,1040],"8407":[1057],"8408":[1057,1045],"8409":[1057,1048],"8410":[1057,1058],"8411":[1057,1059],"8412":[1057,1060],"8413":[1058,1006],"8414":[1058,1050],"8415":[1059,1006],"8416":[1059,1050],"8417":[1060,1006],"8418":[1060,1050],"8419":[1061,1003],"8420":[1061,1007],"8421":[1061,1009],"8422":[1061,1013],"8423":[1061,1017],"8424":[1061,1046],"8425":[1061],"8426":[1061,1050],"508":[1030,1052],"509":[1041,1052],"2401":[1004],"2402":[1017,1057],"2403":[1006,1045,1069,1071,1072,1053,1021,1034,1040],"2404":[1003,1013,1027,1030,1041,1060,1062,1064,1066,1051,1031,1078,1026],"2405":[1024,1035,1029,1005,1012,1016,1023,1028,1050],"2406":[1001,1002,1010,1011,1014,1018,1056,1061,1074,1042,1020,1059],"2407":[1032,1052,1036,1015,1019,1025,1033,1058],"2409":[1008,1009,1087,1039,1046],"2603":[1001,1002,1006,1007,1013,1024,1027,1035,1041,1045,1052,1056,1060,1071,1064,1066,1067,1074,1031,1044,1036,1029,1057,1012,1015,1020,1023,1025,1028,1033,1037,1038,1050,1058,1040],"2604":[1003,1004,1008,1009,1010,1011,1014,1017,1018,1030,1032,1061,1069,1072,1062,1068,1051,1053,1098,1042,1087,1078,1005,1016,1019,1021,1022,1026,1034,1039,1046,1048,1059],"510":[1001,1052],"324":[1069,1071],"511":[1041,1069],"512":[1069,1028],"2202":[1004,1069],"7025":[1069,1071],"7026":[1072,1069],"7027":[1071,1072],"8427":[1069,1018],"8428":[1069,1021],"8429":[1069,1023],"8430":[1069,1035],"8431":[1069,1048],"8432":[1069,1007],"8433":[1069,1009],"8434":[1069,1046],"8435":[1069],"8436":[1069,1006],"8437":[1069,1050],"8438":[1069,1020],"8439":[1069,1056],"8440":[1069,1029],"8441":[1069,1041],"8442":[1069,1057],"8443":[1069,1001],"8444":[1069,1002],"8445":[1069,1005],"8446":[1069,1010],"8447":[1069,1016],"8448":[1069,1025],"8449":[1069,1030],"8450":[1069,1032],"8451":[1069,1033],"8452":[1069,1036],"8453":[1069],"8454":[1069],"8455":[1069,1014],"8456":[1069,1019],"8457":[1069,1028],"8458":[1069,1037],"8459":[1069,1042],"8460":[1069,1044],"8461":[1007],"8462":[1009],"8463":[1046],"8465":[1067],"8466":[1068],"8467":[1050],"8468":[1003],"8469":[1013],"8470":[1017],"8471":[1051],"8472":[1071,1006],"8473":[1071,1050],"8474":[1071,1020],"8475":[1071,1029],"8476":[1071,1041],"8477":[1071,1057],"8478":[1071,1064],"8479":[1071,1001],"8480":[1071,1002],"8481":[1071,1005],"8482":[1071,1010],"8483":[1071,1016],"8484":[1071,1025],"8485":[1071,1030],"8486":[1071,1032],"8487":[1071,1033],"8488":[1071,1036],"8489":[1071],"8490":[1071],"8491":[1071,1051],"8492":[1072,1018],"8493":[1072,1021],"8494":[1072,1023],"8495":[1072,1035],"8496":[1072,1048],"8497":[1072,1007],"8498":[1072,1009],"8499":[1072,1046],"8500":[1072],"8501":[1072,1067],"8502":[1072,1068],"8503":[1072,1006],"8504":[1072,1050],"8505":[1072,1020],"8506":[1072,1056],"8507":[1072,1029],"8508":[1072,1041],"8509":[1072,1057],"8510":[1072,1064],"8511":[1072,1001],"8512":[1072,1002],"8513":[1072,1005],"8514":[1072,1010],"8515":[1072,1016],"8516":[1072,1025],"8517":[1072,1030],"8518":[1072,1032],"8519":[1072,1033],"8520":[1072,1036],"8521":[1072],"8522":[1072],"8523":[1072,1014],"8524":[1072,1019],"8525":[1072,1028],"8526":[1072,1037],"8527":[1072,1042],"8528":[1072,1044],"8529":[1062,1006],"8530":[1062,1050],"8531":[1062,1020],"8532":[1062,1029],"8533":[1062,1041],"8534":[1062,1057],"8535":[1062,1064],"8536":[1062,1001],"8537":[1062,1002],"8538":[1062,1005],"8539":[1062,1010],"8540":[1062,1016],"8541":[1062,1025],"8542":[1062,1030],"8543":[1062,1032],"8544":[1062,1033],"8545":[1062,1036],"8546":[1062],"8547":[1062],"8548":[1062,1051],"8549":[1018],"8550":[1021],"8551":[1023],"8552":[1035],"8553":[1048],"8554":[1050],"8555":[1064,1004],"8556":[1064,1045],"8557":[1064,1069],"8559":[1064,1015],"8560":[1064,1038],"8561":[1064,1040],"8562":[1064],"8563":[1064,1058],"8564":[1064,1060],"8565":[1064,1027],"8566":[1064,1059],"8569":[1064,1029],"8570":[1064,1041],"8571":[1064,1057],"8572":[1050],"8573":[1029],"8574":[1041],"8575":[1057],"8576":[1066,1007],"8577":[1066,1009],"8578":[1066,1046],"8579":[1066],"8580":[1066,1067],"8581":[1066,1068],"8582":[1066,1050],"8583":[1066,1003],"8584":[1066,1013],"8585":[1066,1017],"8586":[1066,1051],"8587":[1068,1018],"8588":[1068,1021],"8589":[1068,1023],"8590":[1068,1035],"8591":[1068,1048],"8592":[1068,1004],"8593":[1068,1045],"8594":[1068,1069],"8596":[1068,1003],"8597":[1068,1013],"8598":[1068,1017],"8599":[1068,1014],"8600":[1068,1019],"8601":[1068,1028],"8602":[1068,1037],"8603":[1068,1042],"8604":[1068,1044],"8605":[1068,1039],"8606":[1068,1052],"8607":[1068,1061],"8610":[1067,1018],"8611":[1067,1021],"8612":[1067,1023],"8613":[1067,1035],"8614":[1067,1048],"8615":[1067,1004],"8616":[1067,1045],"8617":[1067,1069],"8619":[1067,1003],"8620":[1067,1013],"8621":[1067,1017],"8622":[1067,1014],"8623":[1067,1019],"8624":[1067,1028],"8625":[1067,1037],"8626":[1067,1042],"8627":[1067,1044],"8628":[1067,1039],"8629":[1067,1052],"8630":[1067,1061],"8633":[1074,1006],"8634":[1074,1050],"8635":[1074,1020],"8636":[1074,1029],"8637":[1074,1041],"8638":[1074,1057],"8639":[1074,1064],"8640":[1074,1001],"8641":[1074,1002],"8642":[1074,1005],"8643":[1074,1010],"8644":[1074,1016],"8645":[1074,1025],"8646":[1074,1030],"8647":[1074,1032],"8648":[1074,1033],"8649":[1074,1036],"8650":[1074],"8651":[1074],"8652":[1074,1051],"326":[1071],"327":[1056,1062],"328":[1013],"329":[1064],"331":[1034,1066],"332":[1067,1068],"333":[1074],"334":[1072],"335":[1044],"337":[1020],"338":[1016],"513":[1060,1062,1066],"514":[1064],"515":[1067,1068],"516":[1013,1067],"517":[1003,1068],"518":[1002,1046,1031,1026,1004],"519":[1032,1044,1067,1068],"2004":[1059,1074],"2108":[1071],"2203":[1041,1068],"2204":[1027,1074],"2205":[1004,1074],"7028":[1003,1066],"7029":[1067,1068],"7030":[1059,1074],"7031":[1098],"7032":[1098],"2824":[1067],"2408":[1022,1044],"2007":[1003],"2008":[1057],"2009":[1008,1016,1024],"2010":[1046,1098],"2109":[1058],"2110":[1066],"2111":[1058],"2206":[1017],"2208":[1048],"8653":[1018],"8654":[1021],"8655":[1023],"8656":[1035],"8657":[1048],"8659":[1087],"8662":[1007],"8663":[1009],"8664":[1046],"8666":[1067],"8667":[1068],"8672":[1098],"8674":[1050],"8675":[1001],"8676":[1002],"8677":[1005],"8678":[1010],"8679":[1016],"8680":[1025],"8681":[1030],"8682":[1032],"8683":[1033],"8684":[1036],"8689":[1039],"8690":[1052],"8691":[1061],"8693":[1066],"8695":[1004],"8696":[1045],"8697":[1069],"8698":[1072],"8699":[1001],"8700":[1002],"8701":[1005],"8702":[1010],"8703":[1016],"8704":[1025],"8705":[1030],"8706":[1032],"8707":[1033],"8708":[1036],"8713":[1018],"8714":[1021],"8715":[1023],"8716":[1035],"8717":[1048],"8719":[1087],"8722":[1050],"8723":[1078,1022],"8724":[1078],"8725":[1078,1020],"8726":[1078,1039],"8727":[1078,1052],"8728":[1078,1061],"8729":[1078],"8730":[1078,1066],"8731":[1078],"8732":[1051],"8733":[1018],"8734":[1021],"8735":[1023],"8736":[1035],"8737":[1048],"8739":[1087],"8742":[1004],"8743":[1045],"8744":[1069],"8745":[1072],"8746":[1003],"8747":[1013],"8748":[1017],"8751":[1014],"8752":[1019],"8753":[1028],"8754":[1037],"8755":[1042],"8756":[1044],"8759":[1039],"8760":[1052],"8761":[1061],"8763":[1066],"8765":[1007],"8766":[1009],"8767":[1046],"8769":[1067],"8770":[1068],"8775":[1098],"8777":[1004],"8778":[1045],"8779":[1069],"8780":[1072],"8781":[1003],"8782":[1013],"8783":[1017],"8787":[1029],"8788":[1041],"8789":[1057],"8791":[1018],"8792":[1021],"8793":[1023],"8794":[1035],"8795":[1048],"8797":[1087],"8800":[1004],"8801":[1045],"8802":[1069],"8803":[1072],"8804":[1015],"8805":[1038],"8806":[1040],"8808":[1058],"8809":[1060],"8811":[1027],"8812":[1059],"8813":[1071],"8814":[1062],"8815":[1074],"8816":[1064],"8819":[1007],"8820":[1009],"8821":[1046],"8823":[1067],"8824":[1068],"8829":[1098],"8831":[1050],"8832":[1003],"8833":[1013],"8834":[1017],"8837":[1051],"8838":[1087,1007],"8839":[1087,1009],"8840":[1087,1046],"8841":[1087],"8842":[1087,1067],"8843":[1087,1068],"8845":[1087],"8846":[1087],"8847":[1087],"8848":[1087,1098],"8849":[1087],"8850":[1087,1004],"8851":[1087,1045],"8852":[1087,1069],"8853":[1087,1072],"8854":[1087,1003],"8855":[1087,1013],"8856":[1087,1017],"8858":[1087],"8859":[1087],"8861":[1087,1029],"8862":[1087,1041],"8863":[1087,1057],"8865":[1006],"8866":[1050],"8867":[1020],"8868":[1029],"8869":[1041],"8870":[1057],"8872":[1064],"8873":[1001],"8874":[1002],"8875":[1005],"8876":[1010],"8877":[1016],"8878":[1025],"8879":[1030],"8880":[1032],"8881":[1033],"8882":[1036],"8887":[1051],"8888":[1018],"8889":[1021],"8890":[1023],"8891":[1035],"8892":[1048],"8897":[1004],"8898":[1045],"8899":[1069],"8900":[1072],"8901":[1003],"8902":[1013],"8903":[1017],"8906":[1014],"8907":[1019],"8908":[1028],"8909":[1037],"8910":[1042],"8911":[1044],"8914":[1039],"8915":[1052],"8916":[1061],"8918":[1066],"8920":[1018],"8921":[1021],"8922":[1023],"8923":[1035],"8924":[1048],"8929":[1004],"8930":[1045],"8931":[1069],"8932":[1072],"8933":[1003],"8934":[1013],"8935":[1017],"8938":[1014],"8939":[1019],"8940":[1028],"8941":[1037],"8942":[1042],"8943":[1044],"8946":[1039],"8947":[1052],"8948":[1061],"8950":[1066],"8952":[1018],"8953":[1021],"8954":[1023],"8955":[1035],"8956":[1048],"8961":[1004],"8962":[1045],"8963":[1069],"8964":[1072],"8965":[1003],"8966":[1013],"8967":[1017],"8970":[1014],"8971":[1019],"8972":[1028],"8973":[1037],"8974":[1042],"8975":[1044],"8978":[1039],"8979":[1052],"8980":[1061],"8982":[1066],"8984":[1007],"8985":[1009],"8986":[1046],"8988":[1067],"8989":[1068],"8994":[1098],"8996":[1022],"8998":[1004],"8999":[1045],"9000":[1069],"9001":[1072],"9002":[1007],"9003":[1009],"9004":[1046],"9006":[1067],"9007":[1068],"9012":[1098],"9014":[1004],"9015":[1045],"9016":[1069],"9017":[1072],"9018":[1003],"9019":[1013],"9020":[1017],"9025":[1029],"9026":[1041],"9027":[1057],"9029":[1022],"9031":[1004],"9032":[1045],"9033":[1069],"9034":[1072],"9035":[1015],"9036":[1038],"9037":[1040],"9039":[1058],"9040":[1060],"9042":[1027],"9043":[1059],"9044":[1071],"9045":[1062],"9046":[1074],"9047":[1003],"9048":[1013],"9049":[1017],"9052":[1056],"9054":[1022],"9056":[1004],"9057":[1045],"9058":[1069],"9059":[1072],"9060":[1015],"9061":[1038],"9062":[1040],"9064":[1058],"9065":[1060],"9067":[1027],"9068":[1059],"9069":[1071],"9070":[1062],"9071":[1074],"9072":[1003],"9073":[1013],"9074":[1017],"9077":[1056],"9079":[1098,1018],"9080":[1098,1021],"9081":[1098,1023],"9082":[1098,1035],"9083":[1098,1048],"9087":[1098],"9088":[1098,1004],"9089":[1098,1045],"9090":[1098,1069],"9091":[1098,1072],"9092":[1098,1003],"9093":[1098,1013],"9094":[1098,1017],"9096":[1098],"9097":[1098,1014],"9098":[1098,1019],"9099":[1098,1028],"9100":[1098,1037],"9101":[1098,1042],"9102":[1098,1044],"9104":[1098],"9105":[1098,1039],"9106":[1098,1052],"9107":[1098,1061],"9108":[1098],"9109":[1098,1066],"9111":[1007],"9112":[1009],"9113":[1046],"9115":[1067],"9116":[1068],"9123":[1022],"9125":[1004],"9126":[1045],"9127":[1069],"9128":[1072],"9129":[1018],"9130":[1021],"9131":[1023],"9132":[1035],"9133":[1048],"9138":[1007],"9139":[1009],"9140":[1046],"9142":[1067],"9143":[1068],"9150":[1050],"9151":[1001],"9152":[1002],"9153":[1005],"9154":[1010],"9155":[1016],"9156":[1025],"9157":[1030],"9158":[1032],"9159":[1033],"9160":[1036],"9165":[1039],"9166":[1052],"9167":[1061],"9169":[1066],"9171":[1018],"9172":[1021],"9173":[1023],"9174":[1035],"9175":[1048],"9180":[1004],"9181":[1045],"9182":[1069],"9183":[1072],"9184":[1003],"9185":[1013],"9186":[1017],"9189":[1014],"9190":[1019],"9191":[1028],"9192":[1037],"9193":[1042],"9194":[1044],"9197":[1039],"9198":[1052],"9199":[1061],"9201":[1066],"9203":[1007],"9204":[1009],"9205":[1046],"9207":[1067],"9208":[1068],"9215":[1004],"9216":[1045],"9217":[1069],"9218":[1072],"9219":[1003],"9220":[1013],"9221":[1017],"9226":[1029],"9227":[1041],"9228":[1057],"341":[1098],"342":[1078],"2532":[1019,1098],"2533":[1098],"405":[1006,1021,1034,1045,1071],"406":[1004,1017,1057],"407":[1007,1005,1012,1016,1037,1046],"408":[1027,1031,1064,1065],"409":[1053,1072],"410":[1025,1032,1036],"411":[1026,1030,1041,1069],"412":[1040,1048,1049,1100],"413":[1028,1039,1098,1099],"414":[1015,1052,1058],"415":[1060,1062],"416":[1029,1038,1078],"417":[1019,1047],"419":[1024,1044,1051],"420":[1067,1068],"520":[1046,1098,1099,1100],"521":[1065,1078],"522":[1067],"523":[1001,1002,1006,1007,1013,1016,1030,1035],"524":[1017,1018,1016,1012,1004,1005,1010,1015,1011,1014],"525":[1007,1008,1009,1002,1001,1003,1013],"526":[1002,1064,1065,1066],"527":[1052,1019],"528":[1052,1007],"529":[1052,1036],"530":[1052,1046],"531":[1052,1024],"532":[1052,1059],"533":[1052,1060],"534":[1052,1010],"535":[1052,1020],"536":[1052,1011],"537":[1052,1015],"538":[1052,1033],"539":[1052,1056],"540":[1052,1058],"541":[1052,1061],"542":[1052,1022],"543":[1052,1038],"544":[1052],"545":[1052,1006],"546":[1052,1039],"547":[1052,1100],"548":[1052],"549":[1052],"550":[1052,1047],"551":[1052,1021],"2707":[1028,1052],"2708":[1100],"2710":[1064,1035],"2711":[1024,1098],"2712":[1012],"2713":[1038],"2714":[1018],"2716":[1031,1065],"2717":[1072,1027],"2719":[1066,1032],"2720":[1041,1043],"2721":[1005],"2722":[1051,1074],"2723":[1020],"2724":[1002],"2725":[1001],"2726":[1034,1062],"2727":[1045,1078],"2825":[1057],"2822":[1022],"2823":[1047],"2826":[1046],"2827":[1007,1099],"2828":[1068],"2534":[1019],"2503":[1072,1045,1003,1013,1018,1009,1068],"2524":[1050,1074,1033,1032],"3301":[1052,1060,1066,1062,1071,1029],"3401":[1052,1007,1008,1019,1030,1034,1037,1044,1046,1048,1053,1056,1060,1062,1064,1066,1074,1098,1099,1100],"3501":[1001,1003,1007,1015,1016,1017,1020,1023,1026,1027,1030,1031,1033,1035,1036,1037,1040,1047,1049,1050,1056,1057,1061,1062,1067,1068,1069,1072,1074],"3502":[1008,1009,1018,1029,1039,1044,1051,1059],"3503":[1001,1003,1007,1013,1015,1017,1018,1021,1023,1024,1027,1030,1034,1036,1037,1040,1045,1047,1048,1050,1056,1057,1058,1059,1060,1062,1064,1067,1068,1072,1074],"3504":[1001,1003,1006,1007,1008,1009,1012,1013,1015,1016,1017,1018,1019,1020,1021,1023,1024,1030,1034,1035,1036,1037,1044,1045,1047,1048,1053,1057,1058,1060,1061,1062,1065,1066,1064,1067,1068,1071,1072,1074],"3505":[1006,1019,1028,1029,1034,1043,1046,1052,1066,1098,1099,1100],"3506":[1002,1007,1008,1010,1014,1017,1019,1025,1036,1037,1038,1042,1046,1047,1049,1067,1099],"3507":[1004,1005,1008,1011,1012,1016,1019,1026,1031,1032,1033,1040,1050,1051,1059,1069,1074],"3508":[1010,1028,1038,1041,1042,1046,1051,1052,1053,1061,1065,1078,1087],"3509":[1002,1004,1005,1006,1008,1009,1010,1011,1012,1014,1016,1019,1022,1042,1043,1044,1046,1051,1053,1057,1059,1061,1062,1065,1069,1078,1098,1099,1100],"2410":[1037,1038,1048],"2411":[1098]}}
```
Character id → name map: 1001=Special Week, 1002=Silence Suzuka, 1003=Tokai Teio, 1004=Maruzensky, 1005=Fuji Kiseki, 1006=Oguri Cap, 1007=Gold Ship, 1008=Vodka, 1009=Daiwa Scarlet, 1010=Taiki Shuttle, 1011=Grass Wonder, 1012=Hishi Amazon, 1013=Mejiro McQueen, 1014=El Condor Pasa, 1015=T.M. Opera O, 1016=Narita Brian, 1017=Symboli Rudolf, 1018=Air Groove, 1019=Agnes Digital, 1020=Seiun Sky, 1021=Tamamo Cross, 1022=Fine Motion, 1023=Biwa Hayahide, 1024=Mayano Top Gun, 1025=Manhattan Cafe, 1026=Mihono Bourbon, 1027=Mejiro Ryan, 1028=Hishi Akebono, 1029=Yukino Bijin, 1030=Rice Shower, 1031=Ines Fujin, 1032=Agnes Tachyon, 1033=Admire Vega, 1034=Inari One, 1035=Winning Ticket, 1036=Air Shakur, 1037=Eishin Flash, 1038=Curren Chan, 1039=Kawakami Princess, 1040=Gold City, 1041=Sakura Bakushin O, 1042=Seeking the Pearl, 1043=Shinko Windy, 1044=Sweep Tosho, 1045=Super Creek, 1046=Smart Falcon, 1047=Zenno Rob Roy, 1048=Tosen Jordan, 1049=Nakayama Festa, 1050=Narita Taishin, 1051=Nishino Flower, 1052=Haru Urara, 1053=Bamboo Memory, 1054=Biko Pegasus, 1055=Marvelous Sunday, 1056=Matikanefukukitaru, 1057=Mr. C.B., 1058=Meisho Doto, 1059=Mejiro Dober, 1060=Nice Nature, 1061=King Halo, 1062=Matikanetannhauser, 1063=Ikuno Dictus, 1064=Mejiro Palmer, 1065=Daitaku Helios, 1066=Twin Turbo, 1067=Satono Diamond, 1068=Kitasan Black, 1069=Sakura Chiyono O, 1070=Sirius Symboli, 1071=Mejiro Ardan, 1072=Yaeno Muteki, 1073=Tsurumaru Tsuyoshi, 1074=Mejiro Bright, 1076=Sakura Laurel, 1077=Narita Top Road, 1078=Yamanin Zephyr, 1083=Symboli Kris S, 1084=Tanino Gimlet, 1085=Daiichi Ruby, 1086=Mejiro Ramonu, 1087=Aston Machan, 1088=Satono Crown, 1089=Cheval Grand, 1093=K.S.Miracle, 1094=Jungle Pocket, 1098=Copano Rickey, 1099=Hokko Tarumae, 1100=Wonder Acute, 1104=Katsuragi Ace, 1105=Neo Universe, 1106=Hishi Miracle, 1107=Tap Dance City, 2001=Happy Meek, 2002=Bitter Glasse, 2003=Little Cocon, 2004=Montjeu, 9001=Tazuna Hayakawa, 9002=Director Akikawa, 9003=Etsuko Otonashi, 9004=Trainer Kiryuin, 9005=Sasami Anshinzawa, 9006=Riko Kashimoto, 9008=Light Hello, 9040=Darley Arabian, 9041=Godolphin Barb, 9042=Byerley Turk

## D11. Trackblazer shop items (single_mode_free_shop_item/effect, exact)

Item names come from the in-game item text; costs in Shop Coins; `limit` = max owned. Decoded effect codes: `1:target,amount` = parameter gain (target 1-5 = Spd/Sta/Pow/Gut/Wit, 10 = Energy, 11 = Max Energy, 20 = Mood); `2:command,1` = permanent +1 facility level (101 Spd, 105 Sta, 102 Pow, 103 Gut, 106 Wit); `3:mode,chara,amount` = bond (+5 to Akikawa 9002, or mode 1 = all supports); `6:1,id` = grant good condition, `6:2,id` = cure bad condition id; `10` = reshuffle supports; `11:command,pct/turns` = training bonus % (command 0 = all facilities); `12:command,pct` = extra energy cost %; `13` = failure 0%; `14:6,pct` = race bonus %, `14:40,pct` = fan gain %.

| item_id | Name | Cost | Limit | Effects (type:v1,v2,v3,v4 /turns) |
|---|---|---|---|---|
| 1001 | Speed Notepad | 10 | 5 | 1:1,3,0,0/0t |
| 1002 | Stamina Notepad | 10 | 5 | 1:2,3,0,0/0t |
| 1003 | Power Notepad | 10 | 5 | 1:3,3,0,0/0t |
| 1004 | Guts Notepad | 10 | 5 | 1:4,3,0,0/0t |
| 1005 | Wit Notepad | 10 | 5 | 1:5,3,0,0/0t |
| 1101 | Speed Manual | 15 | 5 | 1:1,7,0,0/0t |
| 1102 | Stamina Manual | 15 | 5 | 1:2,7,0,0/0t |
| 1103 | Power Manual | 15 | 5 | 1:3,7,0,0/0t |
| 1104 | Guts Manual | 15 | 5 | 1:4,7,0,0/0t |
| 1105 | Wit Manual | 15 | 5 | 1:5,7,0,0/0t |
| 1201 | Speed Scroll | 30 | 5 | 1:1,15,0,0/0t |
| 1202 | Stamina Scroll | 30 | 5 | 1:2,15,0,0/0t |
| 1203 | Power Scroll | 30 | 5 | 1:3,15,0,0/0t |
| 1204 | Guts Scroll | 30 | 5 | 1:4,15,0,0/0t |
| 1205 | Wit Scroll | 30 | 5 | 1:5,15,0,0/0t |
| 2001 | Vita 20 | 35 | 5 | 1:10,20,0,0/0t |
| 2002 | Vita 40 | 55 | 5 | 1:10,40,0,0/0t |
| 2003 | Vita 65 | 75 | 5 | 1:10,65,0,0/0t |
| 2101 | Royal Kale Juice | 70 | 5 | 1:10,100,0,0/0t; 1:20,-1,0,0/0t |
| 2201 | Energy Drink MAX | 30 | 5 | 1:11,4,0,0/0t; 1:10,5,0,0/0t |
| 2202 | Energy Drink MAX EX | 50 | 5 | 1:11,8,0,0/0t |
| 2301 | Plain Cupcake | 30 | 5 | 1:20,1,0,0/0t |
| 2302 | Berry Sweet Cupcake | 55 | 5 | 1:20,2,0,0/0t |
| 3001 | Yummy Cat Food | 10 | 5 | 3:2,9002,5,0/0t |
| 3101 | Grilled Carrots | 40 | 5 | 3:1,0,5,0/0t |
| 4001 | Pretty Mirror | 150 | 5 | 6:1,8,0,0/0t |
| 4002 | Reporter's Binoculars | 150 | 5 | 6:1,9,0,0/0t |
| 4003 | Master Practice Guide | 150 | 5 | 6:1,10,0,0/0t |
| 4004 | Scholar's Hat | 280 | 5 | 6:1,7,0,0/0t |
| 4101 | Fluffy Pillow | 15 | 5 | 6:2,1,0,0/0t |
| 4102 | Pocket Planner | 15 | 5 | 6:2,2,0,0/0t |
| 4103 | Rich Hand Cream | 15 | 5 | 6:2,3,0,0/0t |
| 4104 | Smart Scale | 15 | 5 | 6:2,4,0,0/0t |
| 4105 | Aroma Diffuser | 15 | 5 | 6:2,5,0,0/0t |
| 4106 | Practice Drills DVD | 15 | 5 | 6:2,6,0,0/0t |
| 4201 | Miracle Cure | 40 | 5 | 6:2,1,0,0/0t; 6:2,2,0,0/0t; 6:2,3,0,0/0t; 6:2,4,0,0/0t; 6:2,5,0,0/0t; 6:2,6,0,0/0t |
| 5001 | Speed Training Application | 150 | 5 | 2:101,1,0,0/0t |
| 5002 | Stamina Training Application | 150 | 5 | 2:105,1,0,0/0t |
| 5003 | Power Training Application | 150 | 5 | 2:102,1,0,0/0t |
| 5004 | Guts Training Application | 150 | 5 | 2:103,1,0,0/0t |
| 5005 | Wit Training Application | 150 | 5 | 2:106,1,0,0/0t |
| 7001 | Reset Whistle | 20 | 5 | 10:0,0,0,0/0t |
| 8001 | Coaching Megaphone | 40 | 5 | 11:0,20,0,0/4t |
| 8002 | Motivating Megaphone | 55 | 5 | 11:0,40,0,0/3t |
| 8003 | Empowering Megaphone | 70 | 5 | 11:0,60,0,0/2t |
| 9001 | Speed Ankle Weights | 50 | 5 | 11:101,50,0,0/1t; 12:101,20,0,0/1t |
| 9002 | Stamina Ankle Weights | 50 | 5 | 11:105,50,0,0/1t; 12:105,20,0,0/1t |
| 9003 | Power Ankle Weights | 50 | 5 | 11:102,50,0,0/1t; 12:102,20,0,0/1t |
| 9004 | Guts Ankle Weights | 50 | 5 | 11:103,50,0,0/1t; 12:103,20,0,0/1t |
| 10001 | Good-Luck Charm | 40 | 5 | 13:0,0,0,0/1t |
| 11001 | Artisan Cleat Hammer | 25 | 5 | 14:6,20,0,0/1t |
| 11002 | Master Cleat Hammer | 40 | 5 | 14:6,35,0,0/1t |
| 11003 | Glow Sticks | 15 | 5 | 14:40,50,0,0/1t |

Coins per race (single_mode_free_coin_race): G1 place 1-1: 100; G1 place 2-3: 60; G1 place 4-5: 30; G1 place 6-18: 0; G2 place 1-1: 100; G2 place 2-3: 60; G2 place 4-5: 30; G2 place 6-18: 0; G3 place 1-1: 100; G3 place 2-3: 60; G3 place 4-5: 30; G3 place 6-18: 0; OP place 1-1: 100; OP place 2-3: 60; OP place 4-5: 30; OP place 6-18: 0; 500 place 1-1: 100; 500 place 2-3: 60; 500 place 4-5: 30; 500 place 6-18: 0; 600 place 1-1: 100; 600 place 2-3: 60; 600 place 4-5: 30; 600 place 6-18: 0; Pre-OP place 1-1: 100; Pre-OP place 2-3: 60; Pre-OP place 4-5: 30; Pre-OP place 6-18: 0; Maiden place 1-1: 100; Maiden place 2-3: 60; Maiden place 4-5: 30; Maiden place 6-18: 0; Debut place 1-1: 100; Debut place 2-3: 60; Debut place 4-5: 30; Debut place 6-18: 0

Grade Points per race (single_mode_free_win_point): grp0 G1 1-1: 100; grp0 G1 2-2: 60; grp0 G1 3-3: 40; grp0 G1 4-5: 20; grp0 G1 6-18: 10; grp0 G2 1-1: 80; grp0 G2 2-2: 48; grp0 G2 3-3: 32; grp0 G2 4-5: 16; grp0 G2 6-18: 8; grp0 G3 1-1: 60; grp0 G3 2-2: 36; grp0 G3 3-3: 24; grp0 G3 4-5: 12; grp0 G3 6-18: 6; grp0 OP 1-1: 40; grp0 OP 2-2: 24; grp0 OP 3-3: 16; grp0 OP 4-5: 8; grp0 OP 6-18: 4; grp0 500 1-1: 20; grp0 500 2-2: 12; grp0 500 3-3: 8; grp0 500 4-5: 4; grp0 500 6-18: 2; grp0 600 1-1: 20; grp0 600 2-2: 12; grp0 600 3-3: 8; grp0 600 4-5: 4; grp0 600 6-18: 2; grp0 Pre-OP 1-1: 20; grp0 Pre-OP 2-2: 12; grp0 Pre-OP 3-3: 8; grp0 Pre-OP 4-5: 4; grp0 Pre-OP 6-18: 2; grp0 Maiden 1-1: 10; grp0 Maiden 2-18: 0; grp0 Debut 1-1: 10; grp0 Debut 2-2: 6; grp0 Debut 3-3: 4; grp0 Debut 4-5: 2; grp0 Debut 6-18: 1; grp40001 - 1-1: 10; grp40001 - 2-2: 8; grp40001 - 3-3: 6; grp40001 - 4-4: 4; grp40001 - 5-6: 3; grp40001 - 7-9: 2; grp40001 - 10-13: 1; grp40001 - 14-18: 0; grp40002 - 1-1: 10; grp40002 - 2-2: 8; grp40002 - 3-3: 6; grp40002 - 4-4: 4; grp40002 - 5-6: 3; grp40002 - 7-9: 2; grp40002 - 10-13: 1; grp40002 - 14-18: 0; grp40003 - 1-1: 10; grp40003 - 2-2: 8; grp40003 - 3-3: 6; grp40003 - 4-4: 4; grp40003 - 5-6: 3; grp40003 - 7-9: 2; grp40003 - 10-13: 1; grp40003 - 14-18: 0

## D12. Grand Concert lesson squares (single_mode_live_square; perf types 1 Dance 2 Passion 3 Vocal 4 Visual 5 Mental/Composure)

| id | Lesson | Effect text | Cost (type:amount) |
|---|---|---|---|
| 11001 | Dance Step Basics | Speed +5 | 1:10 |
| 11002 | Audience Involvement Basics | Stamina +5 | 2:10 |
| 11003 | Vocal Training Basics | Power +5 | 3:10 |
| 11004 | Makeup Basics | Guts +5 | 4:10 |
| 11005 | Composure Training Basics | Wit +5 | 5:10 |
| 11006 | Watch an Up-and-Coming Idol's Concert | Skill Pts +5 | 1:10 |
| 11007 |  |  | 2:10 |
| 11008 |  |  | 3:10 |
| 11009 |  |  | 4:10 |
| 11010 |  |  | 5:10 |
| 11101 | Dance Step Intermediate Class | Speed +8 | 1:16 |
| 11102 | Audience Involvement Intermediate Class | Stamina +8 | 2:16 |
| 11103 | Vocal Training Intermediate Class | Power +8 | 3:16 |
| 11104 | Makeup Intermediate Class | Guts +8 | 4:16 |
| 11105 | Composure Training Intermediate Class | Wit +8 | 5:16 |
| 11106 | Watch a Mid-Career Idol's Concert | Skill Pts +8 | 3:16 |
| 11107 |  |  | 1:16 |
| 11108 |  |  | 2:16 |
| 11109 |  |  | 4:16 |
| 11110 |  |  | 5:16 |
| 11201 | Dance Step Advanced Class | Speed +12 | 1:24 |
| 11202 | Audience Involvement Advanced Class | Stamina +12 | 2:24 |
| 11203 | Vocal Training Advanced Class | Power +12 | 3:24 |
| 11204 | Makeup Advanced Class | Guts +12 | 4:24 |
| 11205 | Composure Training Advanced Class | Wit +12 | 5:24 |
| 11206 | Watch a Top-Tier Idol's Concert | Skill Pts +12 | 4:24 |
| 11207 |  |  | 1:24 |
| 11208 |  |  | 2:24 |
| 11209 |  |  | 3:24 |
| 11210 |  |  | 5:24 |
| 12001 | Rhythm Basics | Speed +3 to 7 | 1:8 |
| 12002 | Fan Interaction Basics | Stamina +3 to 7 | 2:8 |
| 12003 | Abdominal Breathing Basics | Power +3 to 7 | 3:8 |
| 12004 | Hair Styling Basics | Guts +3 to 7 | 4:8 |
| 12005 | Solo Performance Basics | Wit +3 to 7 | 5:8 |
| 12006 | Autograph Basics | Skill Pts +3 to 7 | 2:8 |
| 12101 | Rhythm Intermediate Class | Speed +5 to 9 | 1:12 |
| 12102 | Fan Interaction Intermediate Class | Stamina +5 to 9 | 2:12 |
| 12103 | Abdominal Breathing Intermediate Class | Power +5 to 9 | 3:12 |
| 12104 | Hair Styling Intermediate Class | Guts +5 to 9 | 4:12 |
| 12105 | Solo Performance Intermediate Class | Wit +5 to 9 | 5:12 |
| 12106 | Autograph Intermediate Class | Skill Pts +5 to 9 | 4:12 |
| 12201 | Rhythm Advanced Class | Speed +8 to 12 | 1:18 |
| 12202 | Fan Interaction Advanced Class | Stamina +8 to 12 | 2:18 |
| 12203 | Abdominal Breathing Advanced Class | Power +8 to 12 | 3:18 |
| 12204 | Hair Styling Advanced Class | Guts +8 to 12 | 4:18 |
| 12205 | Solo Performance Advanced Class | Wit +8 to 12 | 5:18 |
| 12206 | Autograph Advanced Class | Skill Pts +8 to 12 | 5:18 |
| 13001 | Expression Basics | Speed +4\nStamina +4 | 1:8, 2:8 |
| 13002 | Dancing and Singing Basics | Speed +4\nPower +4 | 1:8, 3:8 |
| 13003 | Jazz Dance Basics | Speed +4\nGuts +4 | 1:8, 4:8 |
| 13004 | Isolation Basics | Speed +4\nWit +4 | 1:8, 5:8 |
| 13005 | Formation Basics | Speed +4\nSkill Pts +4 | 1:10, 4:6 |
| 13006 | Vocal Expression Basics | Stamina +4\nPower +4 | 2:8, 3:8 |
| 13007 | Acting Basics | Stamina +4\nGuts +4 | 2:8, 4:8 |
| 13008 | Mic Performance Basics | Stamina +4\nWit +4 | 2:8, 5:8 |
| 13009 | Yoga Basics | Stamina +4\nSkill Pts +4 | 2:10, 3:6 |
| 13010 | Harmony Basics | Power +4\nGuts +4 | 3:8, 4:8 |
| 13011 | Rap Basics | Power +4\nWit +4 | 3:8, 5:8 |
| 13012 | Vocal Theory Basics | Power +4\nSkill Pts +4 | 3:10, 5:6 |
| 13013 | Flexibility Basics | Guts +4\nWit +4 | 4:8, 5:8 |
| 13014 | Visuals Research Basics | Guts +4\nSkill Pts +4 | 1:6, 4:10 |
| 13015 | Idol History Basics | Wit +4\nSkill Pts +4 | 2:6, 5:10 |
| 13101 | Expression Intermediate Class | Speed +6\nStamina +6 | 1:12, 2:12 |
| 13102 | Dancing and Singing Intermediate Class | Speed +6\nPower +6 | 1:12, 3:12 |
| 13103 | Jazz Dance Intermediate Class | Speed +6\nGuts +6 | 1:12, 4:12 |
| 13104 | Isolation Intermediate Class | Speed +6\nWit +6 | 1:12, 5:12 |
| 13105 | Formation Intermediate Class | Speed +6\nSkill Pts +6 | 1:14, 4:10 |
| 13106 | Vocal Expression Intermediate Class | Stamina +6\nPower +6 | 2:12, 3:12 |
| 13107 | Acting Intermediate Class | Stamina +6\nGuts +6 | 2:12, 4:12 |
| 13108 | Mic Performance Intermediate Class | Stamina +6\nWit +6 | 2:12, 5:12 |
| 13109 | Yoga Intermediate Class | Stamina +6\nSkill Pts +6 | 2:14, 3:10 |
| 13110 | Harmony Intermediate Class | Power +6\nGuts +6 | 3:12, 4:12 |
| 13111 | Rap Intermediate Class | Power +6\nWit +6 | 3:12, 5:12 |
| 13112 | Vocal Theory Intermediate Class | Power +6\nSkill Pts +6 | 3:14, 5:10 |
| 13113 | Flexibility Intermediate Class | Guts +6\nWit +6 | 4:12, 5:12 |
| 13114 | Visuals Research Intermediate Class | Guts +6\nSkill Pts +6 | 1:10, 4:14 |
| 13115 | Idol History Intermediate Class | Wit +6\nSkill Pts +6 | 2:10, 5:14 |
| 13201 | Expression Advanced Class | Speed +8\nStamina +8 | 1:16, 2:16 |
| 13202 | Dancing and Singing Advanced Class | Speed +8\nPower +8 | 1:16, 3:16 |
| 13203 | Jazz Dance Advanced Class | Speed +8\nGuts +8 | 1:16, 4:16 |
| 13204 | Isolation Advanced Class | Speed +8\nWit +8 | 1:16, 5:16 |
| 13205 | Formation Advanced Class | Speed +8\nSkill Pts +8 | 1:20, 4:12 |
| 13206 | Vocal Expression Advanced Class | Stamina +8\nPower +8 | 2:16, 3:16 |
| 13207 | Acting Advanced Class | Stamina +8\nGuts +8 | 2:16, 4:16 |
| 13208 | Mic Performance Advanced Class | Stamina +8\nWit +8 | 2:16, 5:16 |
| 13209 | Yoga Advanced Class | Stamina +8\nSkill Pts +8 | 2:20, 3:12 |
| 13210 | Harmony Advanced Class | Power +8\nGuts +8 | 3:16, 4:16 |
| 13211 | Rap Advanced Class | Power +8\nWit +8 | 3:16, 5:16 |
| 13212 | Vocal Theory Advanced Class | Power +8\nSkill Pts +8 | 3:20, 5:12 |
| 13213 | Flexibility Advanced Class | Guts +8\nWit +8 | 4:16, 5:16 |
| 13214 | Visuals Research Advanced Class | Guts +8\nSkill Pts +8 | 1:12, 4:20 |
| 13215 | Idol History Advanced Class | Wit +8\nSkill Pts +8 | 2:12, 5:20 |
| 20000 | Group Lesson | Skill hint appropriate for aptitude | 1:15 |
| 20001 | Group Lesson Basics | Skill Hint Lvl +1 (Dirt) | 2:15 |
| 20002 | Group Lesson Basics | Skill Hint Lvl +1 (Sprint) | 3:15 |
| 20003 | Group Lesson Basics | Skill Hint Lvl +1 (Mile) | 4:15 |
| 20004 | Group Lesson Basics | Skill Hint Lvl +1 (Medium) | 5:15 |
| 20005 | Group Lesson Basics | Skill Hint Lvl +1 (Long) | 1:15 |
| 20006 | Group Lesson Basics | Skill Hint Lvl +1 (Front Runner) | 2:15 |
| 20007 | Group Lesson Basics | Skill Hint Lvl +1 (Pace Chaser) | 3:15 |
| 20008 | Group Lesson Basics | Skill Hint Lvl +1 (Late Surger) | 4:15 |
| 20009 | Group Lesson Basics | Skill Hint Lvl +1 (End Closer) | 5:15 |
| 20010 | Group Lesson Intermediate | Skill Hint Lvl +2 (Dirt) | 1:15 |
| 20011 | Group Lesson Intermediate | Skill Hint Lvl +2 (Sprint) | 2:15 |
| 20012 | Group Lesson Intermediate | Skill Hint Lvl +2 (Mile) | 3:15 |
| 20013 | Group Lesson Intermediate | Skill Hint Lvl +2 (Medium) | 4:15 |
| 20014 | Group Lesson Intermediate | Skill Hint Lvl +2 (Long) | 5:15 |
| 20015 | Group Lesson Intermediate | Skill Hint Lvl +2 (Front Runner) | 1:15 |
| 20016 | Group Lesson Intermediate | Skill Hint Lvl +2 (Pace Chaser) | 2:15 |
| 20017 | Group Lesson Intermediate | Skill Hint Lvl +2 (Late Surger) | 3:15 |
| 20018 | Group Lesson Intermediate | Skill Hint Lvl +2 (End Closer) | 4:15 |
| 20019 | Group Lesson Advanced | Skill Hint Lvl +3 (Dirt) | 5:15 |
| 20020 | Group Lesson Advanced | Skill Hint Lvl +3 (Sprint) | 1:15 |
| 20021 | Group Lesson Advanced | Skill Hint Lvl +3 (Mile) | 2:15 |
| 20022 | Group Lesson Advanced | Skill Hint Lvl +3 (Medium) | 3:15 |
| 20023 | Group Lesson Advanced | Skill Hint Lvl +3 (Long) | 4:15 |
| 20024 | Group Lesson Advanced | Skill Hint Lvl +3 (Front Runner) | 5:15 |
| 20025 | Group Lesson Advanced | Skill Hint Lvl +3 (Pace Chaser) | 1:15 |
| 20026 | Group Lesson Advanced | Skill Hint Lvl +3 (Late Surger) | 2:15 |
| 20027 | Group Lesson Advanced | Skill Hint Lvl +3 (End Closer) | 3:15 |
| 20028 |  |  | 4:15 |
| 20029 |  |  | 5:15 |
| 20030 |  |  | 1:15 |
| 20031 |  |  | 2:15 |
| 20032 |  |  | 3:15 |
| 20033 |  |  | 4:15 |
| 20034 |  |  | 5:15 |
| 20035 |  |  | 1:15 |
| 20036 |  |  | 2:15 |
| 20037 |  |  | 3:15 |
| 20038 |  |  | 4:15 |
| 20039 |  |  | 5:15 |
| 20040 |  |  | 1:15 |
| 20041 |  |  | 2:15 |
| 20042 |  |  | 3:15 |
| 20043 |  |  | 4:15 |
| 20044 |  |  | 5:15 |
| 20045 |  |  | 1:15 |
| 20046 |  |  | 2:15 |
| 20047 |  |  | 3:15 |
| 20048 |  |  | 4:15 |
| 20049 |  |  | 5:15 |
| 20050 |  |  | 1:25 |
| 20051 |  |  | 2:25 |
| 20052 |  |  | 3:25 |
| 20053 |  |  | 4:25 |
| 20054 |  |  | 5:25 |
| 20055 |  |  | 1:25 |
| 20056 |  |  | 2:25 |
| 20057 |  |  | 3:25 |
| 20058 |  |  | 4:25 |
| 20059 |  |  | 5:25 |
| 20060 |  |  | 1:25 |
| 20061 |  |  | 2:25 |
| 20062 |  |  | 3:25 |
| 20063 |  |  | 4:25 |
| 20064 |  |  | 5:25 |
| 20065 |  |  | 1:25 |
| 20066 |  |  | 2:25 |
| 20067 |  |  | 3:25 |
| 20068 |  |  | 4:25 |
| 20069 |  |  | 5:25 |
| 20070 |  |  | 1:25 |
| 20071 |  |  | 2:25 |
| 20072 |  |  | 3:25 |
| 20073 |  |  | 4:25 |
| 20074 |  |  | 5:25 |
| 20075 |  |  | 1:25 |
| 20076 |  |  | 2:25 |
| 20077 |  |  | 3:25 |
| 20078 |  |  | 4:25 |
| 20079 |  |  | 5:25 |
| 20080 |  |  | 1:25 |
| 20081 |  |  | 2:25 |
| 20082 |  |  | 3:25 |
| 20083 |  |  | 4:25 |
| 20084 |  |  | 5:25 |
| 20085 |  |  | 1:25 |
| 20086 |  |  | 2:25 |
| 20087 |  |  | 3:25 |
| 20088 |  |  | 4:25 |
| 20089 |  |  | 5:25 |
| 20090 |  |  | 1:25 |
| 20091 |  |  | 2:25 |
| 20092 |  |  | 3:25 |
| 20093 |  |  | 4:25 |
| 20094 |  |  | 5:25 |
| 20095 |  |  | 1:30 |
| 20096 |  |  | 2:30 |
| 20097 |  |  | 3:30 |
| 20098 |  |  | 4:30 |
| 20099 |  |  | 5:30 |
| 20100 |  |  | 1:30 |
| 20101 |  |  | 2:30 |
| 20102 |  |  | 3:30 |
| 20103 |  |  | 4:30 |
| 20104 |  |  | 5:30 |
| 20105 |  |  | 1:30 |
| 20106 |  |  | 2:30 |
| 20107 |  |  | 3:30 |
| 20108 |  |  | 4:30 |
| 20109 |  |  | 5:30 |
| 20110 |  |  | 1:30 |
| 20111 |  |  | 2:30 |
| 20112 |  |  | 3:30 |
| 20113 |  |  | 4:30 |
| 20114 |  |  | 5:30 |
| 20115 |  |  | 1:30 |
| 20116 |  |  | 2:30 |
| 20117 |  |  | 3:30 |
| 20118 |  |  | 4:30 |
| 20119 |  |  | 5:30 |
| 20120 |  |  | 1:30 |
| 20121 |  |  | 2:30 |
| 20122 |  |  | 3:30 |
| 20123 |  |  | 4:30 |
| 20124 |  |  | 5:30 |
| 20125 |  |  | 1:30 |
| 20126 |  |  | 2:30 |
| 20127 |  |  | 3:30 |
| 20128 |  |  | 4:30 |
| 20129 |  |  | 5:30 |
| 20130 |  |  | 1:30 |
| 20131 |  |  | 2:30 |
| 20132 |  |  | 3:30 |
| 20133 |  |  | 4:30 |
| 20134 |  |  | 5:30 |
| 20135 |  |  | 1:30 |
| 20136 |  |  | 2:30 |
| 20137 |  |  | 3:30 |
| 20138 |  |  | 4:30 |
| 20139 |  |  | 5:30 |
| 30000 | Facial-Slimming Massage | Energy +20 | 5:25 |
| 30001 | Relaxing Body Massage | Energy +30 | 5:30 |
| 30002 | Full-Body Detox | Energy +40 | 5:35 |
| 30003 |  |  | 4:25 |
| 30004 |  |  | 4:30 |
| 30005 |  |  | 4:35 |
| 30006 |  |  | 3:25 |
| 30007 |  |  | 3:30 |
| 30008 |  |  | 3:35 |
| 30009 |  |  | 2:25 |
| 30010 |  |  | 2:30 |
| 30011 |  |  | 2:35 |
| 30012 |  |  | 1:25 |
| 30013 |  |  | 1:30 |
| 30014 |  |  | 1:35 |
| 40000 | Run for Our Dream! | Training Skill Pt Gain +2 | 2:21, 4:21 |
| 40001 | Here Comes Our Time | Power +22 | 3:32, 5:12 |
| 40002 | Full Speed Ahead! Umadol Power? | Speed +22 | 1:32, 4:12 |
| 40003 | Run n' Run! | Skill Pts +22 | 1:14, 4:16, 5:14 |
| 40004 | Grow Up and Shine! | Training Skill Pt Gain +3 | 1:21, 3:21, 5:21 |
| 40005 | Sunbeam Cheer | Training Wit Gain +2 | 2:42, 5:21 |
| 40006 | Go This Way | Training Power Gain +1 | 3:21, 5:21 |
| 40007 | Believe in Miracles! | Training Wit Gain +1 | 2:21, 5:21 |
| 40008 | Seven Colors Scenery | Training Power Gain +2 | 3:21, 5:42 |
| 40009 | Getaway! Fallin' Love | Training Guts Gain +1 | 1:21, 4:21 |
| 40010 | Ring Ring Diary | Training Stamina Gain +1 | 2:21, 4:21 |
| 40011 | Our Blue Bird Days | Training Speed Gain +2 | 1:21, 4:42 |
| 40012 | The World's at Our Whim | Stamina +22 | 2:32, 3:12 |
| 40013 | Hey, Guess What! | Training Guts Gain +2 | 1:42, 4:21 |
| 40014 | Sky-Blue Spring | Guts +22 | 1:12, 4:32 |
| 40015 | Dream Sky | Wit +22 | 2:22, 5:22 |
| 40016 | Present March? | Power +22 | 3:22, 5:22 |
| 40017 | Hoppity Sunny Days? | Training Stamina Gain +2 | 2:42, 3:21 |
| 40018 | Fanfare for the Future! | Guts +26 | 1:26, 4:42 |
| 40019 | Precious Treasure Box | Speed +26 | 1:42, 4:26 |
| 40020 | Zero Is Where the Center Stands! | Training Speed Gain +1 | 1:21, 4:21 |

Songs (single_mode_live_song_list): Make Debut! (lv1, live bonus type 1 +5: Specialty Priority +5); Run for Our Dream! (lv1, live bonus type 1 +5: Specialty Priority +5); Here Comes Our Time (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Full Speed Ahead! Umadol Power? (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Run n' Run! (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Grow Up and Shine! (lv1, live bonus type 2 +15: Support Chain Event Frequency Lvl +1); Sunbeam Cheer (lv1, live bonus type 2 +15: Support Chain Event Frequency Lvl +1); Go This Way (lv1, live bonus type 2 +15: Support Chain Event Frequency Lvl +1); Believe in Miracles! (lv1, live bonus type 1 +5: Specialty Priority +5); Seven Colors Scenery (lv1, live bonus type 1 +5: Specialty Priority +5); Getaway! Fallin' Love (lv1, live bonus type 2 +15: Support Chain Event Frequency Lvl +1); Ring Ring Diary (lv1, live bonus type 2 +15: Support Chain Event Frequency Lvl +1); Our Blue Bird Days (lv1, live bonus type 1 +5: Specialty Priority +5); The World's at Our Whim (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Hey, Guess What! (lv1, live bonus type 1 +5: Specialty Priority +5); Sky-Blue Spring (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Dream Sky (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Present March? (lv1, live bonus type 3 +5: Friendship Training Effectiveness +5%); Hoppity Sunny Days? (lv1, live bonus type 1 +5: Specialty Priority +5); Fanfare for the Future! (lv1, live bonus type 3 +10: Friendship Training Effectiveness +10%); Precious Treasure Box (lv1, live bonus type 3 +10: Friendship Training Effectiveness +10%); Girls' Legend U (lv4, live bonus type 3 +10: Friendship Training Effectiveness +10%); Zero Is Where the Center Stands! (lv1, live bonus type 2 +15: Support Chain Event Frequency Lvl +1); Girls' Legend U (lv4, live bonus type 3 +10: Friendship Training Effectiveness +10%)

## D13. Race course geometry (uma-tools Global course_data)

Distance class: 1 Sprint 2 Mile 3 Medium 4 Long. Surface 1 Turf 2 Dirt. Turn 1 Right 2 Left. Corners/straights given as start-length or start-end (m). Slopes: start/length/slope (per-mille ×10000; + = uphill). `statThreshold` = courseSetStatus stats that give the course bonus (1 Spd 2 Sta 3 Pow 4 Gut 5 Wit).

| course id | Track | Dist | Class | Surf | Turn | Corners | Final straight | Slopes | Threshold stats |
|---|---|---|---|---|---|---|---|---|---|
| 10101 | Sapporo | 1200 | 1 | 1 | 1 | 400+275 675+259 | 934-1200 |  | [] |
| 10102 | Sapporo | 1500 | 2 | 1 | 1 | 150+275 700+275 975+259 | 1234-1500 |  | [] |
| 10103 | Sapporo | 1800 | 2 | 1 | 1 | 175+275 450+275 1000+275 1275+259 | 1534-1800 |  | [] |
| 10104 | Sapporo | 2000 | 3 | 1 | 1 | 375+275 650+275 1200+275 1475+259 | 1734-2000 |  | [3] |
| 10105 | Sapporo | 2600 | 4 | 1 | 1 | 175+275 450+275 975+275 1250+275 1800+275 2075+259 | 2334-2600 |  | [2] |
| 10106 | Sapporo | 1000 | 1 | 2 | 1 | 280+230 510+226 | 736-1000 |  | [] |
| 10107 | Sapporo | 1700 | 2 | 2 | 1 | 240+230 470+230 980+230 1210+226 | 1436-1700 |  | [1] |
| 10108 | Sapporo | 2400 | 3 | 2 | 1 | 200+230 430+230 940+230 1170+230 1680+230 1910+226 | 2136-2400 |  | [] |
| 10201 | Hakodate | 1000 | 1 | 1 | 1 | 310+220 530+208 | 738-1000 | 0+555:+1 | [] |
| 10202 | Hakodate | 1200 | 1 | 1 | 1 | 510+220 730+208 | 938-1200 | 0+755:+1 | [] |
| 10203 | Hakodate | 1800 | 2 | 1 | 1 | 320+220 540+220 1110+220 1330+208 | 1538-1800 | 220+200:-1 665+720:+1 | [3] |
| 10204 | Hakodate | 2000 | 3 | 1 | 1 | 520+220 740+220 1310+220 1530+208 | 1738-2000 | 420+200:-1 865+720:+1 | [1] |
| 10205 | Hakodate | 2600 | 4 | 1 | 1 | 260+240 500+230 1120+220 1340+220 1910+220 2130+208 | 2338-2600 | 0+495:+1 970+200:-1 1425+720:+1 | [2] |
| 10206 | Hakodate | 1000 | 1 | 2 | 1 | 370+190 560+180 | 740-1000 |  | [] |
| 10207 | Hakodate | 1700 | 2 | 2 | 1 | 350+190 540+190 1070+190 1260+180 | 1440-1700 | 275+340:-1 615+670:+1 | [] |
| 10208 | Hakodate | 2400 | 3 | 2 | 1 | 292+190 482+190 1040+190 1230+190 1770+190 1960+180 | 2140-2400 |  | [2] |
| 10301 | Niigata | 1000 | 1 | 1 | 4 |  | 650-1000 |  | [3] |
| 10302 | Niigata | 1200 | 1 | 1 | 2 | 450+200 650+192 | 842-1200 |  | [] |
| 10303 | Niigata | 1400 | 1 | 1 | 2 | 650+200 850+192 | 1042-1400 |  | [] |
| 10304 | Niigata | 1600 | 2 | 1 | 2 | 550+200 750+192 | 942-1600 | 250+350:+1 600+300:-1.5 | [] |
| 10305 | Niigata | 1800 | 2 | 1 | 2 | 750+200 950+192 | 1142-1800 | 450+350:+1 800+300:-1.5 | [3] |
| 10306 | Niigata | 2000 | 3 | 1 | 2 | 420+200 620+200 1250+200 1450+192 | 1642-2000 |  | [2, 3] |
| 10307 | Niigata | 2000 | 3 | 1 | 2 | 950+200 1150+192 | 1342-2000 | 650+350:+1 1000+300:-1.5 | [2, 3] |
| 10308 | Niigata | 2200 | 3 | 1 | 2 | 650+200 850+200 1450+200 1650+192 | 1842-2200 |  | [1] |
| 10309 | Niigata | 2400 | 3 | 1 | 2 | 810+200 1010+200 1650+200 1850+192 | 2042-2400 |  | [] |
| 10310 | Niigata | 1200 | 1 | 2 | 2 | 540+160 700+147 | 847-1200 |  | [] |
| 10311 | Niigata | 1800 | 2 | 2 | 2 | 400+160 560+160 1140+160 1300+147 | 1447-1800 |  | [5] |
| 10312 | Niigata | 2500 | 4 | 2 | 2 | 380+160 540+160 1120+160 1280+160 1850+160 2010+160 | 2170-2500 |  | [] |
| 10401 | Fukushima | 1200 | 1 | 1 | 1 | 420+300 720+188 | 908-1200 | 180+100:+1.5 | [] |
| 10402 | Fukushima | 1800 | 2 | 1 | 1 | 330+200 530+200 1020+300 1320+188 | 1508-1800 | 780+100:+1.5 | [2] |
| 10403 | Fukushima | 2000 | 3 | 1 | 1 | 530+200 730+200 1220+300 1520+188 | 1708-2000 | 980+100:+1.5 | [2] |
| 10404 | Fukushima | 2600 | 4 | 1 | 1 | 220+300 520+200 1130+200 1330+200 1820+300 2120+188 | 2308-2600 | 0+80:+1.5 1580+100:+1.5 | [] |
| 10405 | Fukushima | 1150 | 1 | 2 | 1 | 500+210 710+145 | 855-1150 |  | [] |
| 10406 | Fukushima | 1700 | 2 | 2 | 1 | 360+170 530+170 1050+210 1260+145 | 1405-1700 | 285+320:-1 | [3] |
| 10407 | Fukushima | 2400 | 3 | 2 | 1 | 310+210 520+160 1060+170 1230+170 1750+210 1960+145 | 2105-2400 |  | [2] |
| 10501 | Nakayama | 1200 | 1 | 1 | 1 | 300+350 650+240 | 890-1200 | 0+200:-1.5 1025+110:+2 | [] |
| 10502 | Nakayama | 1600 | 2 | 1 | 1 | 50+450 700+350 1050+240 | 1290-1600 | 300+300:-1.5 1425+110:+2 | [3] |
| 10503 | Nakayama | 1800 | 2 | 1 | 1 | 175+250 425+250 1000+250 1250+240 | 1490-1800 | 1+35:+2 125+200:+1.5 425+400:-1.5 1625+110:+2 | [] |
| 10504 | Nakayama | 2000 | 3 | 1 | 1 | 375+250 625+250 1200+250 1450+240 | 1690-2000 | 125+110:+2 325+200:+1.5 625+400:-1.5 1825+110:+2 | [1] |
| 10505 | Nakayama | 2200 | 3 | 1 | 1 | 403+247 650+450 1300+350 1650+240 | 1890-2200 | 153+110:+2 353+200:+1.5 900+300:-1.5 2025+110:+2 | [2, 4] |
| 10506 | Nakayama | 2500 | 4 | 1 | 1 | 100+146 246+250 875+250 1125+250 1700+250 1950+240 | 2190-2500 | 621+110:+2 825+200:+1.5 1125+400:-1.5 2325+110:+2 | [2, 4] |
| 10507 | Nakayama | 3600 | 4 | 1 | 1 | 290+250 540+250 1115+250 1365+250 1975+250 2225+250 2800+250 3050+240 | 3290-3600 | 40+110:+2 240+200:+1.5 540+400:-1.5 1740+110:+2 1925+200:+1.5 2225+400:-1.5 3425+110:+2 | [2] |
| 10508 | Nakayama | 1200 | 1 | 2 | 1 | 500+200 700+192 | 892-1200 | 175+175:-1.5 1000+175:+1.5 | [3] |
| 10509 | Nakayama | 1800 | 2 | 2 | 1 | 350+200 550+200 1100+200 1300+192 | 1492-1800 | 100+175:+1.5 350+175:+1 775+175:-1.5 1600+175:+1.5 | [3] |
| 10510 | Nakayama | 2400 | 3 | 2 | 1 | 200+200 400+200 950+200 1150+200 1700+200 1900+192 | 2092-2400 |  | [2] |
| 10511 | Nakayama | 2500 | 4 | 2 | 1 | 300+200 500+200 1050+200 1250+200 1800+200 2000+192 | 2192-2500 |  | [] |
| 10601 | Tokyo | 1400 | 1 | 1 | 2 | 350+275 625+250 | 875-1400 | 125+75:+2 250+250:-1.5 950+150:+1.5 | [2, 3] |
| 10602 | Tokyo | 1600 | 2 | 1 | 2 | 550+275 825+250 | 1075-1600 | 325+75:+2 450+250:-1.5 1150+150:+1.5 | [2, 4] |
| 10603 | Tokyo | 1800 | 2 | 1 | 2 | 75+250 750+275 1025+250 | 1275-1800 | 525+75:+2 650+250:-1.5 1350+150:+1.5 | [1] |
| 10604 | Tokyo | 2000 | 3 | 1 | 2 | 200+200 950+275 1225+250 | 1475-2000 | 725+75:+2 850+250:-1.5 1550+150:+1.5 | [] |
| 10605 | Tokyo | 2300 | 3 | 1 | 2 | 225+250 475+325 1250+275 1525+250 | 1775-2300 | 1025+75:+2 1150+250:-1.5 1850+150:+1.5 | [3] |
| 10606 | Tokyo | 2400 | 3 | 1 | 2 | 325+250 575+325 1350+275 1625+250 | 1875-2400 | 0+40:+1.5 1125+75:+2 1250+250:-1.5 1950+150:+1.5 | [] |
| 10607 | Tokyo | 2500 | 4 | 1 | 2 | 425+250 675+325 1450+275 1725+250 | 1975-2500 | 0+140:+1.5 1225+75:+2 1350+250:-1.5 2050+150:+1.5 | [2] |
| 10608 | Tokyo | 3400 | 4 | 1 | 2 | 292+275 567+275 1325+250 1575+325 2350+275 2625+250 | 2875-3400 | 67+75:+2 192+250:-1.5 892+150:+1.5 2125+75:+2 2250+250:-1.5 2950+150:+1.5 | [] |
| 10609 | Tokyo | 1300 | 1 | 2 | 2 | 350+225 575+224 | 799-1300 | 275+200:-1 800+250:+1.5 | [1] |
| 10610 | Tokyo | 1400 | 1 | 2 | 2 | 450+225 675+224 | 899-1400 | 375+200:-1 900+250:+1.5 | [2] |
| 10611 | Tokyo | 1600 | 2 | 2 | 2 | 650+225 875+224 | 1099-1600 | 575+200:-1 1100+250:+1.5 | [1, 2] |
| 10612 | Tokyo | 2100 | 3 | 2 | 2 | 200+250 450+250 1150+225 1375+224 | 1599-2100 | 1075+200:-1 1600+250:+1.5 | [] |
| 10613 | Tokyo | 2400 | 3 | 2 | 2 | 500+250 750+250 1450+225 1675+225 2348+500 | 1900-2400 |  | [2] |
| 10701 | Chukyo | 1200 | 1 | 1 | 2 | 300+250 550+238 | 788-1200 | 100+775:-1 875+100:+2 | [] |
| 10702 | Chukyo | 1400 | 1 | 1 | 2 | 500+250 750+238 | 988-1400 | 300+775:-1 1075+100:+2 | [] |
| 10703 | Chukyo | 1600 | 2 | 1 | 2 | 150+150 700+250 950+238 | 1188-1600 | 500+775:-1 1275+100:+2 | [1] |
| 10704 | Chukyo | 2000 | 3 | 1 | 2 | 300+200 500+200 1100+250 1350+238 | 1588-2000 | 0+50:+2 900+775:-1 1675+100:+2 | [] |
| 10705 | Chukyo | 2200 | 3 | 1 | 2 | 500+200 700+200 1300+250 1550+238 | 1788-2200 | 0+150:-1 150+100:+2 1100+775:-1 1875+100:+2 | [2] |
| 10706 | Chukyo | 1200 | 1 | 2 | 2 | 400+200 600+190 | 790-1200 |  | [] |
| 10707 | Chukyo | 1400 | 1 | 2 | 2 | 600+200 800+190 | 990-1400 | 425+600:-1.5 1025+150:+1.5 | [] |
| 10708 | Chukyo | 1800 | 2 | 2 | 2 | 270+165 435+165 1000+200 1200+190 | 1390-1800 | 0+50:+1.5 825+600:-1.5 1425+150:+1.5 | [2] |
| 10709 | Chukyo | 1900 | 3 | 2 | 2 | 370+165 535+165 1100+200 1300+190 | 1490-1900 |  | [] |
| 10801 | Kyoto | 1200 | 1 | 1 | 1 | 320+275 595+277 | 872-1200 | 120+175:+1.5 420+150:-1.5 | [] |
| 10802 | Kyoto | 1400 | 1 | 1 | 1 | 520+275 795+277 | 1072-1400 | 320+175:+1.5 620+150:-1.5 | [] |
| 10803 | Kyoto | 1400 | 1 | 1 | 1 | 500+250 750+247 | 997-1400 | 250+100:+2 350+225:+1 575+150:-2 | [] |
| 10804 | Kyoto | 1600 | 2 | 1 | 1 | 720+275 995+277 | 1272-1600 | 520+175:+1.5 820+150:-1.5 | [1] |
| 10805 | Kyoto | 1600 | 2 | 1 | 1 | 700+250 950+247 | 1197-1600 | 450+100:+2 550+225:+1 775+150:-2 | [1] |
| 10806 | Kyoto | 1800 | 2 | 1 | 1 | 900+250 1150+247 | 1397-1800 | 650+100:+2 750+225:+1 975+150:-2 | [] |
| 10807 | Kyoto | 2000 | 3 | 1 | 1 | 400+185 585+185 1120+275 1395+277 | 1672-2000 | 970+175:+1.5 1270+150:-1.5 | [3] |
| 10808 | Kyoto | 2200 | 3 | 1 | 1 | 400+200 600+200 1300+250 1550+247 | 1797-2200 | 1050+100:+2 1150+225:+1 1375+150:-2 | [1] |
| 10809 | Kyoto | 2400 | 3 | 1 | 1 | 600+200 800+200 1500+250 1750+247 | 1997-2400 | 1250+100:+2 1350+225:+1 1575+150:-2 | [3] |
| 10810 | Kyoto | 3000 | 4 | 1 | 1 | 261+250 511+250 1250+200 1450+200 2100+250 2350+247 | 2597-3000 | 11+100:+2 111+225:+1 336+150:-2 1850+100:+2 1950+225:+1 2175+150:-2 | [3, 5] |
| 10811 | Kyoto | 3200 | 4 | 1 | 1 | 458+250 708+250 1450+200 1650+200 2300+250 2550+247 | 2797-3200 | 208+100:+2 308+225:+1 533+150:-2 2050+100:+2 2150+225:+1 2375+150:-2 | [] |
| 10812 | Kyoto | 1200 | 1 | 2 | 1 | 400+225 625+246 | 871-1200 | 175+200:+1.5 475+200:-1.5 | [] |
| 10813 | Kyoto | 1400 | 1 | 2 | 1 | 600+225 825+246 | 1071-1400 | 375+200:+1.5 675+200:-1.5 | [] |
| 10814 | Kyoto | 1800 | 2 | 2 | 1 | 300+150 450+150 1000+225 1225+246 | 1471-1800 | 775+200:+1.5 1075+200:-1.5 | [] |
| 10815 | Kyoto | 1900 | 3 | 2 | 1 | 400+150 550+150 1100+225 1325+246 | 1571-1900 | 875+200:+1.5 1175+200:-1.5 | [] |
| 10901 | Hanshin | 1200 | 1 | 1 | 1 | 250+300 550+294 | 844-1200 | 400+595:-1 1000+125:+2 | [] |
| 10902 | Hanshin | 1400 | 1 | 1 | 1 | 450+300 750+294 | 1044-1400 | 600+595:-1 1200+125:+2 | [] |
| 10903 | Hanshin | 1600 | 2 | 1 | 1 | 450+350 800+327 | 1127-1600 | 950+400:-1 1405+120:+2 | [3] |
| 10904 | Hanshin | 1800 | 2 | 1 | 1 | 650+350 1000+327 | 1327-1800 | 1150+400:-1 1605+120:+2 | [3] |
| 10905 | Hanshin | 2000 | 3 | 1 | 1 | 370+190 560+190 1050+300 1350+294 | 1644-2000 | 0+140:-1 145+125:+2 1200+595:-1 1800+125:+2 | [4] |
| 10906 | Hanshin | 2200 | 3 | 1 | 1 | 520+190 710+190 1250+300 1550+294 | 1844-2200 | 0+290:-1 295+125:+2 1400+595:-1 2000+125:+2 | [1] |
| 10907 | Hanshin | 2400 | 3 | 1 | 1 | 382+190 558+190 1250+350 1600+327 | 1927-2400 | 0+132:-1 187+120:+2 1750+400:-1 2205+120:+2 | [3] |
| 10908 | Hanshin | 2600 | 4 | 1 | 1 | 570+190 760+190 1450+350 1800+327 | 2127-2600 | 0+315:-1 370+120:+2 1950+400:-1 2405+120:+2 | [] |
| 10909 | Hanshin | 3000 | 4 | 1 | 1 | 348+300 648+300 1320+190 1510+190 2050+300 2350+294 | 2644-3000 | 498+595:-1 1095+125:+2 2200+595:-1 2800+125:+2 | [3] |
| 10910 | Hanshin | 1200 | 1 | 2 | 1 | 350+250 600+248 | 848-1200 |  | [] |
| 10911 | Hanshin | 1400 | 1 | 2 | 1 | 550+250 800+248 | 1048-1400 | 1200+125:+1.5 | [] |
| 10912 | Hanshin | 1800 | 2 | 2 | 1 | 330+150 480+150 950+250 1200+248 | 1448-1800 | 105+125:+1.5 1599+125:+1.5 | [] |
| 10913 | Hanshin | 2000 | 3 | 2 | 1 | 500+150 650+150 1150+250 1400+248 | 1648-2000 | 275+125:+1.5 1800+125:+1.5 | [2, 3] |
| 10914 | Hanshin | 3200 | 4 | 1 | 1 | 370+350 720+350 1520+190 1710+190 2250+300 2550+294 | 2844-3200 | 870+400:-1 1325+120:+2 2400+595:-1 3000+125:+2 | [] |
| 11001 | Kokura | 1200 | 1 | 1 | 1 | 500+205 705+202 | 907-1200 | 0+60:-1.5 | [1] |
| 11002 | Kokura | 1800 | 2 | 1 | 1 | 290+205 495+205 1100+205 1305+202 | 1507-1800 | 280+255:+1.5 | [] |
| 11003 | Kokura | 2000 | 3 | 1 | 1 | 490+205 695+205 1300+205 1505+202 | 1707-2000 | 480+255:+1.5 | [3] |
| 11004 | Kokura | 2600 | 4 | 1 | 1 | 309+205 514+205 1110+205 1315+205 1900+205 2105+202 | 2307-2600 | 1100+255:+1.5 | [2] |
| 11005 | Kokura | 1000 | 1 | 2 | 1 | 360+180 540+169 | 709-1000 |  | [1] |
| 11006 | Kokura | 1700 | 2 | 2 | 1 | 340+180 520+180 1060+180 1240+169 | 1409-1700 | 370+150:+1.5 | [] |
| 11007 | Kokura | 2400 | 3 | 2 | 1 | 312+180 492+180 1040+180 1220+180 1760+180 1940+169 | 2109-2400 |  | [] |
| 11101 | Ooi | 1200 | 1 | 2 | 1 | 500+150 650+164 | 814-1200 |  | [4, 5] |
| 11102 | Ooi | 1800 | 2 | 2 | 1 | 300+150 500+150 1100+150 1250+164 | 1414-1800 |  | [3] |
| 11103 | Ooi | 2000 | 3 | 2 | 1 | 500+150 650+150 1300+150 1450+164 | 1614-2000 |  | [2] |
| 11203 | 10201 | 2400 | 3 | 1 | 1 | 800+400 1200+400 | 1600-2399 |  | [3] |
| 11301 | Kawasaki | 1400 | 1 | 2 | 2 | 300+100 400+100 900+100 1000+100 | 1100-1400 |  | [5] |
| 11302 | Kawasaki | 1600 | 2 | 2 | 2 | 500+100 600+100 1100+100 1200+100 | 1300-1600 |  | [5] |
| 11303 | Kawasaki | 2100 | 3 | 2 | 2 | 400+100 500+100 1000+100 1100+100 1600+100 1700+100 | 1800-2100 |  | [2, 5] |
| 11401 | Funabashi | 1000 | 1 | 2 | 2 | 370+170 540+152 | 692-1000 |  | [1] |
| 11402 | Funabashi | 1600 | 2 | 2 | 2 | 260+180 440+160 970+170 1140+152 | 1292-1600 |  | [] |
| 11403 | Funabashi | 1800 | 2 | 2 | 2 | 460+180 640+160 1170+170 1340+152 | 1492-1800 |  | [] |
| 11404 | Funabashi | 2400 | 3 | 2 | 2 | 370+170 540+150 1060+180 1240+160 1770+170 1940+152 | 2092-2400 |  | [2] |
| 11501 | Morioka | 1200 | 1 | 2 | 2 | 500+200 700+200 | 900-1200 | 100+375:+1 475+450:-1.5 975+175:+1 | [2] |
| 11502 | Morioka | 1600 | 2 | 2 | 2 | 900+200 1100+200 | 1300-1600 | 500+375:+1 875+450:-1.5 1375+175:+1 | [2, 5] |
| 11503 | Morioka | 1800 | 2 | 2 | 2 | 300+200 500+200 1100+200 1300+200 | 1500-1800 | 0+150:+1 700+450:-1.5 1575+175:+1 | [2, 5] |
| 11504 | Morioka | 2000 | 3 | 2 | 2 | 500+200 700+200 1300+200 1500+200 | 1700-2000 | 175+175:+1 900+375:+1 1275+450:-1.5 1775+175:+1 | [2] |
## D14. Training event choices (community dataset, all 115 Global trainee outfits + ~1088 support-card events (UmaTools, 2026-11-17) + common/scenario events)

Use for exact lookups by event title (OCR/packet title → fuzzy match). Missing events → fall back to the event-choice policy in Part 7. Option order: Top / Middle / Bottom (= choice index 0/1/2).

### Scenario / common career events

- **Exhilarating! What a Scoop!** — Top: Stamina +10; Etsuko Otonashi bond +5 || Bottom: Guts +10; Etsuko Otonashi bond +5
- **A Trainer's Knowledge** — Top: Power +10; Etsuko Otonashi bond +5 || Bottom: Speed +10; Etsuko Otonashi bond +5
- **Best Foot Forward!** — Top: Energy -10; Power +20; Guts +20; Beeline Burst hint +1 || Bottom: Energy +30; Stamina +20; Breath of Fresh Air hint +1
- **A Three-Legged Race** — : ※ Classic Class, Early November; ※ At least 50000 fans; ; ; Wisdom +20; Skill points +20; Iron Will hint +1; ; ; ※ If Aoi Kiryuin is scenario-linked:; Wisdom +20; Skill points +20; Iron Will hint +3
- **Happy Shoe Shopping** — : Power +10
- **Kiryuin's Day Off** — : Speed +10
- **A Team at Last** — : ※ You can only choose a name if the related character is scenario-linked.; ; ; • HOP CHEERS (Taiki Shuttle); • ハレノヒ・ランナーズ [Sunny Day Runners] (Matikanefukukitaru); • にんじんぷりん [Carrot Pudding] (Haru Urara); • ブルームス [Blooms] (Rice Shower); • キャロッツ [Carrots]
- **A Present from Director Akikawa!** — : ※ After successfully finishing the training. Skill hint reward depends on the team name.; All stats +10; Skill points +50; ; ; HOP CHEERS (Taiki Shuttle):; Mile Maven hint +1; ; ; ハレノヒ・ランナーズ (Matikanefukukitaru):; Clairvoyance hint +1; ; ; にんじんぷりん (Haru Urara):; Indomitable hint +1; ; ; ブルームス (Rice Shower):; Cooldown hint +1; ; ; キャロッツ:; No Stopping Me! hint +1
- **Team Power Increased: The Greatest Gift** — : ※ When your overall team rank reaches S; All stats +5; It's On! hint +1; ; ; ※ When training a scenario link character:; All stats +6; It's On! hint +3
- **All Together! Say Cheese!** — : Speed +10; ; ; ※ If Taiki Shuttle is scenario-linked:; Speed +20; Skill points +10
- **A Happy Ending for the Team** — : Stamina +10; ; ; ※ If Rice Shower is scenario-linked:; Stamina +20; Skill points +10
- **A Cheer Song for the Team!** — : Guts +10; ; ; ※ If Haru Urara is scenario-linked:; Guts +20; Skill points +10
- **Team Trouble?** — : Wisdom +10; ; ; ※ If Matikanefukukitaru is scenario-linked:; Wisdom +20; Skill points +10
- **A Secret Side of Kashimoto** — : Wisdom +10; ; ; ※ If Riko Kashimoto is scenario-linked:; Wisdom +20; Skill points +10
- **A Surprising Side of Kashimoto** — : Energy +10; ; ; ※ If Riko Kashimoto is scenario-linked:; Energy +15; Mood +1
- **今を駆ける者たちの祖** — Top: ※ Darley Arabian; ; ; All stats +10; Skill points +40; ; ; ※ Wisdom Level 5; Wisdom of the Sun hint +1; Blessing of the Sun hint +1; ; ; ※ Wisdom Level 4; Wisdom of the Sun hint +1; ; ; ※ Wisdom Level 3 or less; Blessing of the Sun hint +1; ; ; ※ Combined Wisdom Level of all Goddesses 12 or more; Wisdom of the Sun hint +3 || Middle: ※ Godolphin Barb; ; ; All stats +10; Skill points +40; ; ; ※ Wisdom Level 5; Wisdom of the Ocean hint +1; Blessing of the Ocean hint +1; ; ; ※ Wisdom Level 4; Wisdom of the Ocean hint +1; ; ; ※ Wisdom Level 3 or less; Blessing of the Ocean hint +1; ; ; ※ Combined Wisdom Level of all Goddesses 12 or more; Wisdom of the Ocean hint +3 || Bottom: ※ Byerley Turk; ; ; All stats +10; Skill points +40; ; ; ※ Wisdom Level 5; Wisdom of the Land hint +1; Blessing of the Land hint +1; ; ; ※ Wisdom Level 4; Wisdom of the Land hint +1; ; ; ※ Wisdom Level 3 or less; Blessing of the Land hint +1; ; ; ※ Combined Wisdom Level of all Goddesses 12 or more; Wisdom of the Land hint +3
- **グロウアップレースの後に・勝利** — : All stats +10; Skill points +50; Yayoi Akikawa bond +5; ; ; ※ Darley Arabian's Wisdom Level is at least 1; Skill points +20; ; ; ※ Godolphin Barb's Wisdom Level is at least 1; Hint for the strategy used in the race; ; ; ※ Byerley Turk's Wisdom Level is at least 1; 1 random stat +10
- **グロウアップレースの後に・敗北** — : All stats +5; Skill points +40
- **WBCの後に・勝利** — : All stats +15; Skill points +60; Yayoi Akikawa bond +5; ; ; ※ Darley Arabian's Wisdom Level is at least 2; Skill points +30; ; ; ※ Godolphin Barb's Wisdom Level is at least 2; 2 hints for the strategy used in the race; ; ; ※ Byerley Turk's Wisdom Level is at least 2; 2 random stats +10
- **WBCの後に・敗北** — : All stats +10; Skill points +50
- **SWBCの後に・勝利** — : All stats +20; Skill points +70; Yayoi Akikawa bond +5; ; ; ※ Darley Arabian's Wisdom Level is at least 3; Skill points +45; ; ; ※ Godolphin Barb's Wisdom Level is at least 3; 3 hints for the strategy used in the race; ; ; ※ Byerley Turk's Wisdom Level is at least 3; 3 random stats +10; ; ; ※ Darley Arabian's Wisdom Level is at least 3; ※ Godolphin Barb's Wisdom Level is at least 3; ※ Byerley Turk's Wisdom Level is at least 3; Good Track Demon hint +1; ; ; ※ Win the following races: GUR, WBC, SWBC; In Body and Mind hint +1
- **SWBCの後に・敗北** — : All stats +15; Skill points +60
- **With** — : ※ Depending on your choice, a different 'Trust ＜From X＞' event will trigger later.; ; ; ※ The order of choices in this event is inconsistent, so you must match by name.; ; ; Mei Satake; • Trust＜From Speed＞; ; ; El Condor Pasa; • Trust＜From Condor＞; ; ; Sirius Symboli; • Trust＜From Sirius＞; ; ; Manhattan Cafe; • Trust＜From Cafe＞; ; ; Satono Diamond; • Trust＜From Diamond＞; ; ; Nakayama Festa; • Trust＜From Festa＞; ; ; Gold Ship; • Trust＜From Ship＞; ; ; Tap Dance City; • Trust＜From Tap＞; ; ; Orfevre; • Trust＜From Orfevre＞; ; ; Blast Onepiece; • Trust＜From Blast＞
- **代表交流戦第4戦の後に・発揮** — : Aptitude Points +100; All stats +10; Skill points +40; Sorry, Gotta Go! hint +1
- **ロマンを求めて** — : ※ Win the Prix de l'Arc de Triomphe twice; All stats +30; Skill points +60; Dreaming of the Peak hint +3; ; ; ※ Win the Prix de l'Arc de Triomphe; All stats +25; Skill points +60; Dreaming of the Peak hint +1
- **凱旋門賞の後に・勝利** — : Aptitude Points +80; All stats +7; Skill points +50; Standard Distance ○ hint +1; Longchamp Racecourse ○ hint +1; Fall Runner ○ hint +1
- **フォワ賞の後に・勝利** — : Aptitude Points +100; All stats +7; Skill points +40; Bearer of Hope hint +1
- **Trust＜From Condor＞** — : Mood +1; All stats +10; ; ; ※ If El Condor Pasa is scenario-linked:; It's On! hint +1; ; ; ※ In other cases; Ramp Up hint +1
- **Trust＜From Festa＞** — : Mood +1; All stats +10; ; ; ※ If Nakayama Festa is scenario-linked:; Gamester hint +1; ; ; ※ In other cases; Questionable Strategy hint +1
- **Trust＜From Ship＞** — : Mood +1; All stats +10; ; ; ※ If Gold Ship is scenario-linked:; Prepared to Die hint +1; ; ; ※ In other cases; All That There Is hint +1
- **Trust＜From Diamond＞** — : Mood +1; All stats +10; ; ; ※ If Satono Diamond is scenario-linked:; Center Stage hint +1; ; ; ※ In other cases; Prudent Positioning hint +1
- **Trust＜From Cafe＞** — : Mood +1; All stats +10; ; ; ※ If Manhattan Cafe is scenario-linked:; Innate Experience hint +1; ; ; ※ In other cases; Inside Scoop hint +1
- **Trust＜From Sirius＞** — : Mood +1; All stats +10; ; ; ※ If Sirius Symboli is scenario-linked:; Photon Flash hint +1; ; ; ※ In other cases; Medium Straightaways ○ hint +1
- **Trust＜From Tap＞** — : Mood +1; All stats +10; ; ; ※ If Tap Dance City is scenario-linked:; Miraculous Step hint +1; ; ; ※ In other cases; Soft Step hint +1
- **Trust＜From Speed＞** — : Mood +1; All stats +10; ; ; ※ If Mei Satake is scenario-linked:; Child of Longchamp hint +1; ; ; ※ In other cases; Longchamp Racecourse ○ hint +1
- **Trust＜From Orfevre＞** — : Mood +1; All stats +10; ; ; ※ If Orfevre is scenario-linked:; Overwhelming Pressure hint +1; ; ; ※ In other cases; Pressure hint +1
- **Trust＜From Blast＞** — : Mood +1; All stats +10; ; ; ※ If Blast Onepiece is scenario-linked:; Lightning Step hint +1; ; ; ※ In other cases; Thunderbolt Step hint +1
- **いっしょに遊ぼ！** — Top: Energy +15 || Bottom: Power +15
- **さすらいの道場破ラー** — Top: Guts +15 || Bottom: Energy +15
- **張り切る理由は……** — Top: Energy +15 || Bottom: Speed +15
- **ちゃっかりマーちゃん** — : Speed +15
- **ちっちゃい先輩's、がんばるっ** — : Energy +5; Speed +10
- **土の氣、水の氣** — : Stamina +10; Guts +5
- **やりすぎ注意！** — : Stamina +10; Wisdom +5
- **ルールは事前に確認しましょう** — : Power +10; Wisdom +5
- **ヒミツの全力応援** — : Power +5; Guts +5; Wisdom +5
- **皆それぞれの冴えたやりかた** — : Speed +5; Guts +10
- **白黒ぼうやの大冒険** — : Guts +15
- **好きなら好きと** — : Speed +5; Wisdom +10
- **好きこそものの** — : Stamina +5; Wisdom +10
- **三流派、並び立つ** — : Speed +15
- **燃やせ！根性とお腹周りのアレ** — : Stamina +10; Skill points +5
- **呼吸を整えるんですのよ～** — : Speed +5; Stamina +10
- **ヒシアケボノ部屋の教え** — : Power +10; Wisdom +5
- **つっぱれ！ビコーペガサス！** — : Energy +5; Power +5; Skill points +5
- **ふたりは名師範** — : Guts +15
- **YAWARA ROAD** — : Guts +10; Wisdom +5
- **上様といえど構わん！** — : Speed +5; Wisdom +10
- **とっておきの冴えた（？）やりかた** — : Speed +10; Stamina +5
- **大切なことは！** — : Speed +10; Guts +5
- **バクシン的特訓を、みなさんと！** — : Stamina +15
- **あたまのうえのお友だち** — : Speed +5; Stamina +5; Wisdom +5
- **その思考までも** — : Energy +5; Power +5; Guts +5
- **かっ飛べ！アオハル** — : Power +10; Wisdom +5
- **こればっかりはどうしても** — : Guts +15
- **ゆるっと☆プール遊び** — : Stamina +5; Guts +10
- **狼とお節介焼き** — : Guts +5; Wisdom +10
- **弓取りの如く！** — : Power +5; Wisdom +10

### Support-card events (title prefix arrows/marks are part of the in-game title)

- **Abracadabra** — : Wit +10
- **Out of This World** — : Wit +10; Skill Pts +15; Flustered End Closers hint +1
- **I Won't Lose to Anyone!** — : Energy +15; Wit +5; Bond +5
- **I Can Clean Better than Anyone!** — : Wit +10; Tactical Tweak hint +1
- **True to Myself** — : Speed +5; Power +5; Bond +5
- **A Hishiama Solution** — : Speed +10; Masterful Gambit hint +1
- **As Dignified as a Moth Orchid** — : Power +5; Guts +5
- **Bloom by the Oak** — : Energy -20; Power +5; Straightaway Acceleration hint +1; Energy -20; Power +5; Guts +5; Straightaway Acceleration hint +1; Bond +5; Energy -10; Stamina +5; Power +5; Guts +10; Straightaway Acceleration hint +3; Bond +5
- **Happy Otaku Life** — : Power +10
- **My Love for Umamusume is Eternal!** — : Speed +5; Power +10; Frenzied End Closers hint +1
- **A Big Sister's Job** — : Energy -10; Power +15
- **Training in Theory** — : Energy -20; Power +5; Pressure hint +1; Energy -10; Stamina +5; Power +15; Bond +5; Pressure hint +3
- **Still Taxiing?** — : Skill Pts +30; Bond +5
- **Take Off toward Trendy ♪** — : Stamina +10; Skill Pts +15; Focus hint +1; Bond +5
- **Invitation on a Rainy Day** — : Energy +15; Skill Pts +15
- **Invitation on a Stormy Day** — : Stamina +15; Studious hint +1; Bond +5
- **I'm Not a Cyborg** — Top: Guts +10; Skill Pts +15; Bond +5 || Bottom: Energy -10; Corner Recovery ○ hint +1; Bond -5
- **New Values Installed** — : Energy -10; Power +5; Guts +5; Front Runner Straightaways ○ hint +1; Bond +5
- **Where Cool Comes From** — : Power +5; Skill Pts +15; Bond +5
- **Carried by Cheers** — : Power +15; Nimble Navigator hint +1; Bond +5
- **Gotta Practice Order'n!** — : Motivation +1; Power +5; Bond +5
- **A Natural City Girl** — : Motivation +1; Wit +25
- **Report: Potential of Specialized Training** — : Wit +5; Skill Pts +15
- **Report: N/A (On Break)** — : Wit +10; Skill Pts +15; Subdued Front Runners hint +1
- **A Good Manager** — : Max Energy +4; Energy +10; Motivation +1
- **A Good Friend** — : Energy +20; Homestretch Haste hint +1
- **Nighttime Secret** — : Speed +5; Stamina +5
- **Enjoy the Musical!** — : Speed +5; Stamina +5; Power +5; I Can See Right Through You hint +1
- **Marvelous World Plan ☆** — : Guts +5; Wit +5
- **Marvelously Marvelous ☆** — : Guts +15; Wit +15
- **Spirits' Lost and Found** — : Energy +5; Motivation +1; Skill Pts +15; Bond +5
- **Guidance and Friends** — Top: Skill Pts +45; Bond +5 || Bottom: Energy +10; Motivation +1; Right-Handed ○ hint +3; Bond +5; Energy -20; Right-Handed ○ hint +1; Bond +5
- **What I'm Destined For...** — Top: Energy +10; Guts +5; Bond +5 || Bottom: Energy -10; Wit +5; Max Energy +4; Motivation +1; Guts +5; Wit +5; Bond +5
- **What I'm Looking For...** — : Energy +10; Motivation +1; Skill Pts +15; Prepared to Pass hint +1
- **Don't Need to Be Complimented** — : Energy +10; Guts +5
- **Don't Need to Be Seen** — : Energy +5; Stamina +5; Energy +20; Stamina +15; Slick Surge hint +1
- **A Light Workout (for a Hardworker)** — : Stamina +5; Guts +5
- **Visible Improvement (But So What?!)** — : Stamina +5; Guts +10; Extra Tank hint +1
- **First-Rate Coaching** — : Speed +10
- **First-Rate Advice** — : Speed +15; Skill Pts +15
- **Rhapsody of Kindness** — Top: Motivation +1; Speed +5; Bond +5 || Bottom: Energy +10; Stamina +5; Bond +5
- **The Path of Profit and People** — Top: Speed +10; Skill Pts +10; Pace Chaser Corners ○ hint +1; Bond +5 || Bottom: Stamina +10; Skill Pts +10; Late Surger Corners ○ hint +1; Bond +5
- **Some Very Green Friends** — Top: Speed +5; Skill Pts +10; Lucky Seven hint +1; Bond +5 || Bottom: Motivation -1; Maverick ○ hint +5
- **Premeditated Mischief** — Top: Speed +10; Skill Pts +20; Levelheaded hint +1; Bond +5 || Bottom: Motivation -1; Lone Wolf hint +1
- **#BFF #Party!** — Top: Power +10; Bond +5 || Bottom: Speed +10; Bond +5
- **#LOL #Party! #Round2** — Top: Power +10; Speed +10; Straight Descent hint +1/+3; Bond +5 || Bottom: Energy +20; Watchful Eye hint +1; Bond +5
- **Ikuno-Style Friendship** — : Wit +10; Skill Pts +20
- **Ikuno-Style Support** — Top: Wit +15; Frenzied Front Runners hint +3; Bond +5 || Bottom: Wit +15; Frenzied End Closers hint +3; Bond +5
- **Chasing Their Backs** — Top: Energy +5; Wit +3; Bond +5 || Bottom: Bond +20
- **Wind at My Back** — : Energy +10; Wit +5; Long Shot ○ hint +3; Bond +5
- **I Want You to Rest!** — : Motivation +1; Speed +3; Power +3; Wit +3
- **I Want to Say Thank You!** — Top: Power +5; Straightaway Adept hint +1; Bond +5 || Bottom: Wit +5; Straightaway Acceleration hint +1; Bond +5
- **The Bookworm and the Magical Girl** — Top: Stamina +5; Wit +5; Bond +5 || Bottom: Energy +20; Power +10; Bond +5
- **Someday, I'll Be the Main Character** — : Stamina +10; Wit +10; Sharp Gaze hint +1
- **No More Words ♪ Use Body Language!** — Top: Motivation +1; Lucky Seven hint +1; Bond +5 || Bottom: Power +10; Guts +10; Bond +5 || Option 3: Energy +30
- **Never Give Up! Endless Possibilities!** — : Power +5; Guts +5; Shifting Gears hint +1
- **A Grand Slam Energy Boost!** — Top: Max Energy +4; Bond +5 || Bottom: Motivation +2; Bond +5
- **You'll Always Be in My Heart...** — Top: Speed +10; Medium Straightaways ○ hint +1; Sympathy hint +1; Bond +5 || Bottom: Wit +10; Standard Distance ○ hint +1; Final Push hint +1; Bond +5
- **Dig Here, Windy!** — Top: Speed +10; Bond +5 || Bottom: Energy -5; Skill Pts +30; Bond +5
- **C'mon Gates, Open Already!** — : Speed +10; Skill Pts +15; Shifting Gears hint +3; Bond +5; Speed +5; Skill Pts +10; Bond +5
- **Don't Give Up!** — : Energy -10; Speed +12; Power +12; Bond +5
- **A Good Ruckus!** — Top: Energy -5; Motivation +2; Speed +3; Power +3; Guts +3; Bond +5 || Bottom: Energy -5; Speed +10; Oi Racecourse ○ hint +3; Bond +5
- **With Passion and Joy!** — Top: Energy +10; Speed +5; Power +5; Bond +5 || Bottom: Energy -10; Speed +15; Power +10; Bond +5
- **Muddy Heroes** — : Energy -10; Speed +15; Power +15; Pace Chaser Corners ○ hint +1; Bond +7
- **Special Drinks Made with Friends ♪** — Top: Energy +10; Speed +5; Wit +5; Skill Pts +10; Wit +10 || Bottom: Motivation +1; Speed +10
- **The Place I Wish to Stand** — : Energy +30; Motivation +1
- **Nail Artist on the Turf** — Top: Skill Pts +40; Bond +5; Skill Pts +10; Motivation -1 || Bottom: Stamina +10; Bond +5
- **Not Just for Show** — Top: Energy +10; Ramp Up hint +3; Bond +5; Ramp Up hint +1 || Bottom: Energy -5; Stamina +20; Bond +5
- **耕せ！デリシャス・フィールド！** — Top: Stamina +15; Bond +5 || Bottom: Guts +15; Bond +5
- **弾けろ！感謝のバーベキュー** — : Stamina +15; Pop Off! hint +2; Bond +5
- **What Even Is Normal?** — : Energy +15; Power +5; Skill Pts +10
- **Clovers For You Too ♪** — : Skill Pts +20; Steadfast hint +2
- **Don of the Delinquents** — : Guts +15; Bond +5
- **Oil and Water** — Top: Speed +15; Power +15; Bond +5; Energy -5; Speed +10; Bond -5 || Bottom: Skill Pts +20; Shrewd Step hint +1; Bond +5
- **Slacking Off at Sundown** — Top: Max Energy +4; Power +10; Bond +5 || Bottom: Speed +15; Mile Corners ○ hint +1; Bond +5; Speed +5; Bond +5
- **Persistence Pays Off** — : Speed +15; Skill Pts +15
- **All Roads Lead to Gains!** — : Stamina +10; Bond +5
- **Success Starts with Reps!** — Top: Energy +25; Bond +5 || Bottom: Stamina +10; Power +5; Late Surger Straightaways ○ hint +2; Bond +5
- **The Joy of Being Together** — Top: Energy +20; Speed +10; Bond +5 || Bottom: Wit +10; Bond +5
- **Toward the Brightest Star** — : Guts +10; End Closer Savvy ○ hint +2; Bond +5
- **A Bakushin Greeting!** — Top: Energy -10; Speed +30; Bond +5 || Bottom: Energy -10; Skill Pts +30; Bond +5
- **The Value of Greetings** — : Energy -10; Power +10; Tail Held High hint +2; Bond +5
- **Unspoken Feelings** — : Energy +15; Motivation +1; Bond +5
- **A Small Thank You** — : Energy +10; Head-On hint +3; Bond +5; Energy +10
- **#AWildCurrenAppeared** — Top: Speed +20; Bond +5 || Bottom: Skill Pts +10; Shrewd Step hint +1; Bond +5
- **#CuteFluffyOverload** — : Sprint Corners ○ hint +1; Bond +5
- **What Is an Umadol?** — Top: Leader's Pride hint +1; Bond +5 || Bottom: Energy +10; Power +5; Bond +5
- **This Is an Umadol!** — : Skill Pts +25; Top Pick hint +1; Bond +5
- **What's Behind the Foul Mood?** — : Skill Pts +30; Trick (Rear) hint +2; Bond +5
- **The Trick to Perseverance!** — Top: Wit +10; Subdued End Closers hint +2; Bond +5 || Bottom: Speed +10; End Closer Straightaways ○ hint +2; Bond +5
- **A Selfish (?) Desire** — : Max Energy +4; Skill Pts +10; Bond +5
- **Spreading the Love of Dance!** — Top: Skill Pts +15; Medium Corners ○ hint +1; Bond +5 || Bottom: Energy +20; Bond +5
- **"I Just Can't Quit Food" —Oguri Cap** — Top: Bond +15 || Bottom: Energy -10; Guts +15; Bond +5
- **"Happiness? Don't Mind If I Do" —Oguri Cap** — : Power +7; Guts +7; Skill Pts +10; Wet Conditions ○ hint +1; Bond +5
- **I Can Do It Myself** — : Skill Pts +30; Bond +5
- **Relying On Others** — Top: Speed +10; Skill Pts +10; Straightaway Recovery hint +2; Bond +5 || Bottom: Wit +10; Skill Pts +10; Snowy Days ○ hint +2; Bond +5
- **After the Fishing Trip...** — : Stamina +10; Hesitant Late Surgers hint +1; Bond +5
- **Let's Go Fishing Again** — Top: Speed +15; Stamina +15; Bond +5 || Bottom: Motivation +1; Second Wind hint +1; Bond +15
- **Across Still Waters** — : Speed +5; Power +5; Guts +5; Sprint Straightaways ○ hint +1; Bond +5
- **On Thin Ice** — Top: Skill Pts +35; Bond +5 || Bottom: Energy +30; Bond +5
- **An Optimistic Outlook!** — : Energy -5; Speed +7; Guts +7; Skill Pts +7; Bond +5
- **A Strength That's All My Own!** — : Energy -5; Speed +10; Power +10; Guts +10; Late Surger Straightaways ○ hint +1; Bond +5
- **Don't Go Overboard!** — Top: Energy -5; Stamina +10; Power +10; Inner Post Proficiency ○ hint +1; Bond +5 || Bottom: Energy +10; Skill Pts +15; Bond +5
- **Going Overboard for You!** — : Stamina +10; Power +10; Skill Pts +15; Bond +5
- **The Ever-Prepared T.M. Opera O** — : Stamina +10; Skill Pts +10; Bond +5
- **Everyone's T.M. Opera O** — Top: Motivation +1; Bond +15 || Bottom: Stamina +15; Preferred Position hint +1; Bond +5
- **I'll See You Off to the Sea** — Top: Energy +10; Motivation +1; Meticulous Measures hint +1; Bond +10 || Bottom: Speed +10; Countermeasure hint +1; Bond +10 || Option 3: Skill Pts +20; Maverick ○ hint +3; Bond +5
- **I'll Fight a Losing Battle** — Top: Energy +10; Intimidate hint +3; Bond +10 || Bottom: Speed +7; Power +7; Mad Dash hint +3; Bond +5
- **“幻”（ゴースト）と“踊”（はし）れ** — : Speed +7; Power +7; Eager hint +2; Bond +5
- **“追いつ追われつ”（チェイス）は上等** — Top: Speed +15; Straightaway Spurt hint +3; Bond +5; Speed +10; Straightaway Spurt hint +1; Bond +5 || Bottom: Energy +20; Motivation +1; Bond +5
- **頼れる先輩** — Top: Guts +15; Skill Pts +10; Bond +5 || Bottom: See details
- **ドーベルといっしょ** — : Skill Pts +30; Kyoto Racecourse ○ hint +2; Bond +5
- **流行りを極めし者たち** — Top: Stamina +10; Bond +5 || Bottom: Wit +10; Bond +5
- **“皇帝”の小さなお友だち** — : brp 1; Stamina +20; Corner Recovery ○ hint +1; Bond +5; brp 2; Wit +20; Right-Handed ○ hint +1; Bond +5
- **考察・科学者はお世話を望むのか** — : Power +10; Risky Business hint +3; Bond +5
- **結論・タキオン、甘味を語る** — Top: Speed +40; Power -15; Bond +5 || Bottom: Speed -15; Power +40; Bond +5 || Option 3: Energy +10
- **ヒシアケボノ、プロレスを観る** — : Energy +10; Power +10; Bond +5
- **ボーノの恩返し** — Top: Power +15; Guts +10; Sprint Straightaways ○ hint +1; Bond +5 || Bottom: Energy +20; Skill Pts +20; Bond +5
- **勝ち取れ、内定！** — Top: Stamina +7; Guts +7; Risky Business hint +1; Bond +5 || Bottom: Wit +15; End Closer Savvy ○ hint +1; Bond +5
- **焼きそばは全てを救う** — Top: Stamina +15; Inside Scoop hint +1; Bond +5 || Bottom: Wit +15; After-School Stroll hint +1; Bond +5 || Option 3: Energy +25; Bond +5
- **どきっ☆お泊まりトゥナイト！** — : Wit +10; Unyielding Spirit hint +2; Bond +5
- **ぶいっ！チョベリグを目指して！** — Top: Wit +20; Dodging Danger hint +2; Bond +5 || Bottom: Speed +20; Mile Corners ○ hint +2; Bond +5
- **空まで届け** — Top: Skill Pts +15; Leader's Pride hint +1; Bond +5 || Bottom: Energy +15; Bond +5
- **快晴の心模様** — : Speed +15; Front Runner Corners ○ hint +2; Bond +5
- **キミの幸せは誰かが、どこかで――** — Top: Speed +10; Sharp Turns ○ hint +1; Bond +5 || Bottom: Power +10; Muddy ○ hint +1; Bond +5
- **トレセン学園が滅ぶ！？** — : Speed +10; Power +10; Solid Steps hint +1; Bond +5
- **グラスさんの大好物** — Top: Power +10; Skill Pts +10; Bond +5 || Bottom: Energy +10; Flustered Pace Chasers hint +1; Bond +5
- **蒲公英に秘めた想い** — : Power +20; Slick Surge hint +2; Bond +5; Power +5; Slick Surge hint +1; Bond +5
- **魔法の力、求める先は** — : Motivation +1; Stamina +5; Skill Pts +10; Bond +5
- **あなたの言葉、魔法の言葉** — Top: Energy +10; Long Corners ○ hint +2; Bond +5 || Bottom: Speed +10; Stamina +10; Skill Pts +10; Bond +5
- **甘えてもいいデスカ？** — : Wit +10; Bond +5
- **甘えてもいいんデスヨ？** — : Wit +15; Beating Heart hint +2; Bond +5
- **いつものネイチャは？ばいばいちゃ～♪** — Top: Stamina +15; Bond +5 || Bottom: Skill Pts +15; Bond +5
- **ピンチも笑顔で！ばいばいちゃ～♪** — Top: Stamina +10; Homestretch Haste hint +2; Bond +5 || Bottom: Energy +10; Skill Pts +15; Bond +5
- **占い屋新装開店！！** — Top: Speed +10; Power +10; Bond +5 || Bottom: Energy +15; Bond +5
- **地球最後の日！……か？** — : Speed +15; First Step hint +2; Bond +5
- **長姉とあまあま三女** — : Guts +15; Bond +5
- **長姉と素直になれない次女** — : Speed +5; Power +5; Guts +5; No Looking Back hint +1; Bond +5
- **トライアル＆トライアル！** — : Power +5; Skill Pts +15; Bond +5
- **再試行＆再検証！** — : Energy +10; Power +5; Fighting Spirit hint +1; Bond +5
- **虚ろなる陶酔** — Top: Energy +5; Wit +10; Bond +5 || Bottom: Bond +15
- **迷える子羊に捧ぐ祝杯** — : Skill Pts +15; End Closer Corners ○ hint +2; Bond +5
- **とりま甘いもん食わね？** — Top: Energy +10; Speed +10; Bond +5 || Bottom: Bond +5
- **えらすぎ賞あげてーんだが** — Top: Speed +10; Latch On hint +2 || Bottom: Energy +15; Bond +5
- **燃える心と、心強さと** — : Stamina +15; Bond +15; Stamina +5; Bond +5
- **萌ゆる心を忍ぶれど** — : Stamina +10; Guts +5; Toward Victory hint +1; Bond +5
- **Sloppy Captain** — : Guts +5; Bond +5; Guts +15; Bond +15
- **Sloppy Captain?** — : Speed +5; Power +5; Guts +5; Firm Resolve hint +1; Bond +5
- **well-behavedの変化** — : Stamina +10; Power +10; Bond +5
- **ill-behavedの感化** — Top: Stamina +10; Guts +5; Boiling Blood hint +1; Bond +5 || Bottom: Stamina +10; Skill Pts +15; Bond +5
- **困ったら、頼ってね。** — : Speed +5; Wit +5; Skill Pts +10; Bond +5
- **すべすべ。ぷにぷに。** — Top: Speed +5; Wit +10; Steady Gait hint +1; Bond +5 || Bottom: Skill Pts +30; Bond +5
- **これぞ、思し召し？** — : Speed +15; Bond +5
- **これぞ、大吉なのですっ！** — : Speed +20; Non-Standard Distance ○ hint +2; Bond +5
- **知りたいことはマーベラス☆** — : Speed +5; Power +5; Guts +5; Bond +5
- **轟け世界にマーベラス☆** — Top: Skill Pts +15; Pace Chaser Straightaways ○ hint +1; Bond +5 || Bottom: Speed +10; Power +10; Guts +10; Bond +5
- **同室からの贈り物** — : Wit +10; Skill Pts +10; Bond +5
- **サクラの想いは重なって** — : Wit +15; Hurry Up! hint +1; Bond +5
- **大切を見つけて** — : Power +10; Guts +5; Bond +5
- **しっかりとちゃっかりと** — : Power +15; On the Attack hint +2; Bond +5
- **ハジケる勇気！** — Top: Energy +5; Speed +10; Bond +5 || Bottom: Bond +15
- **揺るがぬ矜持** — : Speed +20; Decisive Blow hint +1; Bond +5
- **全ては愛しいものがため** — : Stamina +15; Bond +10
- **愛は遍く** — : Stamina +5; Power +5; Guts +5; Frontal Breakthrough hint +2; Bond +5
- **荒天の下、凜とたおやかに** — : Wit +15; Bond +5
- **どうすんねん！？どうにかすんねん！** — : Wit +20; Aggressive hint +1; Bond +5
- **パフェの誘惑** — : Energy +10; Guts +10; Bond +5
- **愛の激励！** — Top: Guts +15; Feature Act hint +1; Bond +5 || Bottom: Speed +10; Power +10; Guts +10; Bond +5
- **お話ランチ** — : Energy +10; Speed +10; Bond +5
- **学園見学で……** — : Speed +10; My True Strength hint +1; Bond +5
- **競炎Spirit!** — : Power +15; Bond +10; Power +5; Bond +5
- **いつだってEnjoy!** — Top: Power +15; Fearless Advance hint +1; Bond +5 || Bottom: Energy +15; Bond +5
- **癒しの花になりますように** — Top: Stamina +15; Bond +5 || Bottom: Skill Pts +15; Bond +5
- **花開くときを待つ** — Top: Stamina +15; Up-Tempo hint +1; Bond +5 || Bottom: Energy +10; Stamina +10; Guts +10; Bond +5
- **胸きゅん！小さな憧れはいつまでも** — : Guts +5; Bond +5
- **タッグ結成！今、手を取り合って！** — : Guts +10; Pedal to the Metal hint +1; Bond +5
- **ヒーローのお仕事** — : Motivation +1; Wit +10; Bond +5
- **ワンモア・ヒーロー** — : Energy +10; Wit +15; Pounding Chest hint +2; Bond +5
- **天は長く地は久し** — : Speed +15; Bond +5
- **上善は水の若し** — Top: Speed +15; Dream-Fulfilling Challenge hint +1; Bond +5 || Bottom: Energy +15; Skill Pts +15; Bond +5
- **タルマエは、止まらない** — Top: Power +15; Bond +5 || Bottom: Energy +10; Power +5; Bond +5
- **とまこまいも、止まらない！** — : Motivation +1; Power +20; Leap Premonition hint +2; Bond +5
- **クールの裏にあるもの** — Top: Energy +5; Speed +10; Bond +5 || Bottom: Skill Pts +15; Bond +5
- **寂しさの隠し方** — Top: Speed +15; Fearless hint +1 || Bottom: Motivation +1; Energy +15; Speed +10; Bond +5
- **恐なるものとの遭遇** — : Stamina +15; Bond +5
- **ただ、誇りを胸に** — : Energy +10; Stamina +10; High Ambitions hint +1; Bond +5
- **聖女の心眼を信ずるならば** — Top: Guts +15; Bond +5 || Bottom: Energy +15; Bond +5
- **聖女の誓いは鋼より固く** — Top: Skill Pts +20; Start the Charge hint +1; Bond +5 || Bottom: Energy +15; Guts +20; Bond +5
- **寂しさの消し方** — : Motivation +1; Guts +5; Bond +5
- **料理はラブ＆パワーwithスマイル** — Top: Guts +5; Skill Pts +15; Resolute Stance hint +1; Bond +5 || Bottom: Guts +35; Bond +5
- **特別な隠し味** — : Energy +10; Power +10; Bond +5
- **ふれ愛、学び愛、尽くし愛** — : Energy +10; Power +10; Opening Leg Adept hint +1; Fervor hint +1; Bond +5
- **深夜の怪？** — : Energy +5; Wit +10; Bond +5
- **タイマン学習法？** — Top: Energy +20; Motivation +1; Wit +10; Bond +5 || Bottom: Wit +20; Capture hint +1; Bond +5
- **見たかった情景** — : Stamina +20; Bond +5
- **変わらないモノ** — Top: Energy +10; Stamina +25; Bond +5 || Bottom: Stamina +10; Guts +10; Gorgeous Step hint +1; Bond +5
- **その走りは線を成す** — : Speed +15; Bond +5
- **超常のその先へ** — : Motivation +1; Speed +15; Sprint Straightaways ○ hint +1; Bond +5
- **答えはいつも物語の中に** — Top: Guts +15; Bond +5 || Bottom: Energy +15; Bond +5
- **癒やしのひととき** — : Energy +10; Guts +10; Luminance hint +1; Bond +5
- **風来坊のごとく** — Top: Power +15; Bond +5 || Bottom: Energy +10; Motivation +1; Bond +5
- **ゆらりぶらり、ままならぬ** — Top: Energy +10; Power +10; Exploit the Gap hint +1; Bond +5 || Bottom: Energy +20; Skill Pts +15; Bond +5
- **Dance in Cleats!** — : Speed +10; Stamina +10; Soft Step hint +1
- **A Roller Coaster of Feelings!** — Top: Energy -10; Speed +10; Stamina +10; Guts +10; Motivation +1; Straight Descent hint +2; Bond +5 || Bottom: Energy +20; Wit +10; Bond +5
- **Our Audience** — : Energy -10; Speed +5; Stamina +5; Guts +5; Homestretch Haste hint +1; Bond +5; Energy -10; Speed +15; Stamina +15; Guts +15; In Body and Mind hint +3; Bond +5
- **Letters → ?** — : Speed +10; Restart hint +1; Bond +5
- **Letters → Feelings → ?** — : Speed +10; Power +10; Motivation +1; Focus hint +1; Bond +5
- **Letters → Feelings → Wait for Me, Okay?** — : Speed +10; Unrestrained hint +2; Bond +5
- **Premonitions of a Performer** — : Energy +10; Speed +5
- **Short Interlude** — : Energy +10; Speed +5; Wit +5
- **Legendary Act** — : Energy +10; Speed +5; Rushing Gale! hint +1; Bond +5
- **Fervor! Air Basketball!** — : Energy -10; Stamina +25; Skill Pts +10; Early Start hint +1; Bond +5
- **Respect the Salmon!** — : Energy -10; Stamina +10; Guts +25; Skill Pts +10; End Closer Savvy ○ hint +1; Bond +5
- **Can't Spell "Rival" without "Friend"!** — : Stamina +20; Skill Pts +15; Corner Connoisseur hint +2; Risky Business hint +1; Bond +5
- **Gotta Follow My Heart** — : Power +10; Skill Pts +15; Bond +5
- **A Vow to the Setting Sun** — : Power +15; Skill Pts +15; Updrafters hint +2; Bond +5
- **Put That on the Record, Okay?** — : Power +25; Skill Pts +30; Breath of Fresh Air hint +2; Bond +5
- **Quiet Passion** — : Energy +10; Wit +5; Skill Pts +15; Tether hint +1; Late Surger Savvy ○ hint +1; Bond +5
- **A Moment's Respite** — Top: Energy +25; Bond +5 || Bottom: Energy -10; Guts +5; Power +10; Guts +10; Wit +10; Bond +10
- **Hidden Petals** — : Energy -10; Speed +5; Guts +5; Wit +5; Furious Feat hint +1; Bond +5; Energy -10; Speed +15; Guts +15; Wit +15; Furious Feat hint +3; Bond +5
- **World Class** — : Power +10; Guts +10; Bond +5
- **Uma-me** — Top: Energy +30; Bond +5 || Bottom: Stamina to Spare hint +1; Bond +5
- **Luchadora El!** — : Power +15; Killer Tunes hint +2
- **Be Strategic ☆** — Top: Energy +10; Wit +5; Motivation +1; Dodging Danger hint +1; Bond +5 || Bottom: Skill Pts +30; Second Wind hint +1; Bond -5
- **Beware of the Trap** — : Speed +15; Stamina +15
- **It's All to Win** — : Energy +10; Speed +5; Stamina +5; Wit +5; Skill Pts +5; Motivation +1; Fast-Paced hint +1; Energy +10; Speed +10; Stamina +10; Wit +10; Skill Pts +30; Motivation +1; Escape Artist hint +3
- **Beef, Pork, Chicken, Curry!** — : Stamina +10; Power +5; Motivation +1; Bond +5
- **Got My Priorities Straight** — : Stamina +15; Power +5; Guts +5; Tail Held High hint +1; Bond +5
- **My Flaws Make Me Who I Am!** — : Stamina +10; Power +10; Fast & Furious hint +2; Bond +5
- **Lovely Training Weather ♪** — Top: Wit +5; Skill Pts +20; Bond +5 || Bottom: Speed +10; Stamina +5 || Option 3: Bond +5
- **Lovely Concert Weather ♪** — : Energy +10; Skill Pts +10
- **Lovely Racing Weather ♪** — : Energy -10; Guts +5; Wit +5/+10; Skill Pts +15
- **The Power of a Big Sister** — : Energy -10; Speed +5; Stamina +5; Guts +10
- **Take a Step** — : Energy -10; Guts +10; Skill Pts +30; Bond +5
- **Aim for That Sparkling Moment!** — : Energy -10; Guts +10; Energy -10; Guts +20; Wit +5; Restless hint +3
- **Username: W&T** — : Guts +15; Bond +5
- **Everyone Was Sore for Days!** — : Stamina +5; Guts +15; Fighter hint +1; Bond +5
- **We Are BNW!** — : Guts +20; On Your Left! hint +2; Bond +5
- **Block Out the Noise** — : Stamina +10; Wit +10; Intense Gaze hint +1
- **A Realist's Passion** — : Stamina +10; Wit +10; Skill Pts +30; Straightaway Spurt hint +1
- **I'm the Strongest** — : Stamina +15; Wit +15; Skill Pts +30; Unyielding hint +2
- **Pride** — : Energy +20; Motivation +1; Go with the Flow hint +1; Bond +5
- **Struggle** — : Energy +20; Speed +10; Stamina +10; Bond +5
- **One Step** — : Energy +10; Speed +10; Stamina +10; Keen Eye hint +2; Bond +5
- **Bakushin's Cooking!** — : Speed +10
- **Bakushin's Love!** — : Speed +5; Power +5
- **Bakushin's Huge Success!** — : Speed +10; Power +5; Turbo Sprint hint +1
- **Freshly Made in Ample Amounts** — : Energy +10; Stamina +5
- **The Taste of Warmth** — : Stamina +5; Power +5
- **Have a Second Helping!** — : Stamina +10; Power +5; Swinging Maestro hint +1
- **Always on Stage ☆** — Top: Wit +10; Groundwork hint +1; Bond +5 || Bottom: Energy +25; Focus hint +1; Bond +5
- **Shining Always and Everywhere ☆** — : Speed +10; Power +10; Top Pick hint +1
- **My Umadol Way! ☆** — : Max Energy +4; Stamina +5; Power +5; Wit +5; Prudent Positioning hint +1; Max Energy +4; Stamina +15; Power +15; Wit +15; Center Stage hint +3
- **How I Can Help** — : Max Energy +4; Skill Pts +10; Countermeasure hint +2; Bond +5
- **Aspiring to Adulthood** — Top: Energy -10; Wit +30; Bond +5 || Bottom: Wit +5; Skill Pts +15; Bond +5
- **What's Important!** — : Speed +5; Wit +10
- **Trying Hard with Rice!** — : Energy +10; Bond +5
- **Trying Hard with King!** — : Energy +10; Motivation +1; Bond +5
- **Trying Hard with Everyone's Support!** — : Energy +15; Bond +5; Unruffled hint +1
- **Passionate Promises, Heroic Ambitions!** — : Speed +5; Guts +5
- **Brace Yourself: Training with Carrot Ranger!** — : Speed +5; Guts +5
- **Showdown! Glorious Victory!** — : Speed +5; Power +5; Guts +5; Plan X hint +1
- **Expectations Are Power** — : Stamina +10
- **Expectations Are Affection** — : Motivation +1; Stamina +10
- **Meeting Expectations** — : Energy -10; Stamina +10; Cooldown hint +3; Energy -10; Deep Breaths hint +1
- **A Page from a Windy Day** — : Guts +10; Bond +5
- **A Page from a Day Spent with Friends** — : Stamina +10; Bond +5
- **A Page from a Day of Hard Work** — : Energy -10; Extra Tank hint +1; Bond +5; Energy -10; Adrenaline Rush hint +1; Bond +5; Energy -10; Stamina +5; Guts +5; Adrenaline Rush hint +3; Bond +5
- **A Plushie...** — : Max Energy +4; Power +5
- **How Should I Respond?** — Top: Power +5; Skill Pts +10; Stamina to Spare hint +1; Bond +5 || Bottom: Stamina +5; Skill Pts +10; Outer Swell hint +1; Bond +5
- **What I Want to Say** — Top: Power +10; Guts +5; Skill Pts +10; Bond +5; Furious Feat hint +1; Power +15; Guts +10; Skill Pts +15; Bond +5; Furious Feat hint +3 || Bottom: Energy +30
- **Someday, I'll Be Just Like Her!** — : Energy +10; Speed +5
- **Just a Little Closer** — Top: Energy -10; Speed +15; Bond +5 || Bottom: Energy -10; Skill Pts +20; Bond +5 || Option 3: Energy -10; Shake It Out hint +1; Bond +5
- **Forms of Aspiration** — : Energy +10; Speed +5; Hydrate hint +1/+3; Energy +10; Speed +10; Skill Pts +10; Gourmand hint +3
- **I'm Not Afraid!** — Top: Speed +10; Bond +5; Energy -10; Speed +10 || Bottom: Energy +20
- **Can't Catch Me!** — Top: Speed +15; Leader's Pride hint +3; Bond +5; Energy -10; Speed +10 || Bottom: Energy +25
- **Turbo Is Strong!** — Top: Energy -10; Speed +5; Early Lead hint +3; Energy -10; Speed +25; Taking the Lead hint +3; Bond +5 || Bottom: Energy +15; Watchful Eye hint +3
- **Run Away to First Base** — Top: Energy -5; Stamina +15; Guts +10; Front Runner Straightaways ○ hint +1; Bond +5 || Bottom: Energy -5; Guts +10; Wit +15; Pace Strategy hint +1; Bond +5
- **Runaway Romance** — Top: Energy +10; Guts +5; Wit +5; Bond +5 || Bottom: Energy +10; Front Runner Savvy ○ hint +1; Bond +5
- **Optimistic Escapism: Never Give Up!** — Top: Energy -10; Stamina +5; Guts +5; Keeping the Lead hint +3; Bond +5; Energy -10; Stamina +20; Guts +20; Vanguard Spirit hint +3; Bond +5 || Bottom: Energy +10; Lone Wolf hint +1
- **Chasing Brilliance** — : Motivation +1; Speed +2; Power +2; Wit +2; Bond +5
- **Paying It Forward** — Top: Energy +10; Motivation +1; Bond +5 || Bottom: Speed +5/+10; Straightaway Adept hint +1/+3; Bond +5
- **We Walk Together** — : Speed +5; Power +5; Bond +5; Professor of Curvature hint +1; Speed +10; Power +10; Bond +5; Professor of Curvature hint +3
- **Hope Bearer** — : Energy +10; Stamina +2; Guts +2; Wit +3; All I've Got hint +2
- **Diamond Fixation** — Top: Wit +15; Bond +5 || Bottom: Motivation -1; Guts +20; Energy +25; Stamina +10; Bond +5
- **Only for You** — Top: Energy -10; Stamina +40; Iron Will hint +2; Bond +5 || Bottom: Energy +15; Guts +5; Iron Will hint +2; Bond +5
- **Seeking Uniqueness!** — Top: Motivation +1; Bond +5 || Bottom: Energy +10/+30; Bond +5
- **Becoming a Prankster** — : Power +5; Skill Pts +10; Bond +5
- **Unique Running?** — : Power +10; Skill Pts +15; Bond +5; Unruffled hint +3; Power +5; Skill Pts +10; Bond +5; Calm in a Crowd hint +3
- **Cozy Memories of Wanko Soba** — Top: Motivation +1; Inner Post Proficiency ○ hint +1; Bond +5 || Bottom: Max Energy +4; Hydrate hint +1; Bond +5
- **The Class Rep's Intense Crash Course** — Top: Motivation +2; Power +10; Bond +5 || Bottom: Power +10; Guts +10; Wit +10; Bond +5
- **I Wanna Win!** — Top: Motivation +4; No Stopping Me! hint +2; Bond +5 || Bottom: Power +10; Guts +10; Wit +10; No Stopping Me! hint +2; Bond +5
- **Yaeno's Off-Site Training** — : Speed +5; Power +5; Skill Pts +10; Subdued Late Surgers hint +1; Hesitant Late Surgers hint +1
- **A Reasonable Diet vs. an Explosive Diet** — Top: Energy +20; Skill Pts +30; Bond +5 || Bottom: Energy +10; Wit +10; Skill Pts +10; Playtime's Over! hint +3
- **Yaeno Muteki's Love Song Nightmare** — : Energy -10; Speed +10; Stamina +10; Power +20; It's On! hint +3; Energy -10; It's On! hint +1
- **Hot Derby Special!** — : Stamina +5; Power +5
- **Special Rival Training!** — : Energy -10; Stamina +5; Power +5
- **Dream-Fulfilling Challenge!** — : Energy -30; Stamina +5; Power +5; In Body and Mind hint +2
- **Rainy Day, Floating Flowers** — Top: Power +10; Bond +5 || Bottom: Skill Pts +40; Passing Pro hint +1
- **Magical Flowers, Forever Fair** — Top: Stamina +5; Power +10; Bond +5 || Bottom: Energy +15; Power +5; Bond +5
- **A Bouquet Fluttering in the Sun** — : Stamina +5; Power +5; Wit +5; Swinging Maestro hint +1; Bond +5
- **空の道標** — Top: Energy +15; Wit +5; Bond +5 || Bottom: Skill Pts +20; Bond +10
- **夢の道標** — Top: Power +15; Corner Acceleration ○ hint +3; Bond +5 || Bottom: Speed +15; Corner Adept ○ hint +3; Bond +5
- **天の道標** — : Speed +10; Power +10; Guts +10; Skill Pts +15; Swinging Maestro hint +3; Bond +5; Speed +5; Power +5; Guts +5; Skill Pts +5; Swinging Maestro hint +1; Bond +5
- **One Step toward Blooming!** — : Skill Pts +15; Stamina to Spare hint +1; Bond +5
- **Blooming Hope!** — Top: Stamina +30; Motivation +1; Medium Straightaways ○ hint +1; Bond +5; Energy -10; Guts +25; Bond +5 || Bottom: Energy +20; Motivation +1; Bond +5
- **Someday, I'll Bloom!** — Top: Energy -15; Stamina +10; Skill Pts +5; Speed Star hint +1; Bond +5; Energy -15; Stamina +30; Skill Pts +20; Speed Star hint +3; Bond +5 || Bottom: Speed +5; Stamina +10; Power +5; Skill Pts +30; Bond +5
- **Modestly! Boldly!** — Top: Motivation +1; Speed +5; Bond +5 || Bottom: Skill Pts +10; Tether hint +1; Bond +5
- **Princess Power ☆ to the Max!** — : Speed +5; Guts +5
- **Hit It! Princess Road!** — Top: Speed +15; Guts +15; Center Stage hint +1; Bond +5 || Bottom: Energy +25; Skill Pts +25
- **I'm Buono Just the Way I Am ♪** — : Max Energy +8; Guts +5; Sunny Days ○ hint +1; Bond +5
- **Let's Go... Buono ☆** — Top: Energy +30; Guts +5; Hydrate hint +2; Bond +5 || Bottom: Stamina +5; Power +5; Gap Closer hint +2; Bond +5
- **Buono For You, Buono For Me ☆** — : Stamina +10; Guts +20
- **One Step Forward** — Top: Energy -10; Skill Pts +15/+45; Bond +5 || Bottom: Guts +5; Wit +5; Bond +5
- **Two Steps Up** — : Guts +3; Wit +3; Skill Pts +5
- **Three Steps Forward, Two Steps Back** — : Energy -10; Guts +5; Wit +5; The Bigger Picture hint +1
- **Ready for the Test!** — : Energy -5; Stamina +3; Power +3; Guts +3; Competitive Spirit ○ hint +1; Bond +5
- **No One Is Above Discipline!** — Top: Max Energy +4; Energy -10; Stamina +15; Power +20; Guts +15; Homestretch Haste hint +1; Bond +5; Energy -15; Stamina +15; Power +20; Guts +10; Bond +5; Energy -20; Stamina +10; Guts +10 || Bottom: Energy -5; Stamina +10; Power +10; Motivation +1; Bond +5 || Option 3: Energy +30; Hesitant Late Surgers hint +1
- **Someday, I'll Be Your Rival!** — : Max Energy +4; Energy -5; Stamina +15; Power +20; Rising Dragon hint +3; Bond +5; Energy -15; Stamina +10; Power +15; Outer Swell hint +3; Bond +5
- **Night of Ill Portent** — Top: Stamina +10; Guts +5; Skill Pts +10; Bond +5 || Bottom: Energy -10; Skill Pts +5; Bond +5
- **Midday Match** — : Skill Pts +25; Bond +5
- **Sundown Sinks into Night** — : brp 1; Skill Pts +40; Uma Stan hint +1; Bond +5; brp 2; Stamina +15; Guts +15; Skill Pts +20; Come What May hint +3; Bond +5; Motivation -1; Guts +10; All I've Got hint +3; Bond +5
- **Brian, the Race Planner** — : Max Energy +4; Speed +5
- **Only a Sister Knows** — : Energy -10; Speed +20
- **Running for the Dream** — : Energy -10; Speed +20; Shatterproof hint +1
- **Fickle Genius Magical Girl Sweepy ☆** — Top: Motivation +1; Straightaway Spurt hint +2; Bond +5; Motivation -1; Wit +5; Bond +5 || Bottom: Skill Pts +15; Bond +5
- **A Drop of Black Magic ☆** — Top: Energy +10; Skill Pts +20; Bond +5; Energy -10; Skill Pts +15; Bond +5 || Bottom: Wit +10; Bond +5
- **Her Mood Like a Flower ☆** — : Speed +5; Wit +5; Crusader hint +1
- **Tickezo☆Expedition!** — : Speed +10; Stamina +10; Triple 7s hint +1; Bond +5
- **Tickezo☆Friendship!** — Top: Stamina +10; Guts +10; 1,500,000 CC hint +1; Medium Straightaways ○ hint +1; Bond +10 || Bottom: Energy +25; Maverick ○ hint +3; Bond -5
- **Tickezo☆Night Fever!** — : Speed +15; Stamina +15; Guts +15; Hard Worker hint +2
- **Number One Reactions?** — Top: Speed +3; Power +3; Wit +3; Bond +5 || Bottom: Energy +15
- **Learning to Look Scared** — : Power +5; Wit +5
- **Poolside Fun** — : Energy -5; Power +10; Race Planner hint +3; Energy -5; Power +5; Preferred Position hint +3
- **Flustered Afternoon Tea!** — Top: Energy +10; Motivation +1 || Bottom: Wit +10; Skill Pts +15; Pace Chaser Savvy ○ hint +3
- **Home Run Derby!** — : Power +10; Guts +5
- **Indomitable Hearts on Fire!** — : Power +10; Guts +5; Unyielding hint +1
- **Lesson One: Party Hearty** — : Speed +7; Power +7; Bond +5
- **Lesson Two: The Show Must Go On** — Top: Power +15; Mile Corners ○ hint +2; Bond +5; Power +10 || Bottom: Speed +10; Bond +5
- **Lesson Three: Live in the Moment** — : Speed +10; Power +10; Guts +10; Mile Maven hint +1; Bond +5
- **The Extraordinary Nature** — : Motivation +1; Guts +5; Wit +5; Bond +5
- **Irrepressible Feelings** — Top: Energy +10; Bond +5 || Bottom: Energy -5; Speed +5; Power +5; Bond +5
- **Revenge with a Quiz!** — : Energy +10; Speed +5; Wit +5; On Your Left! hint +1; Bond +5
- **Sudden Murder Mystery! Part 1** — Top: Wit +5; Skill Pts +20; Bond +5 || Bottom: Energy +15; Bond +5
- **Sudden Murder Mystery! Part 2** — Top: Wit +10; Frenzied Pace Chasers hint +1; Bond +5 || Bottom: Energy +10; Skill Pts +10; Bond +5
- **Sudden Murder Mystery! Part 3** — Top: Wit +5; Vanguard Spirit hint +1; Bond +5; Wit +20; Vanguard Spirit hint +2; Bond +5 || Bottom: Energy +10; Stamina +10; Skill Pts +15
- **A Captivating Invitation** — Top: Power +10; Stop Right There! hint +1; Bond +5 || Bottom: Guts +10; Uma Stan hint +1; Bond +5
- **Dancer's Pride** — Top: Energy -5; Stamina +15; Power +15; Skill Pts +20; Bond +5 || Bottom: Energy +15; Skill Pts +20; Bond +5
- **Glittering Star of the Ball** — : Energy -10; Power +20; Gap Closer hint +3; Energy -10; Power +40; Blinding Flash hint +3
- **Raising the Uma Lord's Castle** — Top: Max Energy +4; Bond +5 || Bottom: Speed +10; Bond +5
- **Plotting the Uma Lord's Dungeon** — : Energy -15; Speed +5; Stamina +5; Long Straightaways ○ hint +1
- **Assembling the Uma Lord's Minions** — Top: Energy -10; Speed +5; Stamina +5; Inside Scoop hint +3; Bond +5; Energy -10; Speed +10; Stamina +10; Innate Experience hint +3; Bond +5 || Bottom: Energy +10; Maverick ○ hint +1
- **A Model Rivalry** — : Power +10; Bond +5
- **A Rhapsody of Rumors** — Top: Energy +10; Motivation +1; Bond +5 || Bottom: Energy -10; Power +15; Skill Pts +20; Bond +5
- **A Shining Path Toward the Future** — : Stamina +7; Power +7; Adrenaline Rush hint +1; Bond +5
- **How to Make Friends: Research** — Top: Skill Pts +10; Bond +5 || Bottom: Motivation +2; Bond -5
- **How to Make Friends: Investigation** — : Speed +5; Stamina +5; Bond +5
- **How to Make Friends: Implementation** — : Stamina +10; Unrestrained hint +3; Bond +5; Stamina +5; Final Push hint +3; Bond +5
- **Ad Squad, Go!** — Top: Energy -5; Guts +15; Bond +5 || Bottom: Energy +20; Bond -5
- **Ad Squad, Full Throttle!** — : Energy -10; Speed +7; Power +7; Bond +5
- **Ad Squad Rocks!** — : Energy -10; Guts +15; Killer Tunes hint +3; Bond +5; Energy -10; Guts +10; Up-Tempo hint +3; Bond +5
- **A Precautionary Tale** — : Power +5; Wit +5; Bond +5
- **Large Noodles, Extra Bold** — : Skill Pts +10; Corner Recovery ○ hint +1
- **What My Friends Gave Me** — : Power +5; Wit +5; Cooldown hint +1; Bond +5
- **A Winning Vocalist** — Top: Guts +10; Hydrate hint +1 || Bottom: Speed +10; Soft Step hint +1
- **A Dream Dance** — : Stamina +10; Skill Pts +10
- **A Stage to Remember** — : Speed +5; Stamina +5; Concentration hint +1
- **That's How U Solve the Case** — : Max Energy +4; Stamina +15; Wit +5; Bond +10
- **Are U the Problem?** — Top: Stamina +15; Guts +15; Go with the Flow hint +1; Bond +10 || Bottom: Energy +20; Speed +10; Skill Pts +10
- **Just U and I** — : Stamina +30; Guts +10; Skill Pts +20; The Bigger Picture hint +3
- **Mummy Hunt! Drop the Jokes!** — Top: Power +10; Bond +5 || Bottom: Energy +20; Speed +10; Wet Conditions ○ hint +1
- **Mummy Hunt! The Hunter Awakens!** — : Speed +10; Power +10
- **Mummy Hunt! Terrifyingly Tender** — : Speed +5; Power +5; 15,000,000 CC hint +1; Speed +15; Power +15; 15,000,000 CC hint +3
- **The Bookworm and the Secret Meeting** — : Skill Pts +15
- **The Bookworm and the Mage's Event** — Top: Stamina +5; Right-Handed ○ hint +2; Bond +5 || Bottom: Speed +5; Left-Handed ○ hint +2; Bond +5 || Option 3: Wit +30; Bond +5
- **The Bookworm and Her Froggy Friend** — : Skill Pts +20; Lie in Wait hint +1
- **Status—Boring?** — Top: Speed +10; Moxie hint +1; Bond +5 || Bottom: Wit +15; Bond +5
- **Status—As I Am** — : Stamina +5; Wit +10
- **Status—Fun!** — : Stamina +5; Wit +10; Taking the Lead hint +1
- **#CurrenPotential** — Top: Speed +10; Wit +10; Stop Right There! hint +1; Bond +5; Speed +5; Wit +5; Bond +5 || Bottom: Energy +30; Playtime's Over! hint +1
- **#CurrenQuandary** — : Wit +10
- **#KeepItCurren** — : Wit +10; Skill Pts +20; Perfect Prep! hint +3; Bond +5; Wit +5; Skill Pts +10; Meticulous Measures hint +3; Bond +5
- **Target Across Time** — : Stamina +10
- **Lord of the Ducks** — Top: Max Energy +4; Stamina +10; Up-Tempo hint +1; Bond +5; Guts +10; Bond -5 || Bottom: Wit +10; Bond +5
- **Battlefield Experience** — : Energy -5; Stamina +5; Beeline Burst hint +2; Bond +5
- **A Help'n Hand!** — : Energy -10; Guts +10; Wit +10; Bond +5
- **Plain Ol' Charm** — Top: Energy -10; Stamina +5; Guts +10; Snowy Days ○ hint +1; Bond +5 || Bottom: Skill Pts +20; Playtime's Over! hint +1; Bond -5
- **Star of the Show** — : Energy -10; Guts +10; Wit +5; Corner Connoisseur hint +1; Bond +5
- **A Legendary Smile in the House!** — Top: Energy -5; Power +15; Early Lead hint +1; Bond +5 || Bottom: Energy +10; Speed +15; Pace Chaser Corners ○ hint +1
- **Helios's ☆ Hype Channel!** — : Energy -5; Power +10; Skill Pts +20
- **A Smile for the World** — : Energy -10; Speed +20; Power +20; Escape Artist hint +3; Bond +5; Energy -10; Speed +10; Power +10; Fast-Paced hint +3; Bond +5
- **Just Because ♪** — Top: Motivation +1; Speed +20; Guts +10; Head-On hint +1; Bond +5; Energy -10; Motivation +1; Guts +10; Bond +5 || Bottom: Wit +15; Bond +5 || Option 3: Energy +20; Stamina +10; Competitive Spirit ○ hint +1
- **A Wonderful Weekend ♪** — : Speed +10; Guts +5
- **Special Gifts for a Special Day ♪** — : Energy +10; Speed +10; Guts +5; Restless hint +1; Bond +5
- **Taishin's Debt of Gratitude** — : Energy -5; Stamina +10; Wit +10; Bond +5
- **Learning to Mean It!** — Top: Power +10; Soft Step hint +1; Bond +5 || Bottom: Stamina +10; Passing Pro hint +1; Bond +5
- **Yours Sincerely!** — : Stamina +10; Wit +10; Sleeping Lion hint +3; Stamina +5; Wit +5; Standing By hint +3
- **Marvelous Guidance ☆** — : Speed +10
- **Dazzling and Marvelous ☆** — Top: Energy +10; Bond +5 || Bottom: Cloudy Days ○ hint +2; Bond +5
- **Pure White Marvelousness ☆** — : Speed +5; Skill Pts +5; Fast & Furious hint +3; Bond +5; Speed +5; Skill Pts +10; Position Pilfer hint +3; Bond +5
- **Drawn In** — : Stamina +10; Wit +5
- **Discovery** — Top: Stamina +10; Wit +10; Long Corners ○ hint +1; Bond +5; Energy +15; Long Corners ○ hint +1; Bond +5 || Bottom: Energy +15; Bond +5
- **Shadowing** — : Stamina +15; Stamina Siphon hint +1; Bond +5
- **Guided to Scenery** — : Speed +15
- **Shared Scenery** — : Skill Pts +20
- **The Scenery Ahead** — : Speed +15; Trackblazer hint +1
- **Ayabe Shows Concern** — Top: Power +5; Wit +15; Flustered Pace Chasers hint +2; Bond +5; Power +5; Wit +10; Bond +5 || Bottom: Energy +15; Bond +5
- **Ayabe Doesn't Cut Corners** — : Power +7; Wit +7
- **Ayabe Won't Be Disheartened!** — Top: Power +15; Wit +10; Daring Strike hint +1; Bond +5 || Bottom: Speed +15; Skill Pts +30; Bond +5
- **Mystery Fortune Ritual!** — Top: 5s +7; Bond +7; Wit +4 || Bottom: Energy +5; Bond +5
- **Fortune Favors the Friends!** — Top: 5s +7; Bond +7; Wit +4 || Bottom: Energy +5; Bond +5
- **Finding Miraculous Joy!** — : 5s +7; Skill Pts +77; Super Lucky Seven hint +3; Bond +7; 5s +7; Skill Pts +7; Super Lucky Seven hint +1; Bond +7; Skill Pts +7; Lucky Seven hint +3; Bond +7
- **Doomsday for the Overlord?!** — Top: Energy +10; Bond +5 || Bottom: Stamina +5; Medium Corners ○ hint +1; Bond +5
- **Coupon Gone Wrong** — : Speed +3; Stamina +3; Power +3; Skill Pts +10
- **New Recruit** — : Energy -20; Speed +5; Stamina +10; Killer Tunes hint +3; Bond +5
- **Nourishment for a Flower Bud** — : Wit +10; Skill Pts +10; Bond +5
- **I'm Gonna Be a Mommy!** — Top: Skill Pts +15; Shifting Gears hint +1; Bond +5 || Bottom: Motivation +1; Bond +10 || Option 3: Power +25; Bond -5
- **Blooming Emotions, with Love** — : Energy +20; Determined Descent hint +1
- **Uma Kids Footrace Meet** — Top: Guts +5; Groundwork hint +1; Bond +5 || Bottom: Max Energy +4; Speed +5; Bond +5
- **Chasing My Sister** — Top: Guts +10; Speed +5; Bond +5 || Bottom: Skill Pts +30
- **Just the Way You Are** — : Speed +15; Guts +15; In High Spirits hint +3; Speed +5; Guts +5; Light as a Feather hint +3
- **Leave It to the Roomie** — Top: Speed +10; Stamina +5; Bond +5 || Bottom: Energy +10; Bond +5
- **A Gal's Gotta Glam** — : Speed +10; Skill Pts +10
- **If You Got It, Own It** — : Energy -10; Speed +15; Breath of Fresh Air hint +3; Energy -10; Speed +10; Straightaway Recovery hint +3
- **A Simp's Aesthetics** — : Skill Pts +30; Bond +5
- **A Simp's Burdens** — Top: Stamina +15; Hydrate hint +1; Bond +5 || Bottom: Wit +15; Focus hint +1; Bond +5
- **A Simp's Lifestyle** — Top: Power +15; Skill Pts +20; Lead the Charge! hint +3; Power +10; Skill Pts +15; Lead the Charge! hint +1 || Bottom: Speed +35; Uma Stan hint +5; Bond +5; Speed +35; Uma Stan hint +1; Bond +5
- **Anything for My Classmates** — : Motivation +1; Energy -10; Speed +7; Stamina +7; Wit +7; Pace Chaser Savvy ○ hint +1; Bond +5
- **Great Expectations** — Top: Energy -10; Speed +15; Stamina +15; Pressure hint +1; Bond +5 || Bottom: Energy +20; Skill Pts +10; Bond +5
- **Rivals Know Best** — : Energy -10; Speed +15; Stamina +15; Skill Pts +20; Firm Course Menace hint +1; Bond +5
- **I'll Help Search!** — Top: Motivation +1; Stamina +10; Bond +10 || Bottom: Energy +10; Wit +10; Bond +10
- **I'll Go on Stage!** — : Stamina +15; Early Start hint +1
- **I'll Win!** — : Stamina +15; Overwhelming Pressure hint +1; Bond +5
- **Unseen Assistance** — : Wit +10; Sympathy hint +1; Bond +5
- **Words Aren't Enough** — : Speed +10; Wit +10; Bond +5
- **The Dream We All Share** — : Wit +10; Be Still hint +3; Bond +5; Wit +30; Lie in Wait hint +3; Bond +5
- **Marvelous☆Dive!** — Top: Wit +10; Skill Pts +10; Bond +5 || Bottom: Energy -10; Guts +25; Bond +5
- **Marvelous☆School!** — : Skill Pts +30; Bond +5
- **Marvelous☆Victory!** — : Energy -10; Guts +10; Wit +10; Skill Pts +20; Adrenaline Rush hint +3; Bond +5
- **Fires That Do Not Cross** — : Stamina +10; Skill Pts +10; Bond +5
- **That Which Generates Heat** — Top: Energy +10; Skill Pts +10; Soft Step hint +1; Bond +5 || Bottom: Energy -10; Stamina +25; Guts +25; Bond -5/+5
- **Passions That Guide** — : Stamina +10; Skill Pts +30; Burning Soul hint +1; Bond +5
- **Those with the Name of Symboli** — Top: Energy +15; Bond +5 || Bottom: Skill Pts +30; Playtime's Over! hint +1; Bond +5
- **To Set Oneself Free** — : Speed +10; Wit +10; Late Surger Savvy ○ hint +1; Bond +5
- **Tipped Scales** — : Wit +15; Take the Chance hint +3; Bond +5; Wit +30; From the Brink hint +3; Bond +5
- **Both High and Low** — Top: Speed +10; Power +10; Bond +5 || Bottom: Eager hint +1; Bond +5
- **BPM in Sync** — : Speed +15; End Closer Straightaways ○ hint +1; Bond +5
- **Connected EQs** — : Speed +10; Skill Pts +10; Serenity hint +1; Bond +5
- **Distant Feelings** — Top: Stamina +10; Feature Act hint +2; Bond +5 || Bottom: Power +10; Up-Tempo hint +2; Bond +5
- **An Important Signal** — : Skill Pts +20; Bond +5
- **This is Who I Am** — : Power +15; Wit +15; Neck and Neck hint +1; Bond +5
- **The Ultimate Omlet Training Arc** — Top: Motivation +1; Energy -5; Guts +15; Position Pilfer hint +1; Bond +1 || Bottom: Skill Pts +30; Bond +5
- **Sweat, Discipline, and Friendship!** — : Energy -10; Power +15; Guts +15; Bond +5
- **Miracle Makers! The Red-Hot Cheer Squad!** — : Energy -10; Stamina +20; Guts +20; Full of Vigor hint +3; Bond +5; Energy -10; Stamina +15; Guts +15; Pumped hint +1; Bond +5
- **It'll All Turn Out Fine** — : Speed +10; Wit +10; Max Energy +4; Bond +5
- **Re: START!** — Top: Energy +10; Wit +10; Updrafters hint +2; Bond +5 || Bottom: Power +20; Skill Pts +10; Light as a Feather hint +2; Bond +5
- **You Are Me** — : Speed +14; Guts +7; Wit +7; Dauntless hint +1; Bond +5
- **OH! MY! Ghost Hunt!** — : Energy -5; Power +10; Bond +5
- **Allies Assemble! A Princess Must Be Regal!** — : Energy -10; Power +20; Bond +5
- **Together as One! Grand Ghost Hunting Finale!** — : Energy -15; Power +30; Unyielding hint +1; Bond +5
- **Party Ditcher** — : Wit +10; Skill Pts +10; Bond +5
- **Thinking Freely** — Top: Energy +20; Corner Recovery ○ hint +2; Bond +10; Energy +15; Bond +5 || Bottom: Power +10; Intense Gaze hint +1; Bond +5
- **Overwhelming Freedom** — : Power +10; Wit +20; Daring Strike hint +1; Bond +5
- **A Wonderful Wedding?** — : Energy +15; Bond +5; Energy +15; Bond +5
- **The Theme's Decided!** — Top: Energy +25; Bond +5 || Bottom: Motivation +2; Bond +5
- **The Gift of Excitement** — : Energy +50; Hard Worker hint +1; Bond +5
- **Ikuno-style Cuteness Research** — : Max Energy +4; Stamina +15; Wit +5; Bond +5
- **Glasses-style Umadol Song ☆** — Top: Energy +15; Bond +10 || Bottom: Bond +10
- **Ikuno-style Socializing** — : Energy +15; Stamina +15; Guts +8; Wit +8; Keep Going! hint +3; Bond +5; Energy +10; Stamina +8; Guts +5; Wit +5; Full Throttle hint +3; Bond +5
- **Forever a Child in Our Eyes** — : Energy -5; Wit +15; Bond +5
- **They Grow Up So Fast** — Top: Energy -5; Kyoto Racecourse ○ hint +2; Bond +5 || Bottom: Energy +20; Bond +5
- **Hearts Full of Bittersweet Joy** — : Energy -10; Wit +25; Shatterproof hint +1; Bond +5
- **Researching the Limits of Running: Rapport** — Top: Motivation +1; Energy +10; Bond +5 || Bottom: Speed +5; Stamina +5; Wit +5; Pace Chaser Straightaways ○ hint +1/+3; Murmur hint +1; Bond +5; Speed +5; Wit +5; Pace Chaser Straightaways ○ hint +1; Bond +5
- **Researching the Limits of Running: Dreams** — : Speed +5; Stamina +5; Wit +5; Skill Pts +10; Bond +5
- **Researching the Limits of Running: Velocity** — : Energy +10; Skill Pts +30; Unstoppable hint +3; Energy +5; Skill Pts +10; Unstoppable hint +1
- **Where My Courage Comes From** — : Guts +15; Bond +5
- **A Mask with Many Faces** — Top: Motivation +1; Skill Pts +30; Bond +5; Energy -10; Skill Pts +5 || Bottom: Speed +7; Power +7; Guts +7; Bond +5
- **With All the Courage I Have** — : brp 1; Speed +5; Guts +15; Skill Pts +30; Speed Star hint +3; Bond +5; Speed +5; Guts +15; Speed Star hint +1; Bond +5
- **I'm Just Embarrassed** — : Skill Pts +25; Ramp Up hint +1; Bond +5; Skill Pts +15; Bond +5
- **I Just Need Practice** — : Skill Pts +25; Flustered Late Surgers hint +1; Bond +5; Skill Pts +15; Bond +5
- **Just Another Way to Show Love** — : Speed +7; Stamina +7; Power +7; Guts +7; It's On! hint +3; Bond +10; Speed +7; Power +7; It's On! hint +2; Bond +5; Energy +10; It's On! hint +1; Bond +5
- **A Half-Remembered Book** — : Stamina +10; Wit +10; Studious hint +1; Bond +5
- **Cooking Up a Rainbow** — : Stamina +10; Skill Pts +10; Tactical Tweak hint +1; Bond +5
- **Hobbies Bring Us Together** — : Stamina +10; Clairvoyance hint +1; Bond +5
- **I'm Gonna Buckle Down 'n' Work Hard!** — : 5s +3; Bond +5
- **I'm Gonna Run with Everyone!** — Top: Speed +10; Feature Act hint +2; Bond +5 || Bottom: Stamina +10; Straightaway Recovery hint +2; Bond +5
- **I'm Gonna Visit Home!** — : Energy -10; 5s +7; Overwhelming Pressure hint +1; Bond +7
- **My Source of Admiration** — : Motivation +1; Power +10; Fearless hint +1; Bond +5
- **You Make Me Who I Am** — Top: Power +7; Wit +7; Take the Chance hint +1; Bond +5 || Bottom: Skill Pts +10; Updrafters hint +1; Bond +5
- **Dynamic Duo** — : Power +10; Wit +10; Lie in Wait hint +1; Bond +5
- **A Seaside Resort, Love is in the Air** — : Speed +10; Speed +15; Wit +5; Bond +15
- **Thrilling Memories Still in My Heart** — : Speed +10; Speed +15; Power +5; Focus hint +1; Bond +15
- **Shine On Forever** — : Speed +30; Wit +10; Top Runner hint +1
- **All In** — : Wit +10; Skill Pts +20; Bond +5
- **Eat 'Em and Weep** — Top: Bond +10 || Bottom: Bond +10
- **Upping the Ante** — : brp 1; Speed +10; Wit +10; Skill Pts +20; Nothing Ventured hint +1; Bond +5; Skill Pts +10; Risky Business hint +1; brp 2; Speed +20; Stamina +20; Wit +20; Skill Pts +30; Nothing Ventured hint +3; Bond +5; Skill Pts +10; Risky Business hint +1
- **Repaying Your Kindness** — : Motivation +1; Guts +10; Bond +5
- **Because I Want You to Smile** — : Guts +15; Bond +5
- **I Gift You Fun and Joy!** — : Guts +10; Wit +10; Step on the Gas! hint +3; Bond +5; Guts +5; Wit +5; Acceleration hint +2/+3; Bond +5
- **Not All Phenomena Must Be Seen** — : Energy +20; Motivation +1; Stamina +5; Bond +5
- **The Big Picture Isn't So Big** — : Energy +25; Stamina +5; Bond +5
- **Not All Mysteries Must Be Solved** — : Energy +30; Stamina +5; Of Calm Mind hint +1; Bond +5
- **The Monarch's Weak Point** — Top: Motivation +2; Bond +5 || Bottom: Power +5; Wit +10; Bond +5
- **A New Way of Cool** — Top: Skill Pts +20; Preferred Position hint +1; Bond +5; Skill Pts +15; Bond +5 || Bottom: Power +10; Wit +10; Bond +5
- **The Monarch's Play Style** — : Power +10; Wit +20; Professor of Curvature hint +1; Bond +5
- **Chasing Down Turbo!** — Top: Speed +15; Guts +15; Bond +5; Energy -20; Speed +10; Guts +10; Playtime's Over! hint +1; Bond +5 || Bottom: Skill Pts +10; Bond +5
- **Gaming with Turbo!** — : Energy -5; Speed +15; Guts +15; Skill Pts +15; Bond +5; Energy -20; Speed +10; Guts +10; Givin' It 1000% hint +1; Bond +5
- **The Unbeatable Turbo!** — : Energy -20; Speed +10; Guts +10; Givin' It 1000% hint +2; Bond +5; Energy -5; Speed +15; Guts +15; Givin' It 1000% hint +3; Bond +5
- **The Problems in Running a Family Business** — : Motivation +1; Skill Pts +10; Bond +5
- **Cognitive Restructuring in a Virtual Space** — Top: Stamina +20; Bond +5 || Bottom: Skill Pts +10; Prepared to Pass hint +1; Bond +5
- **The Planner's Effect on the Party** — : Stamina +10; VIP Pass hint +1; Bond +5
- **To Uphold Oneself with Strictness** — : Power +10; Bond +5; Power +15; Late Surger Corners ○ hint +2; Bond +5
- **To Exert Oneself with Diligence** — Top: Energy +10; Power +10; Bond +5 || Bottom: Skill Pts +10; Sprinting Gear hint +2; Bond +5
- **To Conduct Oneself with Kindness** — : Power +15; Skill Pts +25; Lightning Surge hint +1; Bond +5
- **Giving up Candy's No Big Deal** — Top: Skill Pts +30; Bond +5 || Bottom: Energy +30; Passing Pro hint +2
- **As Long as You’re Happy** — : Speed +15; Front Runner Corners ○ hint +1; Bond +5
- **This Is Just Who I Am** — : Speed +10; Stamina +10; Taking the Lead hint +1; Bond +5; Speed +15; Stamina +15; Taking the Lead hint +3; Bond +5
- **Helios's Hype Heaven: The Lead-up ☆** — : Speed +5; Skill Pts +10; Bond +5; Speed +15; Skill Pts +20; Front Runner Straightaways ○ hint +1; Bond +5
- **Helios's Hype Heaven Week!** — : Skill Pts +15; Bond +5; Skill Pts +40; Tail Held High hint +1; Bond +10
- **Hype Heaven, Part Two!** — : Speed +10; Guts +5; Skill Pts +10; Perfect Spot! hint +1; Bond +5; Speed +15; Guts +10; Skill Pts +10; Perfect Spot! hint +3; Bond +5
- **What Do You Mean, "Stale?!"** — : Speed +15; Bond +5
- **The Big Prank Plan!** — : Power +15; Full Tilt hint +1; Bond +5
- **Executing the Plan!** — : Guts +20; Skill Pts +10; Maestro of the Mud hint +1; Bond +5
- **A Day off with Kris S** — Top: Max Energy +4; Motivation +1; Bond +5 || Bottom: Stamina +7; Power +7; Guts +7; Bond +5
- **Proud and Polar Opposites** — : Energy +15; Guts +10; Competitive Spirit ○ hint +2; Bond +5
- **Kris S the Coachinator** — : Stamina +15; Guts +15; Skill Pts +10; Claw Forward hint +1; Bond +5
- **Let's Use Our Imaginations** — Top: Energy +15 || Bottom: Speed +15
- **Let's Read a Story** — : Speed +10; Skill Pts +5; Bond +5
- **Let's Learn Through Immersion** — : Speed +10; Race Planner hint +1; Bond +5
- **First, Know Thyself** — : Speed +10; Power +10; Guts +10; Hydrate hint +1; Bond +5; Speed +5; Power +5; Guts +5; Bond +5
- **Second, Know Thy Duty** — : Skill Pts +40; Left-Handed ○ hint +3; Bond +5; Skill Pts +15; Left-Handed ○ hint +1; Bond +5
- **Third, Show Thy Spirit** — : Speed +7; Power +7; Guts +7; Skill Pts +15; Killer Tunes hint +3; Speed +7; Skill Pts +15; Killer Tunes hint +2; Skill Pts +15; Killer Tunes hint +1
- **Please Rerun Task** — Top: Energy +5; Motivation +1; Bond +5 || Bottom: Speed +10; Fast-Paced hint +1; Bond +5
- **Finding the Common Denominator** — : Speed +10; Skill Pts +15; Bond +5
- **The Fan-Appreciation Prize Drawing!** — : Speed +10; Trackblazer hint +1; Bond +5
- **One Should Give Gals Their Care** — : Max Energy +4; Energy +10; Skill Pts +10; Bond +5
- **One Should Show Umadols Their Utmost** — Top: Speed +15; Wit +10; Position Pilfer hint +1; Bond +5 || Bottom: Energy +30; Power +10; Bond +5; Energy +10; Power +5; Bond +5
- **One Should Share Friends' Hometown Love** — : Energy +10; Speed +5; Skill Pts +5; Sharp Streak hint +1; Bond +5; Energy +20; Speed +10; Skill Pts +10; Sharp Streak hint +3; Bond +5
- **The Blazing Chaos of the Morning Star** — Top: Stamina +10; Power +10; Bond +5 || Bottom: Energy +15; Motivation +1; Bond +5
- **A Yet Unnoticed Light** — : Stamina +10; Power +10; My True Strength hint +1; Bond +5
- **Clumsy Pair** — : Stamina +15; Power +15; Hot Pursuit hint +3; Bond +5; Stamina +7; Power +7; Hot Pursuit hint +1; Bond +5
- **Great, Another Headache** — : Speed +7; Wit +7; Bond +5; Speed +10; Wit +10; Bond +10
- **A Use for the Blaze** — Top: Skill Pts +20; Studious hint +1; Pace Strategy hint +1; Bond +5 || Bottom: Energy +20; Wit +10; Bond +5
- **Twinkles of One Wintry Eve** — : Speed +10; Wit +10; Fast & Furious hint +2; Bond +5
- **Marvelously Grown-Up** — : Stamina +5; Guts +5; Bond +5
- **The Secret to Staying Positive** — Top: Stamina +10; Guts +5; Bond +5 || Bottom: Be Still hint +2; Bond +5
- **Guess We're Trapped** — : Stamina +10; Dauntless hint +1; Bond +5
- **Where the Wind Calls** — : Guts +10; Bond +5; Speed +5; Guts +15; Bond +10
- **An Evocative Flavor** — Top: Energy +20; Bond +5 || Bottom: Speed +5; Guts +5; Slipstream hint +1; Bond +5
- **The Dream I Saw** — : Speed +3; Power +3; Guts +10; Ambitious Breeze hint +1; Bond +5; Speed +7; Power +7; Guts +15; Ambitious Breeze hint +3; Bond +5
- **Engrossed in Enjoyment** — : Energy +15; Motivation +1; Bond +5
- **Sharing in Sincerity** — Top: Speed +7; Stamina +7; Guts +7; Free-Spirited hint +1; Bond +5 || Bottom: Energy +25; Bond +5
- **Driven in Desire** — : Speed +4; Stamina +10; Guts +4; No Stopping Me! hint +1; Bond +5; Speed +8; Stamina +15; Guts +8; No Stopping Me! hint +3; Bond +5
- **Past: A Kimono Worn Long Ago** — Top: Wit +10; Intense Gaze hint +1; Bond +5; Wit +15; Intense Gaze hint +3; Restraint hint +1; Bond +10 || Bottom: Energy +15; Bond +5
- **Present: Tying the Obi** — : Skill Pts +25; Bond +5
- **Future: Taut Sandal Straps** — : Power +7; Wit +7; Razor-Sharp Steps hint +1; Bond +5; Power +15; Wit +15; Razor-Sharp Steps hint +3; Bond +5
- **Woe of a Guiding Hand** — : Power +10; Pressure hint +1; Bond +5
- **Sizing Up to the Past** — Top: Energy +15; Bond +5 || Bottom: Power +15; Bond +5
- **A Rivalry Renewed** — : Stamina +5; Power +10; Cooldown hint +1; Bond +5
- **What I Can Do** — : Speed +10; Guts +10; Bond +5
- **What I Can Try** — Top: Energy +15; Skill Pts +15; Bond +5 || Bottom: Speed +7; Power +7; Guts +7; Corner Acceleration ○ hint +1; Bond +5
- **What I Want to Do** — : Speed +7; Power +7; Guts +7; Neck and Neck hint +2; Bond +5
- **A Marvelous Cultural Exchange** — : Motivation +1; Skill Pts +10; Bond +5
- **Marvelously Limitless Energy! ☆** — Top: Skill Pts +30; Straightaway Recovery hint +1; Bond +5 || Bottom: Motivation +1; Energy +15; Bond +5 || Option 3: 5s +7; Bond +5
- **Out of Marvelousness** — : Speed +10; Stamina +10; Power +10; Indomitable hint +3; Bond +5; Speed +5; Stamina +5; Power +5; Indomitable hint +1; Bond +5
- **Our Everlasting Bond! Becoming Heroes with Bono!** — Top: Speed +10; Power +10; Frenzied Late Surgers hint +1; Bond +5 || Bottom: Max Energy +4; Bond +10
- **A Recipe for Communication** — : Max Energy +4; Skill Pts +10; Slick Surge hint +1; Bond +5
- **Nature Transforms Into... Princess Fighter?!** — : Speed +7; Power +7; Guts +7; Sharp Arc hint +2; Bond +5
- **Bono's Eatery: Everything's On the Menu!** — : Power +5; Wit +10; Bond +5
- **Bono's Eatery: A Place to Relax** — Top: Sunny Days ○ hint +2; Bond +5 || Bottom: Energy +10; Wit +5; Bond +5
- **Bono's Eatery: Always with You** — : Power +5; Wit +5; Skill Pts +10; Plan X hint +1; Bond +5
- **灰簾石の瞳** — Top: Motivation +1; Energy +15; Speed +5; Bond +5 || Bottom: Skill Pts +30; Unyielding Spirit hint +1; Fighting Spirit hint +1; Bond +5 || Option 3: Wit +15; Bond +15; Wit +10; Bond +5
- **水晶越しに覗く** — : Speed +5; Stamina +5; Wit +5; Skill Pts +15; Bond +5
- **金剛石を履き潰して** — : Wit +10; Speed +7; Stamina +7; Superb Gait hint +1; Bond +5
- **By the People** — : Skill Pts +20; Bond +5
- **No Way Home** — Top: Speed +10; Final Push hint +1; Bond +5 || Bottom: Energy -5; Guts +15; Bond +10
- **Through Telepathy** — : Speed +10; Guts +10; Unyielding hint +1; Bond +5
- **トレセン学園の奇妙な日常** — Top: Energy +10; Bond +5 || Bottom: Stamina +5; Guts +10; Bond +5
- **トレセン学園の非日常** — : Stamina +7; Guts +7; Hawkeye hint +1; Bond +5
- **ようこそトレセン学園へ** — : Stamina +7; Guts +7; Skill Pts +10; Burning Soul hint +1; Bond +5
- **お節介上手なネイチャさん** — Top: Motivation +1; Energy +10; Bond +5 || Bottom: Stamina +7; Power +7; Tail Held High hint +1; Bond +5
- **キラキラカフェで捕まえて** — : brp 1; Energy +30; Bond +5; brp 2; Stamina +10; Power +10; Nimble Navigator hint +1; Bond +5
- **それがアタシの生きる道** — : Stamina +10; Power +10; Perfect Spot! hint +3; Bond +5; Stamina +5; Power +5; Perfect Spot! hint +1; Bond +5
- **優美なる花々を仰いで** — Top: Speed +7; Stamina +7; All Set hint +1; Bond +5 || Bottom: Stamina +7; Guts +7; Skill Pts +15; Bond +5
- **つぼみの記憶** — : brp 1; Speed +10; Stamina +10; My True Strength hint +1; Bond +5; brp 2; Stamina +10; Guts +10; Skill Pts +20; Bond +5
- **凜々しく、花開き** — : Energy +10; Stamina +20; Light-Footed as a Hare hint +3; Bond +5; Energy +5; Stamina +10; Light-Footed as a Hare hint +1; Bond +5
- **LESSON.1　道具をそろえましょう** — : Speed +10; Power +5; Bond +5
- **LESSON.2　マナーを学びましょう** — Top: Speed +5; Pace Chaser Corners ○ hint +1; Bond +5 || Bottom: Energy +10; Power +5; Bond +5
- **LESSON.3　おもてなしをしましょう** — : Speed +10; Power +5; Lightning Step hint +1; Bond +5
- **ミッション『雷特訓』** — Top: Front Runner Savvy ○ hint +3; Wit +10; Bond +10; Front Runner Savvy ○ hint +1; Wit +5; Bond +5 || Bottom: Energy +10; Bond +5
- **ミッション『友を応援』** — Top: Speed +10; Power +10; Wit +10; Bond +5 || Bottom: Energy +20; Bond +5
- **緊急ミッション『エネルギー注入』** — : Energy +10; Wit +10; Skill Pts +10; Solid Preparation hint +1; Bond +5
- **みんなはひとりのために！** — : Stamina +10; Unrestrained Passion hint +2; Bond +10; Stamina +5; Unrestrained Passion hint +1; Bond +5
- **いつかの桜餅の味は** — Top: Stamina +10; Power +10; Guts +10; Bond +5 || Bottom: Speed +15; Wit +15; Bond +5 || Option 3: Energy +20; Motivation +1; Bond +5
- **ひとりはみんなのために！** — : Stamina +20; Skill Pts +10; On Your Left! hint +3; Bond +5; Stamina +10; Skill Pts +5; On Your Left! hint +1; Bond +5
- **ひとつひとつに、真心を** — : Power +5; Studious hint +1; Bond +5
- **誠心誠意、感謝をこめて** — Top: Energy +10; Stamina +7; Bond +5 || Bottom: Motivation +1; Wit +7; Bond +5
- **心づかいは、巡り巡って** — : Power +7; Wit +7; Hard Worker hint +1; Bond +5
- **As the Great Artists of Yore...** — : Power +15; Skill Pts +15; Bond +5; Skill Pts +10; Bond +5
- **As the Criminal from the North...** — : Stamina +15; Power +15; Bond +5; Power +10; Bond +5
- **As Bacchus, God of Wine...** — : Stamina +10; Power +10; Sturm und Drang hint +1; Bond +5
- **Fostering Gratitude** — : Skill Pts +30; Bond +5
- **Creating Smiles** — Top: Energy +30; Speed +10; Triple 7s hint +1; Bond +5; Energy +10; Bond +5 || Bottom: Speed +7; Wit +7; Skill Pts +20; Bond +5
- **Sharing Happiness** — : Speed +10; Wit +10; Skill Pts +20; Solid Strike hint +3; Bond +5; Speed +7; Wit +7; Skill Pts +15; Solid Strike hint +1; Bond +5
- **粗野な茶会と綺羅星** — Top: Speed +20; Bond +15; Speed +10; Bond +5 || Bottom: Skill Pts +25; Bond +5
- **衝撃が心臓を殴りつけて** — : Speed +10; Stamina +10; All I've Got hint +3; Bond +10; Energy -10; Speed +10; Stamina +10; Rising Pulse hint +1; Bond +5
- **咆哮はすべてを飲み込んで** — : Speed +15; Stamina +15; Rising Pulse hint +3; Bond +5; Speed +10; Stamina +10; Rising Pulse hint +2; Bond +5
- **披露宴ラプソディ** — : Speed +10; Power +10; Bond +5
- **ブライダル・プライド** — Top: Energy +25; Bond +5 || Bottom: Skill Pts +15; Fast-Paced hint +2; Bond +5
- **幸せを彩るヒト** — : Speed +10; Power +10; Guts +10; Can't Even Catch My Shadow hint +3; Bond +5; Speed +5; Power +5; Guts +5; Can't Even Catch My Shadow hint +1; Bond +5
- **思い出には、鍵があります** — Top: Wit +15; Bond +10 || Bottom: Max Energy +4; Energy +10; Intimidate hint +1; Bond +5
- **鍵を並べましょう** — Top: Speed +15; Dodging Danger hint +1; Bond +5 || Bottom: Wit +5; Skill Pts +10; Bond +10 || Option 3: Motivation +2; Bond +5
- **しっかり鍵をかけましょう** — Top: Speed +10; Guts +10; Wit +10; Skill Pts +10; Concentration hint +1; Bond +10 || Bottom: Motivation +3; Energy +25; Concentration hint +1; Bond +10
- **俺のGreat！！** — : Stamina +15; Bond +5
- **俺のGreatest！！！** — : Stamina +15; Sharp Gaze hint +1; Bond +5
- **俺のGOAT！！！！** — : Speed +5; Stamina +5; Power +5; Guts +5; 15,000,000 CC hint +1; Bond +5
- **大人チック☆おうちデート** — : Power +10; Skill Pts +15; Bond +5
- **ワクワク！デートプランニング** — Top: Skill Pts +35; Bond +5 || Bottom: Power +10; No Stopping Me! hint +1; Bond +5
- **最高のデートの作り方** — : Stamina +15; Power +15; No Stopping Me! hint +3; Bond +5; Stamina +10; Power +10; No Stopping Me! hint +2; Bond +5
- **開幕は突然に** — : Wit +10; Skill Pts +15; Bond +5
- **イヌさんウサギさん、あとオペラオー** — Top: Stamina +10; Deep Breaths hint +2; Bond +5 || Bottom: Speed +10; Corner Adept ○ hint +2; Bond +5
- **輝きの影で** — Top: Stamina +10; Wit +10; Beast Mode hint +1; Bond +5 || Bottom: Speed +10; Wit +10; Beeline Burst hint +1; Bond +5
- **リスケの嵐** — : Speed +10; Power +10; Bond +5
- **仕方ない……のかな** — Top: Guts +10; Skill Pts +10; Shifting Gears hint +1; Bond +5 || Bottom: Motivation +2; Energy +35; Bond +5
- **伝えるべき言葉は** — Top: Wit +10; Skill Pts +15; Summer Gust hint +1; Bond +5 || Bottom: Guts +10; Skill Pts +15; High Voltage hint +1; Bond +5
- **気楽に、冷静に** — : Speed +7; Stamina +7; Power +7; Bond +5
- **ほどよく、コスパよく** — Top: Energy +10; Skill Pts +20; Bond +5 || Bottom: Speed +3; Stamina +3; Power +3; Send It! ☆ hint +1
- **サイコーに、テンアゲで！！** — : Speed +10; Stamina +10; Power +10; Send It! ☆ hint +3; Bond +5; Speed +5; Stamina +5; Power +5; Send It! ☆ hint +2; Bond +5
- **太陽、裏から見てみる？** — : Speed +5; Guts +5; Wit +5; Bond +5
- **メンブレところによりゲリラ旅行☆** — : Skill Pts +15; Sympathy hint +2; Bond +5
- **やったる☆やっちゃんライブ！** — : Speed +5; Guts +5; Wit +5; Staggering Lead hint +1; Bond +5
- **御長寿番組の秘訣** — : Energy +15; Skill Pts +10; Bond +5
- **指先に想い込めて** — Top: Power +20; Tail Held High hint +1; Bond +5 || Bottom: Energy -10; Power +5; Guts +10; Dancer in the Dirt hint +1; Bond +5
- **あたしができること、全部** — Top: Power +20; Guts +10; Skill Pts +10; Dancer in the Dirt hint +3; Bond +5 || Bottom: Energy +10; Power +20; Guts +20; Bond +5
- **静寂に沈む** — Top: Energy +10; Stamina +5; Wit +5; Bond +5 || Bottom: Skill Pts +25; Tail Held High hint +2; Bond +5
- **温かな呼び声** — Top: Energy +15; Late Surger Corners ○ hint +1; Bond +5 || Bottom: Wit +30; Skill Pts +15; Bond +5
- **水面の向こうに** — Top: Stamina +20; Wit +10; Claw Forward hint +2; Bond +5 || Bottom: Stamina +10; Wit +20; Cooldown hint +2; Bond +5
- **マブダチ3人、最強屋台** — : Energy +15; Guts +10; Bond +15; Energy +5; Guts +5; Bond +5
- **仲間ってのは……** — : Guts +15; Skill Pts +15; Bond +15; Energy -10; Guts +20; Rampaging Passion hint +1; Bond +5
- **頂上作戦** — Top: Speed +10; Guts +30; Rampaging Passion hint +3; Bond +5; Guts +20; Rampaging Passion hint +2; Bond +5 || Bottom: Energy +15; Power +15; Skill Pts +15; Bond +5
- **想うゆえに届かず** — : Speed +10; Bond +5
- **想うゆえに進めず** — : Speed +10; Straightaway Acceleration hint +1; Bond +5
- **想うゆえに離れず** — : Energy -5; Speed +15; Speed Star hint +1; Bond +5
- **ボナペティ♪フランス料理！** — Top: Speed +15; Up-Tempo hint +3; Bond +15; Speed +5; Up-Tempo hint +1; Bond +5 || Bottom: Energy +15; Skill Pts +15; Bond +5
- **いつか頂点に立つために！** — : Energy +10; Motivation +1; Skill Pts +10; Steadfast hint +1; Bond +5
- **世界への飛翔** — Top: Speed +20; Stamina +20; Check hint +3; Bond +5; Speed +10; Stamina +5; Check hint +1; Bond +5 || Bottom: Energy +10; Speed +10; Stamina +10; Professor of Curvature hint +3; Bond +5; Energy +5; Speed +5; Stamina +5; Professor of Curvature hint +1; Bond +5
- **星は陰で輝く** — Top: Energy +10; Skill Pts +10; Bond +5 || Bottom: Medium Corners ○ hint +1; Bond +5
- **淡い灯に感謝を** — : Stamina +15; Bond +5
- **空の下で伝えましょう** — : Stamina +10; Serenity hint +1; Bond +5
- **勝負師にはまだ早い** — : Speed +15; Wit +15; Skill Pts +10; Bond +15; Skill Pts +10; Bond +5
- **『生』の条件** — : Stamina +15; Wit +15; Fighting Spirit hint +2; Bond +15; Stamina +10; Bond +5
- **欲しいものは、1つ** — : Wit +30; Skill Pts +30; Right-Handed Demon hint +3; Right-Handed ○ hint +2; Bond +5; Wit +10; Right-Handed Demon hint +1; Bond +5
- **タイマン禁止令、発令中** — : Power +10; End Closer Corners ○ hint +3; Bond +10
- **タイマンの原風景** — Top: Power +10; Straightaway Spurt hint +2; Bond +5 || Bottom: Energy +15; Guts +30; Bond +5
- **戦友と書いて『マブダチ』と読む** — Top: Energy +20; Power +15; Moonlight Slash hint +2; Bond +5 || Bottom: Power +25; Guts +10; Encroaching Shadow hint +2; Bond +5
- **デカメロンの神託** — Top: Energy +10; Stamina +10; Bond +5 || Bottom: Skill Pts +25; Lone Wolf hint +3; Bond +5
- **破壊と再生のフォースタス** — Top: Energy +15; Stamina +10; Guts +10; Bond +5 || Bottom: Guts +30; Bond +10
- **顕現せし我がユートピア** — : Stamina +15; Guts +15; Skill Pts +15; Elated hint +3; Bond +5
- **Awesome!　山頂の景色** — : Speed +10; Guts +10; Moxie hint +3; Bond +10; Speed +5; Guts +5; Moxie hint +1; Bond +5
- **Crisis!　はちみーのお店** — : Guts +10; Skill Pts +15; Bond +5
- **See Ya!　夢追う友人** — Top: Power +10; Guts +15; Unrestrained hint +1; Bond +5 || Bottom: Speed +10; Guts +15; Escape Artist hint +1; Bond +5
- **トレセン学園のPsychic?** — : Speed +10; Bond +5
- **Psychicは何を見る？** — Top: Energy +10; Bond +5 || Bottom: Speed +5; Power +5; Bond +5
- **キミは私のPsychic** — : Speed +15; Calm and Collected hint +1; Bond +5
- **毎日がラストラン** — Top: Speed +10; Bond +15 || Bottom: Energy +20; Risky Business hint +1
- **悔いのない生き方** — Top: Speed +15; End Closer Corners ○ hint +2; Bond +5 || Bottom: Power +15; End Closer Straightaways ○ hint +2; Bond +5 || Option 3: Energy +10; Superstan hint +1; Bond +5
- **未来の向こう岸** — : Energy +15; Speed +25; Superstan hint +3; Bond +15; Energy +10; Speed +15; Superstan hint +2; Bond +5
- **過去からの忘れ物** — Top: Power +10; Pace Strategy hint +1; Bond +5 || Bottom: Energy -10; Skill Pts +45; Full Throttle hint +5; Bond +5
- **今に繋げて** — Top: Stamina +20; Power +15; Bond +5 || Bottom: Power +10; Flash Forward hint +1; Bond +5
- **未来は私がつくります！** — : Power +40; Flash Forward hint +3; Bond +5; Power +20; Flash Forward hint +2; Bond +5
- **キングの流儀／クッキング編** — : Energy +10; Skill Pts +15; Bond +5
- **キングの流儀／ドレスアップ編** — Top: Speed +15; Power +15; Bond +5 || Bottom: Energy +10; Guts +10; Skill Pts +10; Bond +5
- **キングの流儀／相伝編** — Top: Speed +15; Power +15; Vying for the Throne hint +1; Bond +5 || Bottom: Energy +15; Guts +15; Unyielding Tenacity hint +1
- **先輩がんばる！** — : Energy +5; Power +5; Bond +5
- **修行がんばる！** — : Energy +5; Stamina +5; Bond +5
- **後輩がんばれ！** — : Energy +5; Stamina +5; Power +5; Iron Will hint +1; Bond +5
- **直球、投げ抜く勇気** — : Energy +15; Motivation +1; Bond +15; Energy +10; Motivation +1; Bond +5
- **エンジョイ・ベースボール！** — : Energy +10; Wit +10; Hanshin Racecourse ○ hint +2; Toward Victory hint +2; Bond +5
- **白球にエール乗せて** — Top: Wit +30; Skill Pts +15; Send It Flying! hint +3; Bond +5; Wit +20; Send It Flying! hint +1; Bond +5 || Bottom: Energy +15; Speed +30; Skill Pts +30; Bond +5; Energy +5; Speed +15; Skill Pts +10; Bond +5
- **君は、テンポ・ジュストなアンダンテ** — Top: Stamina +10; Straightaway Adept hint +2; Bond +10 || Bottom: Guts +10; Straightaway Recovery hint +2; Bond +10
- **クインディチェージマからローコ…でも** — Top: Energy +10; Stamina +10; Guts +10; Bond +5 || Bottom: Energy +25; Skill Pts +25; Bond +5
- **いずれグランディオーソなセッションへ** — : brp 1; Energy +15; Guts +30; Beeline Burst hint +2; Bond +5; brp 2; Energy +15; Skill Pts +30; Breath of Fresh Air hint +2; Bond +5
- **言えない言葉** — Top: Speed +10; Power +10; Bond +10 || Bottom: Speed +20; Skill Pts +20; Restraint hint +2; Bond +5
- **アタシだって――** — Top: Power +15; Skill Pts +10; Bond +5 || Bottom: Speed +10; Full of Vigor hint +1; Bond +5
- **隠しきれぬ牙** — : Speed +20; Power +10; Skill Pts +10; Full of Vigor hint +3; Bond +5; Speed +10; Skill Pts +10; Full of Vigor hint +2; Bond +5
- **虚ろなる灰簾石** — : Energy +15; Power +10; Bond +15; Energy +5; Power +10; Bond +5
- **不香の花に燃ゆ** — : Stamina +10; Power +15; Winter Runner ○ hint +3; Bond +5
- **恍惚の色彩** — : Power +20; Skill Pts +15; Chilling Wind hint +3; Bond +5
- **あたしとあなたの距離** — : Guts +10; Bond +5
- **あたしでも** — Top: Speed +10; Bond +5 || Bottom: Power +10; Bond +5
- **一歩ずつ、あなたとの距離を** — : Power +5; Guts +10; Hard Worker hint +1; Bond +5
- **お願い！ご褒美ちょうだい？** — : Skill Pts +30; Bond +5
- **野球！みんなでやろうよ！** — Top: Energy +15; Wit +10; Bond +5 || Bottom: Skill Pts +15; Start the Charge hint +2; Bond +5
- **絶対！ときめきパワー！** — Top: Energy +10; Wit +15; Fast & Furious hint +2; Bond +5 || Bottom: Energy +10; Skill Pts +15; Lie in Wait hint +2; Bond +5
- **Vol.1 『ストイックの向こう側』** — : 5s +5; Bond +10
- **Vol.2 『脈々と』** — Top: Energy +15; Speed +15; Bond +5 || Bottom: Speed +7; Power +7; Never Give Up hint +1; Bond +5
- **Vol.3 『その名はドゥラメンテ』** — : Energy +15; Speed +20; Power +20; Never Give Up hint +3; Bond +5; Energy +5; Speed +10; Power +10; Never Give Up hint +2; Bond +5
- **アイオライトの精神** — : Motivation +1; Wit +20; Bond +15; Motivation +1; Wit +5; Bond +5
- **シリマナイトの渚** — : Energy +10; Speed +10; Skill Pts +10; Rising Heat hint +2; Bond +5
- **カルセドニーが輝く** — Top: Wit +30; Keep Going! hint +2; Bond +5 || Bottom: Speed +10; Wit +10; Skill Pts +10; Burning Soul hint +2; Bond +5
- **観察！ターボの愛され力！** — : Stamina +10; Bond +5; Energy -5; Speed +10; Bond +5
- **発動！ターボのちょーのーりょく！** — : Stamina +15; Bond +5; Energy -5; Speed +10; Leader's Pride hint +1; Bond +5
- **みんなで！いっしょに校内放送！** — : Stamina +20; Top Runner hint +3; Bond +5
- **どーするロコドル！？** — Top: Stamina +20; Bond +5 || Bottom: Energy +25; Head-On hint +2; Bond +5
- **学べロコドル！！** — Top: Energy +10; Skill Pts +25; Bond +5 || Bottom: Call & Response hint +1; Bond +5
- **進めロコドル！！** — : Stamina +25; Guts +15; Call & Response hint +3; Bond +5; Stamina +15; Guts +10; Call & Response hint +2; Bond +5
- **完売！？思い出の味！！** — : Energy +5; Power +10; Guts +5; Bond +5
- **完敗！？全力クッキング！！** — : Energy +5; Power +10; Guts +5; Pedal to the Metal hint +3; Bond +5
- **完成！！世界で1つのスイーツ！！** — : Energy +10; Power +20; Guts +10; Top Gear hint +3; Bond +5; Energy +5; Power +10; Guts +5; Top Gear hint +2; Bond +5
- **ぶっ飛べ！空き缶と学級委員長！！** — : Speed +15; Bond +10
- **ちがう2人で、いっしょの1日** — : Speed +20; Sprinting Gear hint +2; Bond +5
- **飛び越えたい、隣の貴方** — Top: Energy +15; Speed +15; Rocket Start hint +2; Bond +5 || Bottom: Power +15; Skill Pts +25; Lightning Slash hint +2; Bond +5
- **『今』必要なもの** — : Skill Pts +10; Bond +5
- **なくしてしまった楽しさ** — : Wit +5; Bond +5
- **忘れていた輝き** — : Wit +5; Changing Gears hint +1; Bond +5
- **強き器に強き心** — Top: Mile Straightaways ○ hint +1; Bond +5 || Bottom: Medium Straightaways ○ hint +1; Bond +5
- **強き器に気高き華** — : Speed +10; Bond +5
- **強き器に『心技脚』あり** — : Speed +10; It's On! hint +1; Bond +5
- **王の気稟** — Top: Motivation +1; 5s +3; Bond +10 || Bottom: Energy +15; Skill Pts +10; Bond +5
- **王の下知** — Top: Guts +20; High Speed hint +1; Bond +5 || Bottom: 5s +3; Divine Speed hint +1; Bond +5
- **王の天資** — : 5s +7; Skill Pts +15; Divine Speed hint +3; Bond +5; 5s +5; Skill Pts +10; Divine Speed hint +2; Bond +5
- **夢の約束** — : Guts +10; Bond +5
- **2人だけの輝き** — Top: Guts +10; Bond +5 || Bottom: Energy +10; Power +10; Bond +5
- **夢で共に輝いて** — : Guts +15; Trackblazer hint +1; Bond +5
- **それはいつかのイニーツィオ** — : Stamina +10; Bond +5
- **そして2人はア・ポコ・ア・ポコ** — : Stamina +15; Bond +5
- **リヴァーレだからこそ** — : Stamina +15; Rushing Gale! hint +1; Bond +5
- **めくるめくミルテの花** — Top: Energy +5; Motivation +1; Bond +5 || Bottom: Power +10; Bond +5
- **愛を込めて、乾杯の歌を** — : Stamina +5; Power +5; Bond +5
- **そして私は、君を愛す** — : Power +20; Unruffled hint +1; Bond +5
- **お姉ちゃんにもご褒美を** — : Speed +10; Bond +5
- **この気持ち、受け取って？** — : Speed +10; Bond +5
- **言わなくても伝わっちゃうの♪** — Top: Speed +15; Relax hint +1; Bond +5 || Bottom: Skill Pts +25; Bond +5
- **ぶきよう・シェイプアップ** — : Stamina +15; Skill Pts +15; Bond +5
- **しんけん・クッキング** — : Stamina +30; Guts +15; Headliner hint +2; Feature Act hint +2; Bond +5; Stamina +15; Feature Act hint +2; Bond +5
- **ひたむき・トレーニング** — : Stamina +15; Guts +15; Headliner hint +2; Bond +5; Stamina +15; Headliner hint +1; Bond +5
- **のんびりほっこりな愛娘** — : Guts +15; Bond +5
- **花冠に懸ける夢** — Top: Guts +15; Bond +5 || Bottom: Energy +15; Bond +5
- **もう1度！何度でも！** — : Speed +5; Power +5; Guts +15; Unstoppable hint +1; Bond +5
- **『ありがとう』** — Top: Power +10; Skill Pts +15; Bond +5 || Bottom: Energy +25; Straightaway Adept hint +3; Bond +5
- **『ごめんね』** — Top: Power +10; Skill Pts +15; Bond +5 || Bottom: Energy -5; Power +20; Turbo Sprint hint +1; Bond +5
- **『どういたしまして！』** — : Power +30; Guts +15; Turbo Sprint hint +3; Bond +5; Power +20; Guts +10; Turbo Sprint hint +2; Bond +5
- **憧憬の風** — : Energy +10; Bond +5
- **本音を聞かせて** — : Energy +10; Speed +15; No Looking Back hint +2; Bond +5
- **あなたの止まり木** — : Energy +10; Speed +25; Power +10; Reckless Charge hint +3; Bond +5
- **じっとしてるなんて……無理っス！** — : Power +5; Guts +5; Bond +5
- **『みんな』でファイヤー！っス！** — : Power +10; Bond +5
- **アンタに足りないのはコレっス！！** — : Power +5; Guts +5; Moonlit Flash hint +1; Bond +5
- **宇宙大冒険（日帰り）** — Top: Energy +5; Skill Pts +15; Bond +5 || Bottom: Wit +40; Bond +5
- **“TAMA”探索ミッション** — Top: Energy +10; Speed +10; Take the Chance hint +2; Bond +5 || Bottom: Wit +15; From the Brink hint +1; Bond +5
- **大豆は宇宙** — : Wit +40; From the Brink hint +3; Bond +5; Wit +25; From the Brink hint +2; Bond +5
- **普通に見えても……？** — Top: Stamina +20; Locked On hint +1; Bond +5 || Bottom: Energy +25; Bond +5
- **無意識の特技……？** — Top: Stamina +20; Guts +10; Bond +5 || Bottom: Stamina +10; Sure Shot hint +1; Bond +5
- **やっぱり普通だ！** — : Stamina +25; Skill Pts +15; Sure Shot hint +3; Bond +5; Stamina +15; Skill Pts +10; Sure Shot hint +2; Bond +5
- **愛されショーグン、見参！** — Top: Guts +10; Bond +5 || Bottom: Energy +10; Bond +5
- **うっかりショーグン、撃沈！** — : Speed +5; Guts +5; Bond +5
- **これぞ天下の大将軍！** — : Speed +5; Power +5; Guts +5; Dauntless hint +1; Bond +5
- **1人でだって** — Top: Wit +10; Sufficient Thrust hint +2; Bond +5 || Bottom: Speed +10; Straightaway Spurt hint +2; Bond +5
- **周りに目を向けて** — : Energy +15; Wit +15; Bond +5; Wit +15; Bond +5
- **助ける番** — Top: Speed +15; Wit +30; Soaring Stride hint +2; Bond +5 || Bottom: Speed +7; Wit +7; Skill Pts +30; Encroaching Shadow hint +2; Bond +5
- **子どものハートに火をつけろ！** — : Speed +5; Power +5; Guts +10; Bond +5
- **俺のノーティ・キッズ** — Top: Energy +10; Guts +10; Leap Forward hint +2; Bond +5 || Bottom: Guts +15; Lightning Surge hint +1; Bond +5
- **俺なりにストレート！！** — : Speed +7; Power +7; Guts +10; Lightning Surge hint +2; Bond +5
- **新月は満ちる** — Top: Power +10; Bond +5 || Bottom: Skill Pts +20; Bond +5
- **時雨のように** — : Stamina +5; Power +5; Bond +5
- **代演者はいらない** — : Stamina +5; Power +5; Elated hint +1; Bond +5
- **どうぞ、お気になさらず** — : Stamina +10; Power +10; Bond +15; Power +5; Bond +5
- **そぶりも、見せず** — Top: Skill Pts +15; Goin' First hint +2; Bond +5 || Bottom: Stamina +5; Power +10; Before Anyone! hint +1; Bond +5
- **誰にも、悟られず** — : Power +30; Stamina +15; Before Anyone! hint +3; Bond +5; Power +20; Stamina +10; Before Anyone! hint +2; Bond +5
- **あの頂を越えるため** — : Speed +10; Bond +5
- **デカめのファイルをzip形式で** — Top: Speed +10; Bond +5 || Bottom: Skill Pts +25; Bond +5
- **その一輪、凜と咲く** — : Speed +10; Power +5; Cyclone Flash hint +1; Bond +5
- **ヴィブ・ラ・フランス♪** — : Energy +10; Speed +5; Power +5; Bond +10
- **スキップを止めないで** — : Energy +10; Speed +5; Power +5; Tail Held High hint +3; Bond +10
- **夢見る私の手を取って** — : Energy +10; Speed +15; Power +15; Tail Nine hint +3; Bond +10
- **あの日の出会い** — : Energy +10; Motivation +1; Skill Pts +10; Bond +5
- **よすがを探して** — : Energy +10; Motivation +1; Skill Pts +10; An Honest Step hint +1; Pounding Chest hint +1; Bond +5
- **憧れに手をのべて** — Top: Power +20; Guts +20; Fluttering Heart hint +3; Bond +5; Power +10; Guts +5; Fluttering Heart hint +1; Bond +5 || Bottom: Energy +20; Power +10; Skill Pts +10; Frontal Attack hint +3; Bond +5; Energy +10; Power +5; Frontal Attack hint +1; Bond +5
- **わたしの得意なこと！** — Top: Energy +10; Stamina +10; Bond +5 || Bottom: Bond +15 || Option 3: Skill Pts +45; Bond +5
- **わたしの苦手なこと！** — Top: Stamina +10; Guts +10; Unshakeable Faith hint +2; Bond +5 || Bottom: Stamina +10; Guts +5; Unwavering Ambition hint +1; Bond +5
- **（わたしの大切なこと）** — : Stamina +20; Guts +20; Unwavering Ambition hint +3; Bond +5; Stamina +15; Guts +10; Unwavering Ambition hint +2; Bond +5
- **願うごとに☆** — : Energy +10; Speed +15; Bond +5
- **どんな時だってウマドル☆** — : Energy +15; Speed +30; Taking the Lead hint +2; Early Lead hint +2; Bond +5; Energy +5; Speed +10; Early Lead hint +2; Bond +5
- **幸運のウマドル☆** — : Energy +10; Speed +20; Taking the Lead hint +2; Bond +5; Speed +15; Taking the Lead hint +1; Bond +5
- **五行相生・花風水♪** — : Wit +25; Bond +15; Wit +10; Bond +5
- **陰陽四象、陽の陽** — Top: Energy +10; Wit +10; Pioneer hint +3; Bond +5; Pioneer hint +2; Bond +5 || Bottom: Energy +10; Wit +10; Dust Off hint +3; Bond +5; Dust Off hint +2; Bond +5
- **五行相剋・大ピンチ？** — Top: Wit +30; Speed +10; Pioneer of the Sands hint +2; Bond +5 || Bottom: Energy +15; Wit +15; Skill Pts +10; Sand Virtuoso hint +2; Bond +5
- **AIマスター・アキュート** — Top: Stamina +10; Bond +5 || Bottom: Guts +20; Bond +5
- **チャンプへの道** — : Stamina +5; Guts +5; Bond +5
- **困ったときはお互い様** — : Stamina +10; Guts +5; Full Speed! hint +1; Bond +5
- **ハチャメチャに、ウマ娘！** — : Speed +10; Bond +5
- **ハチャメチャに、元気なボクがいい！** — : Speed +15; Bond +5
- **ハチャメチャに、――面白いんだから！** — : Speed +15; Miraculous Step hint +1; Bond +5
- **この一撃は我が決意** — Top: Energy +10; Guts +10; Bond +5 || Bottom: Energy +25; Sapporo Racecourse ○ hint +3; Bond +5
- **この眼差しは我が切望** — : Energy +10; Guts +15; Frontal Breakthrough hint +1; Bond +5
- **全て、我が愛のため** — : Energy +15; Guts +15; Just Rule hint +3; Bond +5; Energy +15; Just Rule hint +2; Bond +5
- **月下のヴァンパイア** — : Energy +10; Motivation +1; Skill Pts +10; Bond +10
- **渇きのヴァンパイア** — Top: Energy +5; Speed +15; Bare Passion hint +3; Bond +5 || Bottom: Energy +5; Power +15; Self-Restraint hint +3; Bond +5 || Option 3: Energy +15; Skill Pts +30; Bond +5
- **魔女とヴァンパイア** — Top: Speed +25; Power +15; Pure Instincts hint +2; Bond +5 || Bottom: Speed +25; Skill Pts +15; Sharp-Witted Composure hint +2; Bond +5
- **グルメフェア企画、始動！** — : Guts +15; Bond +5
- **ピュアな心で、フェア準備！** — : Speed +5; Power +5; Guts +10; Bond +5
- **いざ開幕！グルメフェアinレース場** — : Speed +5; Power +5; Guts +5; Corner Connoisseur hint +1; Bond +5
- **真夜中の来訪者** — : Wit +15; Bond +5
- **シーザリオのお弁当** — : Speed +5; Wit +10; Bond +5
- **導く者たちの休日** — : Speed +5; Wit +10; Skill Pts +10; Refraction Arc hint +1; Bond +5
- **異文化ティーチング、デス！** — : Speed +5; Wit +10; Bond +10
- **積極トーキング、デス！** — Top: Speed +10; Wit +10; Fearless Advance hint +2; Bond +5 || Bottom: Wit +15; Peerless Boldness hint +1; Bond +5
- **前向きシンキング、デス！** — : Wit +20; Skill Pts +20; Peerless Boldness hint +3; Bond +5; Wit +15; Skill Pts +10; Peerless Boldness hint +2; Bond +5
- **Etude** — : Guts +15; Bond +10
- **Premiere** — Top: Energy +10; Speed +5; Power +5; Guts +5; Leap Premonition hint +2; Bond +5 || Bottom: Speed +5; Power +5; Guts +5; Gamma Ray Burst hint +1; Bond +5
- **Remake** — Top: Speed +10; Power +10; Guts +10; Gamma Ray Burst hint +3; Bond +5 || Bottom: Energy +10; Guts +10; Skill Pts +25; Bond +5
- **Complete the mission** — Top: Wit +10; Bond +5 || Bottom: Energy -10; Speed +20; Bond +5
- **Reciprocate Your Dreams** — : Speed +5; Wit +5; Bond +5
- **For You** — : Wit +5; Skill Pts +10; Innate Experience hint +1; Bond +5
- **威嚇上等** — Top: Energy +10; Motivation +1; Power +10; Bond +15; Motivation +1; Power +5; Bond +5 || Bottom: Energy +15; Power +15; Skill Pts +15; Bond +5
- **プライドと根性** — : Energy +10; Power +15; Bond +5
- **メンツの問題** — Top: Stamina +20; Power +20; Strong Steps hint +2; Bond +5 || Bottom: Energy +15; Power +10; Skill Pts +15; Embracing Virtue and Vice hint +2; Bond +5
- **姉御は怯まず** — : Max Energy +4; Energy +10; Guts +10; Bond +10
- **姉御はこだわらず** — : Energy +10; Guts +10; Early Start hint +2; Bond +5
- **ただ力で喰らいあう** — : Energy +10; Speed +10; Power +10; Guts +10; Daring Strike hint +2; Bond +5
- **『邂逅』** — : Speed +10; Bond +5
- **『希求』** — : Energy +25; Bond +5
- **『共鳴』** — Top: Energy +10; Speed +15; Power +15; Beast Mode hint +2; Bond +5 || Bottom: Speed +10; Skill Pts +30; Breaking Free hint +2; Bond +5
- **流しのラッキー・フクキタ** — : Guts +10; Bond +5
- **七転び八起き六昆布** — Top: Guts +10; Bond +5 || Bottom: Guts +5; Power +5; Bond +5
- **伝説再臨** — : Speed +5; Power +5; Guts +5; Sharp Arc hint +1; Bond +5
- **Feature:“Me”** — : Energy +10; Motivation +1; 5s +3; Bond +15; Energy +10; Motivation +1; Bond +5
- **Beta:“Me”** — Top: Skill Pts +10; Fuse hint +2; Surprise Attack hint +2; Bond +5 || Bottom: Energy +25; 5s +5; Bond +5
- **Release:“Me”** — Top: 5s +5; Skill Pts +15; Chain Reaction hint +2; Bond +5 || Bottom: Energy +15; Stamina +25; Like a Blaze hint +2; Bond +5
- **納得するまでやるんだからっ！** — : Energy +10; Front Runner Straightaways ○ hint +1; Bond +10
- **たとえ子どもっぽくたって！** — Top: Energy +10; Wit +20; Feature Act hint +2; Bond +5 || Bottom: Energy +10; Skill Pts +20; Fast-Paced hint +2; Bond +5
- **バブリー水泳競技会！** — Top: Energy +10; Speed +10; Wit +20; One Sky, One Goal hint +3; Bond +5; Energy +5; Wit +10; One Sky, One Goal hint +1; Bond +5 || Bottom: Energy +10; Wit +20; Skill Pts +10; Top Runner hint +3; Bond +5; Energy +5; Wit +5; Skill Pts +5; Top Runner hint +1; Bond +5
- **適切なDistance** — Top: Energy +10; Motivation +1; Skill Pts +10; Bond +5 || Bottom: Power +45; Bond +5
- **The Best Partner** — Top: Energy +10; Scramble hint +2; Bond +5 || Bottom: Stamina +10; First Step hint +2; Bond +5
- **WOTAGEI** — Top: Stamina +30; Power +10; Claw Forward hint +2; Bond +5 || Bottom: Power +25; Skill Pts +15; A Journey in a Step hint +2; Bond +5
- **知りたい！ゼッタイ！試してみたい！** — : Energy +5; Wit +10; Skill Pts +10; Bond +5
- **伝えたい！ゼッタイ！広めてみたい！** — : Energy +10; Speed +10; Wit +25; Brave and Bold hint +2; High Pitch hint +2; Bond +5; Energy +5; Wit +10; High Pitch hint +2; Bond +5
- **隠れたい！ゼッタイ！忍んでいたい！** — : Energy +5; Speed +10; Wit +15; Brave and Bold hint +2; Bond +5; Wit +15; Brave and Bold hint +1; Bond +5
- **探求・辛ウマの極意！** — Top: Energy +10; Motivation +1; Skill Pts +10; Bond +5 || Bottom: Speed +15; Be Still hint +3; Bond +15; Speed +5; Be Still hint +1; Bond +5
- **これぞはなむけ、ウマ景色** — Top: Energy +10; Speed +5; Power +5; Start the Charge hint +2; Bond +5 || Bottom: Speed +15; Rampaging Passion hint +1; Bond +5
- **栄光は唐辛子を添えて** — : Energy +5; Speed +20; Power +20; Rampaging Passion hint +3; Bond +5; Energy +5; Speed +15; Power +10; Rampaging Passion hint +2; Bond +5
- **創造のために必要なのは** — : Stamina +5; Power +5; Bond +5
- **覇王に退却はない** — : Stamina +5; Power +5; Bond +5
- **太陽の役割** — Top: Stamina +5; Power +10; Speed Star hint +1; Bond +5 || Bottom: Skill Pts +30; Bond +5
- **今日も情熱ダイナミック！** — Top: Energy +10; Skill Pts +10; Bond +5 || Bottom: Guts +10; Believe in Yourself hint +2; Bond +5
- **試される咬合力……！？** — Top: Speed +5; Power +5; Steady Effort hint +2; Bond +5 || Bottom: Energy +10; Skill Pts +10; Bond +5
- **違いがあるのは、すっごく楽しい！** — Top: Guts +40; Fruits of Labor hint +2; Bond +5 || Bottom: Speed +10; Power +10; Guts +10; Skill Pts +10; Forthright hint +2; Bond +5
- **在りし日の“皇帝”** — : Energy +10; Motivation +1; Wit +15; Bond +5
- **掲げた理想は遥か高く** — Top: Energy +5; 5s +3; Satisfying Pace hint +1; Bond +5 || Bottom: Energy +5; Wit +15; Slipstream hint +1; Bond +5 || Option 3: Energy +15; Skill Pts +15; Bond +5
- **尊き大望はその胸に** — Top: 5s +5; Skill Pts +15; Check hint +3; Bond +5; 5s +3; Check hint +1; Bond +5 || Bottom: Speed +10; Wit +20; Skill Pts +10; Perfect Spot! hint +3; Bond +5; Speed +5; Wit +10; Perfect Spot! hint +1; Bond +5
- **いつもそこにいる優しさ** — : Power +15; Bond +10
- **笑顔の贈り物** — : Energy +10; Stamina +10; Power +10; Bond +10
- **夜空、刹那に輝き** — Top: Stamina +20; Power +20; Pure Perfection hint +2; Bond +5 || Bottom: Power +25; Skill Pts +15; Curtain Closer hint +2; Bond +5 || Option 3: Energy +25; Guts +30; Bond +5
- **マブで優しいお姉さん** — : Energy +5; Speed +10; Bond +5
- **ナイショの横顔** — : Speed +5; Bond +5
- **アコガレの背中** — : Speed +15; Can't Even Catch My Shadow hint +1; Bond +5
- **ハロー、ディス地球！** — : Max Energy +4; Speed +10; Power +5; Bond +10
- **夢と友情のディス地球** — Top: Max Energy +4; Speed +10; Power +5; Single-Minded Advance hint +2; Bond +5 || Bottom: Speed +10; Power +5; Unyielding Tenacity hint +1; Bond +5
- **ディス地球、それは……** — : Speed +15; Power +15; Unyielding Tenacity hint +2; Bond +5
- **#おうち時間** — Top: Energy +10; Guts +10; Bond +5 || Bottom: Speed +30; Opening Leg Adept hint +1; Bond +5
- **#カレン奮闘中** — Top: Energy +5; Speed +5; Power +5; Guts +10; Bond +5 || Bottom: Skill Pts +20; Bond +10
- **#Curren for U♡** — Top: Speed +10; Power +10; Guts +20; Fierce Clash hint +2; Bond +5 || Bottom: Energy +15; Skill Pts +25; Concentration hint +2; Bond +5
- **“成果”を求めて** — : Wit +20; Bond +10
- **貴方の“強み”は** — : Wit +20; Unyielding Spirit hint +2; Bond +5
- **マネジメントは誰がために** — : Wit +40; Big-Sisterly hint +2; Bond +5
- **人情派食堂ネイチャ** — : Stamina +10; Bond +5
- **友だちはどこに？** — Top: Stamina +10; Bond +5 || Bottom: Energy +10; Bond +5
- **みんなのネイチャとは** — : Energy +5; Stamina +10; Relax hint +1; Bond +5
- **勝利を愛して** — : Energy +10; Motivation +1; Speed +15; Bond +10
- **アイは貪欲** — Top: Energy +10; Speed +20; Power +20; Bond +5 || Bottom: Motivation +1; Speed +30; Skill Pts +15; Bond +5
- **果てしなきアーモンドアイ** — Top: Energy +10; Speed +25; Power +10; Singularity hint +2; Brilliant Mind hint +2; Bond +5; Energy +5; Speed +10; Singularity hint +1; Brilliant Mind hint +1; Bond +5 || Bottom: Energy +10; Speed +20; Skill Pts +15; Beeline Burst hint +2; Professor of Curvature hint +2; Bond +5; Energy +10; Speed +5; Beeline Burst hint +1; Professor of Curvature hint +1; Bond +5
- **とっておきの決まりごと！** — Top: Power +10; Bond +5 || Bottom: Energy +15; Bond +5
- **見たことのない頂へ！** — : Power +10; Bond +5
- **一番強いのは！** — : Power +5; Cyclone Flash hint +1; Bond +5
- **歩くような速さで** — : Motivation +1; Stamina +40; Guts +20; In One Fell Swoop hint +2; Bond +15
- **ひもとけ灰色のディクショナリー** — : Energy +5; Power +5; Bond +5
- **魂に憩いもたらす賛歌よ** — Top: Power +15; Skill Pts +15; Bond +5 || Bottom: Stamina +25; Bond +5
- **見せつけよ暗き眩き閃光を** — : Stamina +10; Power +15; Sharp Streak hint +1; Breach hint +1; Bond +5
- **綺麗な花には毒がある？** — : Motivation +1; Energy +5; Speed +15; Bond +5
- **それはただただ咲き誇る** — Top: Energy +5; Speed +15; Power +5; Bond +5 || Bottom: Energy +5; Breakin' Out hint +2; Bond +5
- **そして今日も花が咲く** — Top: Energy +5; Speed +20; Complete Combustion hint +1; Relentless Approach hint +1; Bond +5 || Bottom: Energy +25; 5s +5; Bond +5
- **新たなるMission** — : Energy +5; Speed +5; Bond +5
- **愛おしきMemories** — : Energy +5; Speed +5; Bond +5
- **忘れじのPhotograph** — Top: Energy +5; Speed +10; Wind Slash hint +1; Bond +5 || Bottom: Power +25; Bond +5
- **迷える蕾と咲き乱れるオンリーワン** — : Motivation +1; Wit +10; Skill Pts +15; Bond +5
- **母なる大地の教え** — : Motivation +1; Speed +15; Wit +15; Graceful Gait hint +1; Bond +5
- **Innocent Wildflower** — : Energy +10; Speed +5; Wit +20; Independence hint +1; Fast & Furious hint +1; Bond +5
- **優しさは陰より出でて** — Top: Speed +5; Power +5; Guts +15; Bond +5 || Bottom: Motivation +2; Energy +25; Bond +5
- **すれ違いに効く潤滑油** — Top: Guts +15; Pioneer hint +1; Bond +5 || Bottom: Speed +10; Power +10; Guts +10; Bond +5
- **感謝困惑雨あられ** — : Guts +25; Sandstorm Flash hint +1; Magnificent Sand Stride hint +1; Bond +5
- **パーソナルトレーナー、ブエナ** — : Motivation +1; Energy +15; Power +20; Bond +15; Power +15; Bond +5
- **以心伝心……？** — : Motivation +1; Stamina +10; Power +15; Bond +5
- **優しさのおすそ分け** — Top: Stamina +10; Power +30; Reign hint +2; Bond +5 || Bottom: Energy +20; Power +20; Elated hint +2; Bond +5
- **やるときゃやるっての！！** — : Guts +10; Bond +5
- **全力出せ！コラァ！！** — Top: Guts +10; Bond +5 || Bottom: Motivation +1; Energy +5; Bond +5
- **別に嬉しくなんかねーし！！** — : Guts +15; Trending in the Charts! hint +1; Bond +5
- **走って、最速** — : Energy +10; Guts +15; Bond +5
- **走って、私に似た――** — Top: Energy +15; Guts +15; Bond +5 || Bottom: Speed +5; Power +5; Guts +5; Bond +5
- **走って、私と、走って** — Top: Energy +15; Guts +25; The Fight's Not Over Yet! hint +2; Bond +5 || Bottom: Speed +10; Power +10; Guts +20; Escape Artist hint +2; Bond +5
- **わたしの悩み、父への想い** — : Energy +10; Speed +15; Bond +5
- **大人になるための魔法** — Top: Speed +20; Power +10; Bond +5 || Bottom: Energy +10; Guts +20; Bond +5
- **拝啓、お父さん** — : brp 1; Speed +25; Changing Gears hint +1; High Voltage hint +1; Bond +5; brp 2; Speed +25; Changing Gears hint +1; High Voltage hint +1; Bond +5
- **バスがなければ脚を使えばいいじゃない** — : Speed +10; Wit +15; Bond +10
- **彼方の栄冠へ** — Top: Energy +10; Wit +20; No Looking Back hint +3; Bond +5 || Bottom: Speed +5; Wit +25; Reckless Charge hint +1; Bond +5
- **ハートを懸けた対決** — : Speed +20; Wit +30; Reckless Charge hint +3; Bond +5; Speed +10; Wit +20; Reckless Charge hint +2; Bond +5
- **小さきものとの邂逅** — : Wit +5; Bond +5
- **いつしか変わる、愛情へ** — : Wit +10; Bond +5
- **愛情がもたらす決断** — : Wit +15; 15,000,000 CC hint +1; Bond +5
- **背中でうなるは浪花節** — : Energy +10; Motivation +1; Power +10; Bond +5
- **誰かの道を照らすなら** — Top: Energy +10; Stamina +10; Power +15; Slipstream hint +1; Bond +7 || Bottom: Power +20; Skill Pts +15; Opening Leg Adept hint +1; Bond +7
- **遠くで光るその走り** — Top: Power +35; Divine Speed hint +2; Proven Mettle hint +1; Bond +5 || Bottom: Stamina +15; Power +20; Divine Speed hint +2; Long Haul hint +1; Bond +5
- **マッスル、ただひたすらに** — : Motivation +1; Stamina +30; Power +10; Guts +20; Latent Fighting Spirit hint +2; Bond +15
- **“私たち”との相性** — : Energy +5; Speed +5; Bond +5
- **似たものbloodline☆** — Top: Speed +15; Bond +5 || Bottom: Energy +5; Speed +5; Power +5; Bond +5
- **魔法使いの弟子** — : Speed +15; Skill Pts +10; Bravery Slash hint +1; Bond +5
- **グレイッシュ倶楽部、結成** — : Motivation +1; Energy +10; Bond +5
- **グレイな釣り日和** — : Speed +15; Bond +5
- **グレイなカラオケ大会** — : Speed +20; Peak Ferocity hint +1; Bond +5
- **近似的ビッグシスター** — Top: Motivation +1; Wit +15; Bond +10 || Bottom: Speed +15; Wit +15; Bond +5
- **潜在的ソウルメイト** — Top: Wit +15; Peerless hint +1; Bond +5 || Bottom: Energy +10; Wit +20; Bond +5
- **大衆的チアフレンド** — : Wit +25; Energetic hint +1; Innate Experience hint +1; Bond +5
- **可愛いが最強？** — : Energy +5; Stamina +15; Bond +5
- **可愛いを実践！** — Top: Motivation +1; Energy +10; Stamina +15; Bond +5 || Bottom: Stamina +20; Skill Pts +10; Bond +5
- **可愛いの真の力！** — Top: Stamina +15; Skill Pts +10; Soaring Stride hint +1; Afterimage hint +1; Bond +5 || Bottom: Energy +15; Stamina +20; Skill Pts +15; Bond +5
- **超セレブなウマ娘との出会い！？** — : Power +10; Bond +5
- **ドキドキ☆無人島サバイバル！** — Top: Power +10; Bond +5 || Bottom: Energy +10; Bond +5
- **激闘！ガチココナッツ！** — : Power +15; Full of Vigor hint +1; Bond +5
- **“木漏れ日”をまとって** — Top: Energy +10; Motivation +1; 5s +3; Bond +10 || Bottom: Guts +20; Skill Pts +15; Bond +5
- **Over 17 Lights** — Top: Energy +10; Peerless hint +1; 5s +5; Bond +5 || Bottom: Stamina +35; Guts +15; Bond +5
- **新しい旅へ** — Top: Energy +10; 5s +7; Never Give Up hint +2; Curiosity hint +2; Bond +5; 5s +3; Never Give Up hint +1; Curiosity hint +1; Bond +5 || Bottom: Energy +10; Stamina +15; Guts +20; Never Give Up hint +2; Freewheeling hint +2; Bond +5; Stamina +5; Guts +10; Never Give Up hint +1; Freewheeling hint +1; Bond +5
- **孤高の麗人** — : Energy +10; Motivation +1; Speed +10; Bond +10
- **孤高の休日** — Top: Energy +10; Speed +20; Bond +5 || Bottom: Speed +15; Unrestrained Passion hint +1; Bond +5
- **孤高の証明** — : Speed +25; Natural Talent hint +1; Brains and Beauty hint +1; Bond +5
- **取材①：突撃、そして** — Top: Wit +10; Bond +5 || Bottom: Energy +15; Bond +10
- **取材②：観察、または** — Top: Wit +10; Bond +5 || Bottom: Skill Pts +10; Bond +5
- **取材③：密着、からの** — : Wit +15; Killer Tunes hint +1; Bond +5
- **曲がらぬ刃は、諸刃の剣** — : Speed +30; Bond +15; Speed +20; Bond +5
- **ワクワク！ニャンコフィーバー☆** — : Speed +25; Bond +5
- **速い＆真っ直ぐは世界を救う！** — : Speed +25; In High Spirits hint +1; Foregone Conclusion hint +1; Bond +5
- **忠誠はいまだ眠らず** — : Energy +10; Wit +15; Bond +10
- **忠誠の足跡を辿って** — Top: Wit +15; Leap Forward hint +1; Bond +5 || Bottom: Energy +15; Give Chase hint +1; Bond +5 || Option 3: Energy +10; Motivation +1; Wit +15; Bond +5
- **忠誠は己が道に** — Top: Wit +20; Moonlit Flash hint +1; Lightning Surge hint +1; Bond +5 || Bottom: Speed +10; Wit +10; Moonlit Flash hint +1; Swift Decision hint +1; Bond +5
- **平和主義者たちの仁義なき戦い** — Top: Energy +5; Speed +5; Bond +5 || Bottom: Skill Pts +10; Bond +5
- **晴れ。時々しょんぼりのんびり** — Top: Speed +10; Bond +5 || Bottom: Energy +10; Bond +5
- **今日も明日も一緒にゆっくり** — : Speed +15; Come What May hint +1; Bond +5
- **紅玉の誓約** — : Motivation +2; Power +25; Guts +40; Radiant Treasure hint +2; Bond +15
- **魔法使いの秘密** — : Motivation +2; Speed +15; Guts +50; Steadfast Spirit hint +2; Bond +15
- **美しき憧憬** — : Energy +10; Motivation +1; Speed +20; Bond +15
- **美しきトライ** — Top: Speed +15; Preliminary Preparation hint +1; Bond +5 || Bottom: Energy +10; Speed +20; Bond +5
- **美しき結実** — Top: Speed +25; A Journey in a Step hint +1; Heat Haze hint +1; Bond +5 || Bottom: Racing Spirit: Speed hint +5; Eyes on the Goal hint +5; Glittering Star hint +5; Bond +5
- **みんなのほうがアガるくね？** — : Energy +5; Power +5; Bond +5
- **だってダチじゃん** — Top: Power +10; Bond +5 || Bottom: Energy +5; Power +5; Bond +5
- **ちょっとやる気でてきたかも** — : Power +15; Dauntless hint +1; Bond +5
- **幸せの定義** — Top: Energy +10; Stamina +10; Bond +10 || Bottom: Stamina +15; Skill Pts +10; Bond +5
- **ただ、幸あれと** — Top: Energy +10; Stamina +10; Bond +10 || Bottom: Motivation +1; Stamina +20; Bond +5
- **奏で合う幸福** — : Stamina +25; Swinging Maestro hint +1; Blooming hint +1; Bond +5
- **手のかかる子ほどなんとやら** — : Energy +10; Motivation +1; Speed +15; Bond +10
- **孝行はしたい時分に** — Top: Speed +25; Power +10; Peerless hint +1; Bond +5 || Bottom: Energy +15; Skill Pts +20; Dynamic Motion hint +1; Bond +5
- **まったり孝行日和** — Top: Energy +15; Speed +20; Surging Spirit hint +2; Forthright hint +1; Bond +5 || Bottom: Energy +5; Speed +15; Stamina +15; Surging Spirit hint +2; To the Stage of Dreams hint +1; Bond +5
- **火種：静かにくすぶる** — : Energy +10; Power +10; Bond +5
- **発火：熱を帯びて** — Top: Energy +10; Power +5; Prudent Positioning hint +1; Bond +5 || Bottom: Power +30; Bond +5
- **火炎：夢焦がれ** — : Power +25; Taking the Lead hint +1; Preeminent hint +1; Bond +5
- **決めろ頂点！王様対決** — Top: Energy +15; Stamina +15; Bond +5 || Bottom: Stamina +10; Power +20; Bond +5 || Option 3: Energy +5; Bond +5; 5s +1; Bond +5; 5s +3; Energy +10; Bond +5
- **虚像をぶち壊せ** — Top: Seize the Chance hint +1; Stamina +15; Bond +5 || Bottom: Stamina +10; Power +20; Bond +5 || Option 3: Motivation +1; 5s +10; Bond +5; 5s +1; Bond +5
- **黄金二人旅** — : Stamina +25; Encroaching Shadow hint +1; Clear Mind hint +1; Bond +5
- **王とおまわりさん** — : Energy +15; Stamina +15; Bond +10
- **マメちん堕落計画！** — Top: Steady Effort hint +1; Stamina +15; Bond +10 || Bottom: Motivation +1; Energy +10; Stamina +15; Bond +5
- **いかなる時も、矜持は揺るがず** — : Motivation +1; Stamina +10; Skill Pts +10; Headliner hint +1; Laser-Focused hint +1; Bond +5
- **威を放つ背** — : Stamina +5; Bond +5
- **遍くは、王の掌中に** — Top: Motivation +1; Energy +10; Bond +5 || Bottom: Stamina +15; Bond +5
- **威光、我が身を照らし給う** — Top: Stamina +15; Go-Home Specialist hint +1; Bond +5 || Bottom: Stamina +20; Skill Pts +10; Bond +5
- **藁が導く縁** — Top: Stamina +20; Bond +10 || Bottom: Motivation +1; Stamina +10; Power +10; Bond +5
- **粋の魅せ方、魂で語れ** — Top: Stamina +15; Hurry Up! hint +1; Bond +10 || Bottom: Energy +10; Stamina +10; Power +10; Bond +10
- **熱き涙の理由** — : Motivation +1; Energy +10; Stamina +10; Claw Forward hint +1; Thorough Preparation hint +1; Bond +5
- **心を飾るは** — Top: Motivation +1; Energy +10; Speed +20; Bond ++5 || Bottom: Speed +15; Skill Pts +15; Bond ++10
- **そのアイシャドウは繋がって** — Top: Motivation +1; Energy +15; Speed +10; Dream-Fulfilling Challenge hint +2; Bond +5 || Bottom: Speed +20; Skill Pts +10; Believe in Yourself hint +2; Bond +5 || Option 3: Speed +10; Power +10; Skill Pts +10; Preliminary Preparation hint +2; Bond +5
- **そのメイクは誰がために** — Top: Speed +25; Skill Pts +10; Check hint +2; 10000 Days of Practice hint +1; Bond +5 || Bottom: Energy +10; Motivation +1; Speed +20; 10000 Days of Practice hint +2; Crowning Beauty hint +2; Bond +5
- **扉は開かれた** — : Energy +10; Power +20; Bond +10
- **ロイヤル推し活ライフ** — Top: Power +20; Skill Pts +15; An Honest Step hint +1; Bond +5 || Bottom: Motivation +1; Energy +15; Power +30; Bond +5
- **Look at me** — Top: Energy +20; Power +5; Skill Pts +10; Send It Flying! hint +1; Smooth Sailing hint +1; Bond +5 || Bottom: With Feelings Aboard hint +5; Racing Spirit: Stamina hint +5; Sun's Blessing hint +5; Bond +5
- **意志あるところに道は開ける** — Top: Energy +10; Bond +5 || Bottom: Guts +10; Bond +5
- **夢を追うということ** — Top: Energy +5; Guts +5; Bond +5 || Bottom: Skill Pts +10; Bond +5
- **夢はどこまでも膨らんで** — : Motivation +1; Guts +10; Valiant Flash hint +1; Bond +5
- **学びは実践で** — : Motivation +1; Guts +10; Skill Pts +10; Bond +5
- **学ぶは、一流の息抜き！** — Top: Motivation +1; Energy +10; Skill Pts +15; Bond +5 || Bottom: Guts +15; Pushing Through! hint +1; Bond +5
- **学びを繋げて** — : Guts +25; Rampaging Passion hint +1; Determination Brings Success hint +1; Bond +5
- **吉日・良縁ハグハグ！** — : Motivation +2; Speed +40; Stamina +25; Gordian Cut hint +2; Bond +15
- **Present “CHOI”** — Top: Motivation +1; Power +15; Bond +10 || Bottom: Power +5; Skill Pts +15; Bond +10 || Option 3: Energy +15; Bond +20
- **For “シグナル”100％** — Top: Energy +5; Motivation +1; Power +20; Bond +5 || Bottom: Skill Pts +15; Forward Step by Step hint +1; Bond +5
- **You Are “クルーメイト”** — : Power +35; Luminescence hint +1; Sharp-Witted Composure hint +2; Bond +5
- **瞳に映るはあの子の影** — : Wit +15; Bond +5; Wit +5; Bond +5
- **幸せ、想い、半分** — Top: Wit +10; Bond +5 || Bottom: Energy +10; Bond +5
- **いつかあなたを置いていく** — : Wit +15; Bond +5; Gale Flash hint +1
- **Young & Unstoppable** — Top: Motivation +1; Energy +20; Wit +10; Bond +5 || Bottom: Motivation +1; Wit +5; Vitality hint +1; Bond +5
- **Only Thing That Matters** — Top: Motivation +1; Energy +25; Wit +20; Bond +5 || Bottom: Wit +35; Skill Pts +10; Bond +5
- **Dreams are Forever** — Top: Backup Planning hint +5; Approach hint +5; Call & Response hint +2; Innovation hint +2; Bond +5; Backup Planning hint +1; Approach hint +1; Call & Response hint +1; Innovation hint +1; Bond +5 || Bottom: Energy +10; Speed +10; Wit +25; Tail Nine hint +2; Uncharted Heights hint +2; Bond +5; Speed +5; Wit +10; Tail Nine hint +1; Uncharted Heights hint +1; Bond +5
- **天使の導き** — Top: Speed +10; Bond +5 || Bottom: Energy +10; Bond +5
- **導きはグルグル回ル** — Top: Energy +5; Speed +5; Bond +5 || Bottom: Skill Pts +10; Bond +5
- **繋がりは輪になって** — Top: Speed +15; Pathfinder hint +1; Bond +5 || Bottom: Motivation +1; Speed +20; Bond +5
- **集まる『関心』** — Top: Speed +15; Skill Pts +10; Bond +5 || Bottom: Energy +15; Motivation +1; Bond +10
- **募る『不安』** — Top: Speed +30; Bond +5 || Bottom: Skill Pts +15; Intrigued hint +1; Bond +5 || Option 3: Energy +10; Speed +10; Power +10; Bond +5
- **重なる『愛』** — : Energy +5; Motivation +1; Speed +15; Sum of Small Efforts hint +1; Dancer in the Dirt hint +1; Bond +5
- **運命を乗りこなして** — : Motivation +1; Power +5; Guts +10; Bond +5
- **伝え、繋いで** — Top: Bond +5; Motivation +1; Power +10; Guts +5; Skill Pts +10 || Bottom: Bond +5; Energy +10; Guts +5; Boiling Emotions hint +1 || Option 3: Bond +5; Energy +5; Guts +10; Foothold hint +1
- **シンデレラの行く末** — : Power +5; Guts +20; Killer Instict hint +1; Soul Ablaze hint +1; Bond +5
- **どんな言葉も『プラス』に変えて** — : Motivation +1; Guts +15; Bond +5
- **もっとも輝く『魅力』** — Top: Bond +5; Motivation +1; Guts +15; Skill Pts +10 || Bottom: Bond +5; Energy +10; Guts +5; No Looking Back hint +1 || Option 3: Bond +5; Energy +5; Guts +10; Unshakeable Faith hint +1
- **積み重ねられた『今』** — : Guts +25; Superb Gait hint +1; Pure Perfection hint +1; Bond +5
- **紅藍の調和** — : Power +10; Bond +5
- **ブーケの拳** — Top: Power +10; Bond +5 || Bottom: Skill Pts +10; Bond +5
- **素敵な花束を** — : Power +10; Skill Pts +10; Bravery Slash hint +1; Bond +5
- **いっぱい、いっぱいですね？** — Top: Guts +10; Skill Pts +20; Bond +10 || Bottom: Energy +10; Guts +20; Bond +10
- **ターちゃんマーちゃん、行くのです！** — Top: Energy +20; Motivation +1; Guts +10; Skill Pts +15; Bond +5 || Bottom: Motivation +1; Speed +30; Dodging Danger hint +1; Bond +5 || Option 3: Motivation +1; Guts +30; Sprinting Gear hint +1; Bond +5
- **この香りが残りますように** — Top: Guts +35; Masterful Steering hint +2; Overwhelm hint +1; Bond +5 || Bottom: On the Offensive hint +5; Sea's Blessing hint +5; Forever Healthy hint +5; Bond +5
- **おお！汝、壁となれ。** — : Motivation +1; Power +15; Skill Pts +15; Bond +5
- **おお！汝目覚めよ！** — Top: Energy +10; Power +25; Forward Step by Step hint +1; Bond +5 || Bottom: Energy +10; Power +20; Skill Pts +20; Bond +5
- **逃げぬ者、戦う者。すなわち汝。** — : Power +30; Skill Pts +10; Keep Going! hint +1; Mighty Warrior hint +2; Bond +5
- **最強チーム結成？** — Top: Motivation +1; Speed +25; Bond +10 || Bottom: Energy +10; Motivation +1; Skill Pts +15; Bond +10
- **心のカギは** — Top: Speed +35; Running is Winning! hint +1; Bond +5 || Bottom: Speed +20; Skill Pts +30; Bond +5
- **仲間というロマン** — Top: Motivation +1; Speed +30; Concentration hint +1; Top Runner hint +2; Bond +5 || Bottom: Motivation +1; Speed +20; Stamina +10; Concentration hint +1; Cloud-Riding Dragon hint +2; Bond +5 || Option 3: Motivation +1; Speed +15; Stamina +15; Top Runner hint +2; Cloud-Riding Dragon hint +1; Bond +5
- **常識知らずのサイエンティスト** — : Guts +15; Bond +5
- **サイエンティストが生まれた日** — : Motivation +1; Bond +5
- **サイエンティストは加速する** — : Guts +10; Skill Pts +10; Speed Star hint +1; Bond +5
- **どすこいカード列伝！** — : Motivation +1; Speed +20; Stamina +30; Power +10; Wit +5; Proof of Strength hint +2; Persistence Is Power hint +2; Bond +15
- **最強≒ミューズ** — : Motivation +1; Power +10; Skill Pts +10; Bond +10
- **勝利へのマイルストーン** — Top: Energy +5; Power +15; Skill Pts +10; Bond +5 || Bottom: Power +10; Skill Pts +5; High Pitch hint +1; Bond +5
- **最強のミューズへ** — : Motivation +1; Power +20; Carefree Stride hint +1; Bursting with Energy hint +2; Bond +5
- **この式典で、祝福を** — Top: Motivation +1; Speed +15; Skill Pts +10; Bond +5 || Bottom: Energy +10; Skill Pts +15; Bond +10
- **まず、知るより始めよう** — Top: Motivation +1; Speed +15; Skill Pts +10; Bond +5 || Bottom: Energy +15; Skill Pts +15; Bond +5 || Option 3: Speed +15; Scramble hint +1; Bond +5
- **そして、未来を誓う** — Top: Motivation +1; Speed +5; Skill Pts +10; Chain Reaction hint +1; With All My Might hint +1; Bond +5 || Bottom: Motivation +1; Stamina +10; Skill Pts +5; With All My Might hint +1; Dazzling Brilliance hint +1; Bond +5
- **仲良きことは美しいぞー！** — Top: Energy +15; Bond +5 || Bottom: Stamina +15; Bond +5
- **話そう、話そう、ふたりのこと** — Top: Energy +10; Motivation +1; Bond +5 || Bottom: Stamina +15; Bond +5
- **違う手と手を、繋ぐんだ！** — : Stamina +15; Hot Pursuit hint +1; Bond +5
- **何度転んでしまっても** — : Energy +10; Motivation +1; Stamina +15; Bond +5
- **美味しい楽しいファンサービス** — Top: Stamina +20; Guts +10; Skill Pts +5; Uma Stan hint +1; Bond +5 || Bottom: Stamina +20; Skill Pts +30; Bond +5
- **覇王と共に歩む道** — Top: Motivation +1; Stamina +20; Guts +5; Skill Pts +5; Professor of Curvature hint +2; Pathfinder hint +1; Bond +5 || Bottom: Motivation +1; Stamina +20; Skill Pts +10; Pathfinder hint +1; Dawnlight hint +2; Bond +5 || Option 3: Motivation +1; Speed +5; Stamina +20; Skill Pts +5; Pathfinder hint +1; Carefree Ease hint +2; Bond +5
- **【C】カルチャーギャップ** — : Energy +10; Wit +15; Bond +15
- **【C+】こだわりリレイション** — Top: Motivation +1; Wit +10; Simmering Heat hint +1; Bond +5 || Bottom: Motivation +1; Wit +15; Skill Pts +10; Bond +5
- **【??】可変的レアリティ** — : Energy +5; Wit +10; Skill Pts +10; Breach hint +1; Latent Fighting Spirit hint +2; Bond +5
- **挑戦！不敗のヌシ** — : Motivation +1; Stamina +20; Bond +10
- **これがあたしの漫画道** — Top: Energy +10; Stamina +20; Bond +5 || Bottom: Energy +10; Skill Pts +5; Firm Resolve hint +1; Bond +5
- **炎のコンテスト** — Top: Stamina +20; One Sky, One Goal hint +2; Race Maker hint +1; Bond +5 || Bottom: Stamina +10; Skill Pts +10; Send It! ☆ hint +2; Race Maker hint +1; Bond +5
- **衝動のイントロダクション** — Top: Energy +15; Motivation +1; Guts +10; Bond +5 || Bottom: Energy +20; Guts +5; Bond +10
- **そよ風と烈風のセッション** — Top: Energy +10; Guts +10; Skill Pts +10; Bond +5 || Bottom: Motivation +1; Guts +10; Switch Over Pro hint +1; Bond +5
- **鳴り響け！エモーション** — Top: Energy +5; Guts +15; One and Only hint +1; Two Birds, One Stone hint +1; Bond +5 || Bottom: Energy +5; Guts +5; Skill Pts +10; Counterclockwise Demon hint +1; One and Only hint +1; Bond +5
- **アイペース、マイペース♪** — : Energy +10; Wit +5; Bond +5
- **カラダおもおも、ぴえん丸** — Top: Energy +15; Bond +5 || Bottom: Wit +15; Bond +5
- **街は輝く夢を見る** — : Energy +5; Wit +5; Determined Descent hint +1; Bond +5
- **いつもの歓迎会** — : Wit +15; Bond +5
- **いつものみんなと** — Top: Wit +15; Bond +5 || Bottom: Energy +10; Motivation +1; Bond +5
- **そして、いつもへ** — : Wit +15; Elated hint +1; Bond +5
- **淑女、粛々と読書中** — Top: Energy +20; Motivation +1; Speed +5; Bond +10 || Bottom: Motivation +1; Skill Pts +25; Bond +10
- **運命の暴走散歩道** — Top: Motivation +1; Skill Pts +25; With Feelings Aboard hint +1; Bond +5 || Bottom: Energy +15; Motivation +1; 5s +6; Bond +5
- **『運命』のライバル** — Top: Energy +15; Motivation +1; Splendid Stride hint +5; Proof of Talent hint +2; Refined Elegance hint +2; Bond +5; Energy +10; Motivation +1; Splendid Stride hint +1; Proof of Talent hint +1; Refined Elegance hint +1; Bond +5 || Bottom: Energy +15; Motivation +1; Stamina +15; Skill Pts +10; Proof of Talent hint +2; Purehearted hint +2; Bond +5; Energy +10; Motivation +1; Proof of Talent hint +1; Purehearted hint +1; Bond +5 || Option 3: Energy +15; Motivation +1; One Brave Step hint +5; Proof of Talent hint +2; Showdown hint +2; Bond +5; Energy +10; Motivation +1; One Brave Step hint +1; Proof of Talent hint +1; Showdown hint +1; Bond +5
- **『気分』熱意に触れて** — Top: Motivation +1; Speed +25; Bond +10 || Bottom: Energy +5; Motivation +1; Skill Pts +25; Bond +5
- **『気分』キミの中に** — Top: Energy +10; Power +20; Capture hint +2; Bond +5 || Bottom: Energy +10; Speed +15; Stamina +10; Immovable Spirit hint +1; Bond +5 || Option 3: Energy +10; Speed +10; Power +10; Skill Pts +20; Bond +5
- **『気分』思うままに** — Top: Energy +5; Motivation +1; Power +25; Daring Strike hint +1; Decisive Moment hint +2; Bond +5 || Bottom: Energy +5; Motivation +1; Speed +10; Power +15; Daring Strike hint +1; Reign hint +2; Bond +5 || Option 3: Energy +5; Motivation +1; Stamina +10; Power +15; Daring Strike hint +2; Clean Sweep hint +1; Bond +5
- **集え、最強？の猛者たち** — Top: Stamina +15; Bond +5 || Bottom: Energy +15; Bond +5
- **カードは配られた** — Top: Motivation +1; Stamina +10; Bond +5 || Bottom: Energy +15; Bond +5
- **最強のチーム** — : Energy +5; Stamina +10; Come What May hint +1; Bond +5
- **トレセン学園プリン失踪事件** — : Energy +10; Motivation +1; Power +15; Bond +5
- **名探偵の誕生** — Top: Power +15; Comeback hint +1; Bond +5 || Bottom: Power +20; Skill Pts +10; Bond +5
- **名探偵の流儀** — : Power +15; Skill Pts +10; Trending in the Charts! hint +2; Blast a Hole Through! hint +1; Bond +5
- **翔ろ！小さな最強ストライカー** — Top: Motivation +1; Guts +25; Bond +5 || Bottom: Energy +15; Guts +15; Bond +5
- **緊急指令：闇取引を阻止せよ** — Top: Power +5; Guts +10; Bouncy Step hint +1; Bond +5 || Bottom: Energy +15; Guts +15; Bond +5
- **心に愛と使命を、街には平和を** — Top: Power +10; Guts +15; Unyielding Tenacity hint +1; Resolute Perseverance hint +1; Bond +5 || Bottom: Guts +25; Fall Frenzy hint +1; Resolute Perseverance hint +1; Bond +5
- **挑戦はいつだってビッグに！** — : Guts +15; Bond +5
- **孤狼とビッグなウマ娘** — Top: Motivation +1; Skill Pts +10; Bond +5 || Bottom: Guts +15; Bond +5
- **ビッグなハート、ビッグなチャレンジ！** — : Energy +5; Guts +10; Crescent Gale hint +1; Bond +5
- **食は道楽、願いは笑顔** — Top: Energy +15; Motivation +1; Speed +10; Bond +10 || Bottom: Motivation +1; Skill Pts +25; Bond +10
- **あの日、あの時、あのマチタン** — Top: Speed +15; Stamina +10; Skill Pts +10; Crucial Stage hint +1; Bond +5 || Bottom: Energy +10; Speed +10; Skill Pts +30; Bond +5
- **小さな成長譚** — : Energy +10; Motivation +1; Speed +10; Power +10; Rampaging Passion hint +1; A Rousing Shout hint +2; Bond +5
- **見上げた空は眩しくて** — Top: Motivation +1; Guts +10; Bond +5 || Bottom: Energy +10; Guts +5; Bond +5
- **手にした花は煌めいて** — Top: Guts +15; Bond +5 || Bottom: Skill Pts +15; Bond +5
- **届けた幸せは、甘く花開いて** — : Guts +15; Bravery Slash hint +1; Bond +5
- **生徒会副会長の報告書** — Top: Energy +10; Motivation +1; Speed +5; Wit +5; Bond +10 || Bottom: Energy +5; Skill Pts +20; Bond +10
- **生徒会副会長の根源** — Top: Motivation +1; Speed +5; Wit +5; No Worries hint +1; Bond +5 || Bottom: Motivation +1; Skill Pts +25; Bond +5
- **生徒会副会長の“未来”** — : Speed +10; Wit +15; Unstoppable hint +1; Breakaway! hint +2; Bond +5
- **戸惑いのレクチャー** — Top: Energy +15; Wit +10; Bond +10 || Bottom: Energy +10; Motivation +1; Skill Pts +10; Bond +10
- **不器用コミュニケーション** — Top: Wit +15; Slipstream hint +1; Bond +5 || Bottom: Stamina +10; Wit +20; Bond +5
- **ひそやかな温もり** — : Motivation +1; Wit +20; Unshackled Passion hint +2; Unwavering Advance hint +1; Bond +5
- **『かの者、魔界より現れる』** — Top: Power +15; Bond +5 || Bottom: Energy +15; Bond +5
- **『夜の王を討伐せよ！』** — : Motivation +1; Power +10; Bond +5
- **『満月に光りしは、赤い石』** — : Power +15; Moonlight Slash hint +1; Bond +5
- **神様仏様、マヤノ様** — : Energy +20; Motivation +1; Power +5; Bond +10
- **みんなに必要なもの** — Top: Energy +15; Power +5; Skill Pts +15; Bond +5 || Bottom: Energy +15; Skill Pts +5; Ignited Spirit WIT hint +1; Bond +5
- **マヤ、わかっちゃった！** — Top: Energy +15; Power +15; Skill Pts +15; Unprecedented Prodigy hint +2; Quick Thinking hint +2; Bond +5; Energy +10; Skill Pts +5; Unprecedented Prodigy hint +1; Quick Thinking hint +1; Bond +5 || Bottom: Energy +15; Stamina +15; Skill Pts +15; Unprecedented Prodigy hint +2; Exceptional Acumen hint +2; Bond +5; Energy +10; Skill Pts +5; Unprecedented Prodigy hint +1; Exceptional Acumen hint +1; Bond +5 || Option 3: Energy +15; Speed +15; Skill Pts +15; Unprecedented Prodigy hint +2; Advantage hint +2; Bond +5; Energy +10; Skill Pts +5; Unprecedented Prodigy hint +1; Advantage hint +1; Bond +5
- **万策尽きてなお** — : Motivation +2; Stamina +40; Power +20; Guts +10; Straight Heart hint +2; March to Battle hint +2; Bond +15

### Trainee events

#### Special Week [Special Dreamer] (card 100101)
- **How Should I Pose?** — Top: Power +20 || Bottom: Skill Pts +40
- **Wear Your Heart on Your Sleeve** — Top: Stamina +20 || Bottom: Guts +20
- **Today and Tomorrow, Too** — Top: Speed +20 || Bottom: Wit +20

#### Special Week [Hopp'n♪Happy Heart] (card 100102)
- **Swimsuit Power Unlocked!** — Top: Speed +10; Skill Pts +15 || Bottom: Wit +20
- **Best Summer Ever!** — Top: Stamina +10; Power +10 || Bottom: Energy +10; 5s +2
- **To My Dear Mama** — Top: Fighter hint +2 || Bottom: Guts +20

#### Silence Suzuka [Innocent Silence] (card 100201)
- **The Color of the Landscape** — Top: Guts +20 || Bottom: Power +20
- **Hobbies and Talents** — Top: Stamina +20 || Bottom: Speed +10; Wit +10
- **Umadol ☆ Special Class!** — Top: Speed +10; Power +10 || Bottom: Guts +10; Wit +10

#### Tokai Teio [Peak Joy] (card 100301)
- **Good Luck Charm** — Top: Stamina +20 || Bottom: Wit +20
- **Selfish Teio and a Nostalgic View** — Top: Guts +20 || Bottom: Speed +10; Power +10
- **Racewear Like Prez** — Top: Speed +10; Wit +10 || Bottom: Stamina +10; Guts +10

#### Tokai Teio [Beyond the Horizon] (card 100302)
- **Rivals on Paper, Friends in Practice** — Top: Stamina to Spare hint +2 || Bottom: Speed +10; Skill Pts +15
- **The Secret to Teio Tenacity** — Top: Corner Acceleration ○ hint +2 || Bottom: Wit +10; Skill Pts +15
- **I'm Never Giving Up!** — Top: Stamina +15; Guts +5 || Bottom: Power +5; Wit +15

#### Maruzensky [Formula R] (card 100401)
- **Trendsetter** — Top: Speed +10; Wit +10 || Bottom: Power +20
- **Sewing Star** — Top: Guts +20 || Bottom: Stamina +10; Power +10
- **My Favorite Things** — Top: Speed +20 || Bottom: Stamina +10; Guts +10

#### Maruzensky [Hot☆Summer Night] (card 100402)
- **The Maruzen I Admire** — Top: Speed +10; Power +10 || Bottom: Energy +15
- **Welcome to Bubblyland** — Top: Guts +20 || Bottom: Wit +20
- **Maruzensky's Treasure** — Top: Fast-Paced hint +2 || Bottom: Stamina +20

#### Fuji Kiseki [Shooting Star Revue] (card 100501)
- **What a Wonderful Stage!** — Top: Stamina +20 || Bottom: Speed +10; Power +10
- **My Dear Sister** — Top: Power +20 || Bottom: Wit +20
- **A Quiet Moment** — Top: Guts +20 || Bottom: Stamina +20

#### Oguri Cap [Starlight Beat] (card 100601)
- **Pinned Hopes** — Top: Stamina +10; Power +10 || Bottom: Wit +20
- **Oguri the Forest Guide?** — Top: Speed +20 || Bottom: Power +20
- **Better Than a Plushie** — Top: Guts +20 || Bottom: Stamina +20

#### Gold Ship [Red Strife] (card 100701)
- **The Red of the Protagonist!** — Top: Wit +20 || Bottom: Guts +20
- **A Date, Golshi Style** — Top: Stamina +20 || Bottom: Power +20
- **A Sudden Episode from Golshi's Past!** — Top: Stamina +10; Wit +10 || Bottom: Speed +20

#### Vodka [Wild Top Gear] (card 100801)
- **Vintage Style** — Top: Power +20 || Bottom: Stamina +20
- **Makings of a Friend** — Top: Speed +20 || Bottom: Guts +20
- **Hot and Cool** — Top: Speed +20 || Bottom: Speed +10; Power +10

#### Daiwa Scarlet [Peak Blue] (card 100901)
- **The Best Pose** — Top: Stamina +10; Power +10 || Bottom: Wit +20
- **The Weight of Racewear** — Top: Speed +20 || Bottom: Guts +20
- **Looking Good** — Top: Stamina +10; Wit +10 || Bottom: Speed +10; Guts +10

#### Taiki Shuttle [Wild Frontier] (card 101001)
- **Quick Draw Showdown** — Top: Energy +10; Speed +10 || Bottom: Energy +10; Wit +10
- **Must-Win Match** — Top: Wit +20 || Bottom: Stamina +20
- **To the Top!** — Top: Power +10; Guts +10 || Bottom: Speed +10; Wit +10

#### Grass Wonder [Stone-Piercing Blue] (card 101101)
- **Hidden Meaning** — Top: Stamina +10; Guts +10 || Bottom: Power +20
- **Principles** — Top: Speed +20 || Bottom: Stamina +20
- **Hate to Lose** — Top: Wit +20 || Bottom: Stamina +10; Guts +10

#### Grass Wonder [Saintly Jade Cleric] (card 101102)
- **A Warrior's Spirit** — Top: Motivation +1; Power +10 || Bottom: Energy +15
- **Whimsical Encounter** — Top: Guts +10; Wit +10 || Bottom: Stamina +20
- **Everlasting Game** — Top: Sharp Gaze hint +2 || Bottom: Speed +10; Skill Pts +15

#### Hishi Amazon [Azure Amazon] (card 101201)
- **Another Level** — Top: Power +20 || Bottom: Guts +20
- **One-on-One! Gangster! Racewear!** — Top: Power +20 || Bottom: Stamina +20
- **Friend or Rival?** — Top: Power +20 || Bottom: Wit +20

#### Mejiro McQueen [Frontline Elegance] (card 101301)
- **Resolve and Duty** — Top: Speed +10; Wit +10 || Bottom: Power +20
- **Late-Night Fanservice Training** — Top: Guts +20 || Bottom: Speed +20
- **Elegance** — Top: Stamina +10; Power +10 || Bottom: Wit +20

#### Mejiro McQueen [End of the Skies] (card 101302)
- **My Roommate's Concern** — Top: Calm in a Crowd hint +2 || Bottom: Stamina +10; Skill Pts +15
- **My Family Makes a Difficult Decision** — Top: Speed +10; Power +10 || Bottom: Stamina +7; Guts +7; Wit +7
- **My Rival, No Matter the Stage** — Top: Prudent Positioning hint +2 || Bottom: Wit +10; Skill Pts +15

#### El Condor Pasa [El☆Número 1] (card 101401)
- **Determination of the World's Strongest** — Top: Power +20 || Bottom: Stamina +20
- **Cactus Feast** — Top: Speed +10; Stamina +10 || Bottom: Wit +20
- **Song of Courage** — Top: Power +20 || Bottom: Speed +10; Power +10

#### El Condor Pasa [Kukulkan Warrior] (card 101402)
- **Passion-filled Outfit** — Top: Calm in a Crowd hint +2 || Bottom: Speed +7; Power +7; Guts +7
- **Passion! Connection! Guidance!** — Top: Power +20 || Bottom: Motivation +1; Wit +10
- **A Challenge from the Past** — Top: Speed +10; Power +10 || Bottom: Go with the Flow hint +2

#### TM Opera O [O Sole Suo!] (card 101501)
- **Fit for a King** — Top: Wit +20 || Bottom: Power +20
- **For My Admirer** — Top: Stamina +10; Guts +10 || Bottom: Speed +20
- **Strength of Will** — Top: Wit +20 || Bottom: Speed +10; Power +10

#### Narita Brian [Maverick] (card 101601)
- **Strategy** — Top: Speed +20 || Bottom: Power +20
- **Tact** — Top: Stamina +20 || Bottom: Wit +20
- **Flexibility** — Top: Speed +20 || Bottom: Guts +20

#### Symboli Rudolf [Emperor's Path] (card 101701)
- **Midway Reflection** — Top: Speed +20 || Bottom: Power +20
- **The Smiling Emperor's New Clothes** — Top: Wit +20 || Bottom: Guts +20
- **The Distant View from the End of the Road** — Top: Stamina +20 || Bottom: Guts +20

#### Air Groove [Empress Road] (card 101801)
- **Flowers for You** — Top: Wit +20 || Bottom: Speed +20
- **A Beautiful Stress Relief Method?** — Top: Stamina +20 || Bottom: Guts +20
- **Guidepost** — Top: Speed +20 || Bottom: Power +20

#### Air Groove [Quercus Civilis] (card 101802)
- **Who Will Stand Beside Her?** — Top: Go with the Flow hint +2 || Bottom: Guts +10; Wit +10
- **Never-Ending Road** — Top: Up-Tempo hint +2 || Bottom: Power +20
- **The Empress and Mom** — Top: Speed +10; Stamina +10 || Bottom: Stamina +10; Power +10

#### Agnes Digital [Full-Color Fangirling] (card 101901)
- **Teach Us Your Ways, Digital!** — Top: Wit +20 || Bottom: Power +20
- **I "Simp"ly Wanna Help...** — Top: Speed +10; Power +10 || Bottom: Stamina +10; Guts +10
- **Give Freely, for She Is My Oshi!** — Top: Stamina +10; Skill Pts +15 || Bottom: Power +20

#### Seiun Sky [Reeling in the Big One] (card 102001)
- **Sleepy Time Incense** — Top: Wit +20 || Bottom: Stamina +20
- **Tactician vs. King** — Top: Guts +20 || Bottom: Speed +20
- **Who Do You Run For?** — Top: Stamina +20 || Bottom: Power +20

#### Biwa Hayahide [pf. Winning Equation...] (card 102301)
- **To Keep, or Not to Keep?** — Top: Wit +20 || Bottom: Stamina +10; Power +10
- **A Realistic Fairytale** — Top: Power +20 || Bottom: Guts +20
- **Theory, the Greatest Weapon** — Top: Stamina +20; Wit +20 || Bottom: Wit +20

#### Mayano Top Gun [Scramble☆Zone] (card 102401)
- **Maya's Thrilling ☆ Test of Courage** — Top: Power +20 || Bottom: Guts +20
- **Sweet Feelings for You ♪** — Top: Stamina +20 || Bottom: Wit +20
- **Mayano Takes Off ☆** — Top: Speed +20 || Bottom: Stamina +20

#### Mayano Top Gun [Sunlight Bouquet] (card 102402)
- **You're My Sunshine ☆** — Top: Stamina +20 || Bottom: Power +20
- **Meant to Be ♪** — Top: Pace Strategy hint +2 || Bottom: Straightaway Acceleration hint +2
- **With My Whole Heart!** — Top: Stamina +10; Skill Pts +15 || Bottom: Energy +15

#### Mihono Bourbon [MB-19890425] (card 102601)
- **Trail of Light** — Top: Speed +20 || Bottom: Power +20
- **Smiles Are Contagious** — Top: Stamina +20 || Bottom: Guts +20
- **Who to Count On** — Top: Wit +20 || Bottom: Power +20

#### Mejiro Ryan [Down the Line] (card 102701)
- **My Signature Racewear** — Top: Guts +20 || Bottom: Speed +20
- **Heart-Pounding Aquarium** — Top: Power +10; Wit +10 || Bottom: Stamina +10; Wit +10
- **Refreshingly Real** — Top: Stamina +20 || Bottom: Power +20

#### Hishi Akebono [Buono ☆ Alla Moda] (card 102801)
- **Bringing the Buono!** — Top: Speed +20 || Bottom: Guts +20
- **Growing Big and Tall!** — Top: Wit +10; Skill Pts +15 || Bottom: Energy +15
- **Tall and Proud!** — Top: Power +20 || Bottom: Stamina +20

#### Rice Shower [Rosy Dreams] (card 103001)
- **Am I Enough?** — Top: Guts +20 || Bottom: Power +20
- **Sweet & Lively Joy** — Top: Speed +10; Stamina +10 || Bottom: Wit +20
- **I Am Enough** — Top: Guts +10; Wit +10 || Bottom: Stamina +10; Power +10

#### Agnes Tachyon [tach-nology] (card 103201)
- **Expression of Conviction** — Top: Stamina +20 || Bottom: Speed +20
- **Obtain Data!** — Top: Wit +20 || Bottom: Power +20
- **Tachyon the Spoiled Child** — Top: Stamina +10; Guts +10 || Bottom: Wit +20

#### Winning Ticket [Get to Winning!] (card 103501)
- **Full-Power Testing!** — Top: Guts +20 || Bottom: Speed +20
- **Full-Power Fashion!** — Top: Stamina +20 || Bottom: Power +10; Guts +10
- **Full-Power Effort!** — Top: Speed +10; Wit +10 || Bottom: Power +20

#### Eishin Flash [Meisterschaft] (card 103701)
- **Worthy of Wearing Pride** — Top: Power +20 || Bottom: Skill Pts +40
- **Shadows in the Darkness** — Top: Speed +10; Guts +10 || Bottom: Stamina +20
- **Honor at Stake** — Top: Guts +20 || Bottom: Wit +20

#### Curren Chan [Fille Éclair] (card 103801)
- **Which Curren Do You Like?** — Top: Speed +10; Power +10 || Bottom: Stamina +10; Guts +10
- **How Curren Handles Social Media ♪** — Top: Speed +20 || Bottom: Wit +20
- **Curren's Signature Racewear** — Top: Speed +10; Stamina +10 || Bottom: Speed +10; Power +10

#### Gold City [Authentic / 1928] (card 104001)
- **Client's Orders** — Top: Speed +20 || Bottom: Guts +20
- **Children and Adults** — Top: Wit +20 || Bottom: Stamina +10; Guts +10
- **Ideal Image** — Top: Speed +20 || Bottom: Power +20

#### Sakura Bakushin O [Blossom in Learning] (card 104101)
- **Bakushin for Love!** — Top: Stamina +10; Wit +10 || Bottom: Guts +20
- **A Day Without a Class Rep** — Top: Speed +20 || Bottom: Power +20
- **Bakushin in Signature Racewear!** — Top: Power +10; Guts +10 || Bottom: Wit +20

#### Super Creek [Murmuring Stream] (card 104501)
- **A Self-Satisfying Wish** — Top: Power +20 || Bottom: Stamina +20
- **Fill Life with Love** — Top: Speed +10; Stamina +10 || Bottom: Wit +20
- **Patience Is Key** — Top: Guts +20 || Bottom: Stamina +10; Power +10

#### Smart Falcon [LOVE☆4EVER] (card 104601)
- **Polished ☆ Diamond** — Top: Speed +20 || Bottom: Power +10; Guts +10
- **Umadol ☆ Friendship!** — Top: Wit +20 || Bottom: Power +20
- **Energetic ☆ Children** — Top: Speed +20 || Bottom: Stamina +20

#### Narita Taishin [Nevertheless] (card 105001)
- **Strong Just the Way I Am** — Top: Power +20 || Bottom: Speed +20
- **Taishin's SOS** — Top: Speed +10; Wit +10 || Bottom: Stamina +20
- **Anxious Survival** — Top: Power +20 || Bottom: Guts +10; Wit +10

#### Haru Urara [Bestest Prize ♪] (card 105201)
- **The Racewear I Love!** — Top: Speed +20 || Bottom: Power +20
- **Pair Interview!** — Top: Power +20 || Bottom: Stamina +20
- **Tug of War Tournament!** — Top: Guts +20 || Bottom: Speed +20

#### Matikanefukukitaru [Rising☆Fortune] (card 105601)
- **Room of the Chosen Ones** — Top: Guts +20 || Bottom: Speed +20
- **Better Fortune! Lucky Telephone** — Top: Stamina +10; Wit +10 || Bottom: Power +20
- **Under the Meteor Shower** — Top: Speed +10; Power +10 || Bottom: Stamina +10; Guts +10

#### Matikanefukukitaru [Lucky Tidings] (card 105602)
- **I'll Protect You!** — Top: Stamina +20 || Bottom: Lucky Seven hint +2
- **Now or Never! Sacred Sites** — Top: Stamina +10; Power +10 || Bottom: Wit +20
- **When Fukukitaru Comes, Fortune Follows** — Top: Speed +20 || Bottom: Speed +7; Stamina +7; Power +7

#### Meisho Doto [Turbulent Blue] (card 105801)
- **Fierce Fight! A Spicy Match** — Top: Stamina +20 || Bottom: Speed +20
- **A Little Bag of Help** — Top: Wit +10; Skill Pts +15 || Bottom: Power +20
- **Uma Umya Umyam Myam?** — Top: Power +10; Wit +10 || Bottom: Guts +20

#### Nice Nature [Poinsettia Ribbon] (card 106001)
- **Nature and Her Tired Trainer** — Top: Power +20 || Bottom: Stamina +20
- **Bittersweet Sparkle** — Top: Power +20 || Bottom: Speed +20
- **Festive Colors** — Top: Guts +20 || Bottom: Stamina +20

#### King Halo [King of Emeralds] (card 106101)
- **The Outfit That Suits Me Most** — Top: Speed +10; Guts +10 || Bottom: Power +20
- **Running Isn't Everything** — Top: Stamina +20 || Bottom: Speed +10; Power +10
- **Manners Are Common Sense** — Top: Guts +20 || Bottom: Stamina +10; Wit +10

#### Rice Shower [Vampire Makeover!] (card 103002)
- **A Treat from Rice!** — Top: Deep Breaths hint +2 || Bottom: Stamina +20
- **Rice's Guide to Vampire Eradication** — Top: Energy +15 || Bottom: Speed +10; Power +10
- **A Trick from Rice!** — Top: Wit +20 || Bottom: Frenzied Pace Chasers hint +2

#### Super Creek [Chiffon-Wrapped Mummy] (card 104502)
- **Search or Story Time** — Top: Wit +20 || Bottom: Studious hint +2
- **Spook or Fluke** — Top: Stamina +10; Skill Pts +15 || Bottom: Power +20
- **Curse or Comfort** — Top: Steadfast hint +2 || Bottom: Speed +20

#### Kawakami Princess [Princess of Pink] (card 103901)
- **Dress of Determination** — Top: Speed +20 || Bottom: Guts +20
- **Settle It with Princess Power!** — Top: Stamina +10; Power +10 || Bottom: Wit +10; Skill Pts +15
- **To Someday Be a First-Rate Princess** — Top: Power +20 || Bottom: Stamina +10; Wit +10

#### Manhattan Cafe [Creeping Shadow] (card 102501)
- **At Long Last...** — Top: Power +20 || Bottom: Speed +20
- **One with the Shadows** — Top: Wit +20 || Bottom: Speed +10; Guts +10
- **Within a World of Illusion** — Top: Power +20 || Bottom: Guts +20

#### Symboli Rudolf [Archer by Moonlight] (card 101702)
- **The Fire Within** — Top: Speed +10; Power +10 || Bottom: Prepared to Pass hint +2
- **Imparting Wisdom** — Top: Power +20 || Bottom: Pace Chaser Corners ○ hint +2
- **Vivid Memories** — Top: Stamina +10; Guts +10 || Bottom: Skill Pts +40

#### Gold City [Autumn Cosmos] (card 104002)
- **A City Girl's Mood ♪** — Top: Speed +20 || Bottom: Energy +15
- **What's Prettier than Gold?** — Top: Stamina +10; Power +10 || Bottom: 1,500,000 CC hint +2
- **A Quiet Talk Before the Show** — Top: Power +20 || Bottom: Slick Surge hint +2

#### Tosen Jordan [Jokester ☆ Vibes] (card 104801)
- **Let the Glitter Take You** — Top: Guts +20 || Bottom: Speed +20
- **All-You-Can-Sing or Bust!** — Top: Wit +20 || Bottom: Power +20
- **The Taste of Victory!** — Top: Stamina +10; Skill Pts +15 || Bottom: Guts +10; Wit +10

#### Mejiro Dober [Off the Line] (card 105901)
- **Mejiro Colors** — Top: Stamina +20 || Bottom: Power +20
- **The Aromatherapist** — Top: Wit +20 || Bottom: Guts +10; Skill Pts +15
- **Like Mother, Like Daughter** — Top: Speed +20 || Bottom: Power +20

#### Oguri Cap [Ashen Miracle] (card 100602)
- **Dashing through the Snow** — Top: Skill Pts +30 || Bottom: Speed +10; Power +5
- **Everyone's Oguri Cap** — Top: Hydrate hint +2 || Bottom: Power +10; Guts +5
- **A Grown-Up Present** — Top: Energy +20; Motivation +1; Winter Runner ○ hint +2 || Bottom: Speed +10; Wit +20; Winter Runner ○ hint +2

#### Biwa Hayahide [Rouge Caroler] (card 102302)
- **One More Star** — Top: Energy -10; Speed +30; Guts +10; Winter Runner ○ hint +2 || Bottom: Energy +15; Skill Pts +20; Winter Runner ○ hint +2
- **We Need Your Wisdom!** — Top: Speed +15 || Bottom: Stamina +15
- **Here to Help!** — Top: Stamina +5; Skill Pts +15 || Bottom: Pressure hint +2

#### Fine Motion [Noble Seamair] (card 102201)
- **This Shamrock Is My Oath** — Top: Power +20 || Bottom: Speed +20
- **Pampered Like a Princess** — Top: Stamina +10; Guts +10 || Bottom: Wit +20
- **Exciting Movie Night** — Top: Power +10; Guts +10 || Bottom: Wit +10; Skill Pts +15

#### Tamamo Cross [Fast as Lightning] (card 102101)
- **Lightning Heart** — Top: Guts +20 || Bottom: Energy +15
- **We're Havin' a Takoyaki Party!** — Top: Speed +10; Power +10 || Bottom: Guts +10; Wit +10
- **Stylin' My Way** — Top: Speed +20 || Bottom: Power +10; Guts +10

#### TM Opera O [New Year, Same Radiance!] (card 101502)
- **New Year's ☆ Home Performance** — : Speed +7; Stamina +7; Wit +7
- **Sprint! The Lucky Umamusume Race!** — : Speed +10; Skill Pts +40; Prepared to Pass hint +2; Speed +5; Skill Pts +30
- **A New Allure** — Top: Tether hint +1 || Bottom: Power +10

#### Haru Urara [New Year ♪ New Urara!] (card 105202)
- **C'mon, It's a Snowball Fight!** — : Wit +10; Wit +10; Speed +10; Wit +10; Speed +10; Power +10
- **Look! You Can See the Feelings!** — : Power +10; Skill Pts +40; Fighter hint +2; Power +5; Skill Pts +30
- **Wait Up, Little Fishies!** — : Pace Strategy hint +2

#### Sakura Chiyono O [Strength in Full Bloom] (card 106901)
- **Nothing Quite like Everyday Life** — Top: Power +10; Wit +10 || Bottom: Stamina +20
- **Bubble Wrap Your Bubbly Feelings** — Top: Guts +10; Skill Pts +15 || Bottom: Wit +20
- **A Lady to Rival the Cherry Blossom** — Top: Power +20 || Bottom: Speed +20

#### Mihono Bourbon [CODE: ICING] (card 102602)
- **Valentine's Day Mission** — : Early Lead hint +1; Stamina +10; Stamina +10
- **Not Found** — Top: Energy +10; Speed +10; Stamina +15 || Bottom: Energy +10; Speed Eater hint +3
- **Apply** — : Speed +10

#### Eishin Flash [Precise Chocolatier] (card 103702)
- **The Pride of a Patissier** — : Power +10; Homestretch Haste hint +1; Power +10
- **Time Is a Gift** — Top: Energy +10; Speed +15; Wit +10 || Bottom: Energy +10; Murmur hint +3
- **Cookies of Joy** — : Stamina +10

#### Mejiro Ardan [Crystalline] (card 107101)
- **Faith in One Another** — Top: Speed +20 || Bottom: Guts +20
- **Glass Waltz** — Top: Power +10; Guts +10 || Bottom: Wit +20
- **An Afternoon of Memories** — Top: Stamina +20 || Bottom: Wit +20

#### Admire Vega [Starry Nocturne] (card 103301)
- **Hear My Heart** — Top: Power +20 || Bottom: Stamina +20
- **Through Silence** — Top: Wit +20 || Bottom: Speed +20
- **A Single Purpose** — Top: Power +10; Guts +10 || Bottom: Speed +20

#### Matikanetannhauser [Clippety-Tippety-Clop] (card 106201)
- **A Step Beyond Ordinary** — Top: Power +20 || Bottom: Guts +20
- **Machitan the Wedding Officiant** — Top: Wit +20 || Bottom: Stamina +10; Skill Pts +15
- **Menu Makeover** — Top: Stamina +10; Power +10 || Bottom: Guts +10; Wit +10

#### Kitasan Black [Gilded Shrine to Glory] (card 106801)
- **Forget Me Not!** — Top: Stamina +20 || Bottom: Speed +20
- **Rain or Shine** — Top: Speed +10; Wit +10 || Bottom: Power +20
- **A Talent for Cuteness!** — Top: Stamina +10; Wit +10 || Bottom: Guts +20

#### Satono Diamond [Natural Brilliance] (card 106701)
- **A Sturdy Diamond Wrapped in Silk** — Top: Guts +20 || Bottom: Stamina +20
- **The Sweepy 5 ☆ Initiation Test!** — Top: Speed +20 || Bottom: Power +10; Skill Pts +15
- **An Umamusume of the Satono Family** — Top: Wit +20 || Bottom: Stamina +10; Power +10

#### Mejiro Bright [Brunissage Line] (card 107401)
- **The Blues Beneath the Green and White** — Top: Stamina +20 || Bottom: Wit +20
- **Is Miss Bright Afraid of Nothing?** — Top: Guts +10; Skill Pts +15 || Bottom: Speed +20
- **To Put Your Heart at Ease** — Top: Stamina +10; Guts +10 || Bottom: Power +20

#### Fuji Kiseki [Succès Étoilé] (card 100502)
- **The Shape of a Miracle** — Top: Guts +10 || Bottom: Energy +15; Motivation +1; Skill Pts +10
- **A Proffered Hand** — : brp 1; Speed +20; Wit +20; Right-Handed ○ hint +3; brp 2; Right-Handed ○ hint +1
- **The Way I See You** — Top: Wit +10 || Bottom: Unyielding Spirit hint +2

#### Seiun Sky [Soirée des Chatons] (card 102002)
- **Before the Ligne Droite** — Top: Energy +30 || Bottom: Wit +10
- **Memories Adorned with Flowers** — : brp 1; Right-Handed ○ hint +1; brp 2; Stamina +15; Skill Pts +30; Right-Handed ○ hint +3
- **Keep This Secret** — Top: Stamina +15 || Bottom: Fast-Paced hint +2

#### Nishino Flower [Layered Petals] (card 105101)
- **Snapshots of Form and Color** — Top: Speed +20 || Bottom: Energy +10; Wit +10
- **Just Like a Big Sis** — Top: Power +20 || Bottom: Wit +10; Skill Pts +15
- **Small in Stature, Big in Heart** — Top: Stamina +20 || Bottom: Guts +20

#### Yaeno Muteki [Blazed Head, Covered Fists] (card 107201)
- **The Weight of Recognition** — Top: Guts +10; Wit +10 || Bottom: Stamina +10; Power +10
- **Simply Doing What Needs to Be Done** — Top: Speed +20 || Bottom: Wit +20
- **The Ultimate Test of Composure** — Top: Speed +20 || Bottom: Guts +20

#### Nice Nature [Run & Win] (card 106002)
- **Cheers on Video!** — Top: Power +10; Skill Pts +15 || Bottom: Fighter hint +2
- **Cheers at the Game!** — : Motivation +1; Stamina +20; Skill Pts +20; Fearless hint +1; Motivation +2; Stamina +15; Skill Pts +15; Fearless hint +1; Motivation +3; Stamina +10; Skill Pts +10; Fearless hint +1
- **Your Cheers** — : Guts +10

#### King Halo [Cheerleader in Noble White] (card 106102)
- **Encouragement on Demand** — : Motivation +1; Power +20; Skill Pts +20; Pumped hint +1; Motivation +2; Power +15; Skill Pts +15; Pumped hint +1; Motivation +3; Power +10; Skill Pts +10; Pumped hint +1
- **To Be Continued?** — Top: Unyielding Spirit hint +2 || Bottom: Energy +15
- **Urara Returns the Favor** — : Speed +10

#### Ines Fujin [Always Electrifying] (card 103101)
- **Hanging Out with Big Sis!** — Top: Speed +20 || Bottom: Wit +20
- **The Me I Want Them to See** — Top: Stamina +10; Skill Pts +15 || Bottom: Guts +20
- **Part-Time Pro!** — Top: 5s +4 || Bottom: Power +20

#### Mejiro Palmer [Line Breakthrough] (card 106401)
- **A Precious Place** — Top: Speed +20 || Bottom: Wit +20
- **Rain Schmain** — Top: Stamina +20 || Bottom: Power +10; Guts +10
- **Breakaway! Bakushin! Turbo Booost!** — Top: Stamina +20 || Bottom: Wit +20

#### Fine Motion [Titania] (card 102202)
- **A Forest of Fairies?** — : Energy +10; Wit +10; Mile Straightaways ○ hint +3; Energy +5; Mile Straightaways ○ hint +1
- **Can You Solve My Riddle? ♪** — Top: Prepared to Pass hint +2 || Bottom: Power +15
- **Even Though We're Apart** — : Speed +20; Skill Pts +15; Speed +5; Skill Pts +10

#### Curren Chan [Ma Chérie of the New Moon] (card 103802)
- **Where Could Curren Be?** — : Power +5; Sprint Corners ○ hint +1; Power +20; Sprint Corners ○ hint +3
- **Curren in Black** — Top: Speed +15 || Bottom: Disorient hint +2
- **#CuteBakushin** — : Guts +30; Guts +30; Guts +15

#### Inari One [Edomurasaki] (card 103401)
- **The Art of Class** — Top: Stamina +20 || Bottom: Power +20
- **Edo's Pride: Festivals & Fights!** — Top: Speed +20 || Bottom: Power +20
- **The Scent of Rush Grass** — Top: Wit +20 || Bottom: Stamina +10; Guts +10

#### Sweep Tosho [Platanus Witch] (card 104401)
- **By the Power of Magic! (Clang!)** — Top: Power +10; Wit +10 || Bottom: Power +10; Guts +10
- **I Love It!** — Top: Stamina +20 || Bottom: Speed +20
- **Piece of Cake!** — Top: Wit +20 || Bottom: Speed +20

#### Taiki Shuttle [Bubblegum☆Memories] (card 101002)
- **Heart to Heart** — Top: Light as a Feather hint +2 || Bottom: Power +20
- **Beat for Beat** — Top: Skill Pts +20 || Bottom: Wit +20
- **Love and Love** — Top: Speed +10; Shifting Gears hint +2 || Bottom: Wit +30

#### Mejiro Dober [Sapphire Sojourn] (card 105902)
- **Nostalgia, with a Side Of...** — Top: Speed +20 || Bottom: Updrafters hint +2
- **Dressed Up in Emotion** — Top: Guts +20 || Bottom: Energy +20
- **Overlapping Fragrances** — Top: Power +30 || Bottom: Stamina +10; Downhill Speedster hint +2

#### Air Shakur [unsigned] (card 103601)
- **This Is the Proof** — Top: Speed +20 || Bottom: Wit +20
- **This Is Junk Too** — Top: Power +10; Guts +10 || Bottom: Wit +10; Skill Pts +15
- **This Is the Reason** — Top: Energy +15 || Bottom: Speed +10; Wit +10

#### Special Week [Ruler of Japan] (card 100103)
- **The Days Past and the Days to Come** — : Power +5; Power +10; Winter Runner ○ hint +1; Power +15; Winter Runner ○ hint +2
- **The Ruler of the Stage** — : Speed +10; Homestretch Haste hint +2
- **Spe's Impromptu Guided Tour** — Top: Stamina +15 || Bottom: Guts +10; Wit +5

#### Gold Ship [RUN! RUIN! LAUNCHER!] (card 100702)
- **Welcome to Gol-Chateau** — Top: Skill Pts +15 || Bottom: Guts +20
- **The Beach House (Family)** — : Speed +20; All I've Got hint +3; Speed +10; Stamina +20
- **Golshi, Master of Marine Creatures** — Top: Summer Runner ○ hint +2 || Bottom: Power +20

#### Mejiro McQueen [Fair Lady of the Waves] (card 101303)
- **More than a Photo, a Blueprint** — Top: Wit +20 || Bottom: Energy +10
- **You're My Trainer** — : Power +20; Speed +10; Wit +10; Playtime's Over! hint +3; Wit +10
- **I Won't React to Troublemakers!** — Top: Stamina +20 || Bottom: Summer Runner ○ hint +2

#### Bamboo Memory [Iron Ambition] (card 105301)
- **Dreaming Big With My Rivals!** — Top: Power +20 || Bottom: Speed +20
- **Behind the Dream** — Top: Wit +10; Skill Pts +15 || Bottom: Guts +20
- **Vibing?** — Top: Stamina +20 || Bottom: Power +20

#### Copano Rickey [Eightfold☆Fortune] (card 109801)
- **The Signature Racewear That Attracts Happiness ☆** — Top: Power +20 || Bottom: Speed +20
- **Feng Shui Can Catch Ghosts?!** — Top: Speed +20 || Bottom: Stamina +10; Guts +10
- **Happy on TV ☆** — Top: Power +20 || Bottom: Wit +20

#### Smart Falcon [Twilight Triumph] (card 104602)
- **My First Concert** — : Speed +10; Wit +10; Full Tilt hint +3; Speed +5; Full Tilt hint +1
- **One Hot Stage, Coming Right Up!** — Top: Energy +20; Motivation +1 || Bottom: Skill Pts +30
- **The Umadol Road, Far, Far Away** — Top: Stamina +20 || Bottom: Prudent Positioning hint +2

#### Winning Ticket [Dream Deliverer] (card 103502)
- **Tickezo's Delivery Service: The Outset** — Top: Guts +10 || Bottom: Power +10
- **Tickezo's Delivery Service: Academy Antics** — Top: Wit +20 || Bottom: Stamina +20
- **Tickezo's Delivery Service: From the Heart** — : bp2 1; Medium Corners ○ hint +2; Take the Chance hint +2; bp2 2; Long Straightaways ○ hint +2; Passing Pro hint +2; Speed +30; Guts +10

#### Narita Taishin [Difference Engineer] (card 105002)
- **Quest: Help Dismantle the Set!** — Top: Stamina +10 || Bottom: Speed +10
- **Quest: Help the Theater Club!** — Top: Guts +20 || Bottom: Power +10; Wit +10
- **Quest: Help the Boy!** — : bp2 1; Long Corners ○ hint +2; Pressure hint +2; bp2 2; Medium Corners ○ hint +2; Eager hint +2; 5s +3; Skill Pts +25

#### Yukino Bijin [Darl'n Snowflake] (card 102901)
- **No Place Like Home** — Top: Guts +20 || Bottom: Speed +20
- **A Trendy Day Out ♪** — Top: Power +20 || Bottom: Wit +20
- **Mountain Folks Are Tough** — Top: Speed +20 || Bottom: Power +20

#### Seeking the Pearl [Rocket☆Star] (card 104201)
- **Unprecedented Challenge** — Top: Guts +20 || Bottom: Speed +10; Power +10
- **Steadfast Spirit and Prevailing Power** — Top: Wit +20 || Bottom: Power +20
- **A Fantastic Tea Party** — Top: Power +10; Skill Pts +15 || Bottom: Speed +20

#### Agnes Digital [Fanatic♡Jiangshi] (card 101902)
- **Halloween Karaoke Party** — Top: Down in the Dirt ○ hint +2 || Bottom: Power +20
- **The Tragic Tale of the Otaku Jiangshi** — : Power +10; Mile Straightaways ○ hint +1; Power +10; Wit +10; Mile Straightaways ○ hint +3; Power +20; Wit +20; Mile Straightaways ○ hint +3
- **Love Makes You Stronger** — Top: Motivation +1; Guts +15 || Bottom: Stamina +10; Power +10

#### Meisho Doto [Dot-o'-Lantern] (card 105802)
- **A Friendly Halloween Parade** — Top: Speed +10; Power +10 || Bottom: All I've Got hint +2
- **Doto's Party Palace?!** — : Stamina +10; Medium Corners ○ hint +1; Stamina +10; Guts +10; Medium Corners ○ hint +3; Stamina +20; Guts +20; Medium Corners ○ hint +3
- **Friends Cry Together** — Top: Stamina +10; Guts +10 || Bottom: Energy +10; Wit +10

#### Aston Machan [Flare] (card 108701)
- **Wrapped and Remembered** — Top: Power +20 || Bottom: Speed +20
- **Call Me Machan** — Top: Stamina +10; Wit +10 || Bottom: Guts +20
- **Cooking up Memories** — Top: Stamina +20 || Bottom: Power +20

#### Yamanin Zephyr [Fluttertail Spirit] (card 107801)
- **More than a Gentle Breeze** — Top: Guts +20 || Bottom: Power +20
- **Chasing the Ruby Wind** — Top: Wit +20 || Bottom: Speed +20
- **That's Nature** — Top: Wit +20 || Bottom: Guts +20

#### Tamamo Cross [Raging Thunder] (card 102102)
- **A Mighty Mikoshi Procession** — Top: Energy +20; Wit +20 || Bottom: Power +10; Skill Pts +10; Fall Runner ○ hint +2
- **Mystery on the Mountain** — Top: Speed +15 || Bottom: Straight Descent hint +2
- **The Quick-Witted Pretty Priest** — : Stamina +10; Power +10; Guts +10; Stamina +10; Power +10; Stamina +5; Power +5

#### Inari One [Golden Dream] (card 103402)
- **Old Tales, Edo Style!** — Top: Energy +20; Power +20 || Bottom: Speed +10; Stamina +10; Fall Runner ○ hint +2
- **Sweat It Off at the Bathhouse!** — Top: After-School Stroll hint +2 || Bottom: Motivation +1; Speed +10
- **Inari—God of Class!** — : Stamina +10; Power +20; Stamina +5; Power +15; Power +10

#### Nakayama Festa [Desperate Measures] (card 104901)
- **Five-Minute Thrill** — Top: Speed +10; Power +10 || Bottom: Wit +20
- **From Storyland to Reality** — Top: Guts +20 || Bottom: Power +20
- **Rolling the Dice** — Top: Speed +20 || Bottom: Guts +20

#### Wonder Acute [Butterfly Sting] (card 110001)
- **One Such Answer** — Top: Guts +20 || Bottom: Wit +10; Skill Pts +15
- **Slow, Steady, Steadfast** — Top: Stamina +20 || Bottom: Guts +20
- **Built on Experience** — Top: Speed +20 || Bottom: Guts +20

#### Vodka [Fiery Aqua Vitae] (card 100802)
- **Too Soon for Vodka** — Top: Power +20 || Bottom: Speed +20
- **The Holidays Hit You Fast** — : brp 1; Power +20; Guts +10; Corner Recovery ○ hint +2; Power +10; Guts +10; brp 2; Speed +20; Wit +10; Late Surger Corners ○ hint +2; Speed +10; Wit +10
- **What Bein' Cool Means** — Top: Stamina +20 || Bottom: Winter Runner ○ hint +2

#### Daiwa Scarlet [Nuit Étoilée de Scarlet] (card 100902)
- **Planning the Perfect Party** — Top: Speed +20 || Bottom: Wit +20
- **Jingle Bells for Two** — : brp 1; Speed +20; Stamina +10; Corner Recovery ○ hint +2; Speed +10; Stamina +10; brp 2; Wit +20; Guts +10; Front Runner Corners ○ hint +2; Wit +10; Guts +10
- **The Sun Keeps Rising** — Top: Winter Runner ○ hint +2 || Bottom: Power +10; Skill Pts +15

#### Zenno Rob Roy [Heroic Author] (card 104701)
- **Heroes Live Through Their Tales** — Top: Speed +20 || Bottom: Guts +20
- **If Struck by My Blade** — Top: Power +20 || Bottom: Wit +20
- **Hero Qualifications** — Top: Power +10; Guts +10 || Bottom: Stamina +10; Skill Pts +15

#### Narita Brian [Ravenous Wolf] (card 101602)
- **Mochi-vation** — : Stamina +20; Guts +10; Stamina to Spare hint +2; Stamina +20
- **Forever by Your Side** — Top: Speed +20 || Bottom: Power +20
- **Not-So-Lone Wolf** — Top: Energy +15 || Bottom: Feature Act hint +2

#### Satono Diamond [Jade's Prosperity] (card 106702)
- **Year-End Cleaning Detail** — : Stamina +10; Be Still hint +1; Stamina +30; Be Still hint +3
- **Modernizing Traditions** — Top: Power +20 || Bottom: Spring Runner ○ hint +2
- **Bridging the World** — : Power +15

#### Kitasan Black [Crane's Ambition] (card 106802)
- **Our Differences Bring Us Closer** — : Guts +10; Leader's Pride hint +1; Guts +30; Leader's Pride hint +3
- **Praise the Clutch Maiden!** — Top: Medium Straightaways ○ hint +2 || Bottom: Power +20
- **The Clutch Captain Is Number One!** — : Energy +15

#### Hokko Tarumae [Starry Lightship] (card 109901)
- **A Page Out of Tomakomai** — Top: Power +20 || Bottom: Wit +20
- **Priming Prank Reactions!** — Top: Speed +10; Wit +10 || Bottom: Guts +10; Skill Pts +15
- **Fashion Research** — Top: Speed +20 || Bottom: Stamina +20

#### Daitaku Helios [Fun☆Fun☆Party Night] (card 106501)
- **Officially Vibin'!** — Top: Power +20 || Bottom: Guts +20
- **T-Rain ☆ Endless Fever ☆** — Top: Stamina +20 || Bottom: Speed +20
- **Express Yourself!** — Top: Guts +10; Skill Pts +15 || Bottom: Power +10; Wit +10

#### Mejiro Ryan [Marguerite Latte] (card 102702)
- **Cupid's Chocolate** — : Stamina +10; Guts +10; Skill Pts +10; Motivation +2; Stamina +5; Guts +5; Skill Pts +10; Motivation +3; Skill Pts +10
- **White Day Tingles** — : Speed +20; Up-Tempo hint +2; Speed +20
- **Lovestruck Noble Competition** — Top: Power +20 || Bottom: All I've Got hint +2

#### Ines Fujin [Melt Your Heart] (card 103102)
- **The Chocorizzler** — : Speed +20; Skill Pts +10; Motivation +2; Speed +10; Skill Pts +10; Motivation +3; Skill Pts +10
- **Thanks for Dinner** — : Stamina +20; Firm Resolve hint +2; Stamina +20
- **Everyone's Big Sis!** — Top: Triple 7s hint +2 || Bottom: Guts +20
