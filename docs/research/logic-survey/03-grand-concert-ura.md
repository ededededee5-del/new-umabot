# Logic survey 03: Our Grand Concert (Grand Live) and URA Finale

Date: 2026-11-12. Read-only survey of `C:\Users\edede\uma_ref` (untrusted downloads) plus the owner's old bot (`uma_ref\own\umabot`, branch `origin/port/3.3.48-3.3.62`). Nothing was run, built or imported. Paths below are relative to `C:\Users\edede\uma_ref\` unless they start with `own:` (meaning `git show origin/port/3.3.48-3.3.62:<path>` in `own\umabot`).

Labels:
- **FACT**: what the source code or data says, or what a source reports measuring. It is still the source's claim, not something verified by us.
- **OPINION**: my assessment.
- **CONFLICT**: sources disagree.

Scope is scenario logic, constants and data. Coordinates, templates and input code are out of scope and are only mentioned where they explain a decision.

---

## 0. Clone map (who copied whom, for this area)

| Repo | Relationship | GC / URA logic of its own? |
|---|---|---|
| `A\AkiraVD__uma-autoplay` (MIT) | Fork of `samsulpanjul/umamusume-auto-train`, now far apart (README "Credits"). Its song table comes from UMAT's `grand_live_song_lessons.json`. | Yes. GC lessons and URA duel are AkiraVD's own work. |
| `A\samsulpanjul__umamusume-auto-train` (custom licence) | Upstream of AkiraVD, Kisegami/umamusume-auto-train, tychesama, giyuer, shimakazevn, Asinius… | No GC code. URA: a crude Happy Meek workaround only. |
| `A\lhceist41__uma-auto-plus` (GPL-3.0) | "A hands-off distribution of steve1316/uma-android-automation" (README). | Yes. Its GC code (`GrandConcert*.kt`) is a separate implementation from steve's (`GrandLive*.kt`). Its URA duel handler differs too. |
| `A\steve1316__uma-android-automation` (GPL-3.0) | Upstream of lhceist41. | Yes: `GrandLive*.kt` and `UraFinale*.kt`. |
| `A\Kisegami__Uma-Musume-Auto-Train` ("UMAT", no licence) | Own codebase. Grand Live runs through a packet API ("KUC API", `grand_live_api.md`). | Yes, but driven by packet data. |
| `A\Mcqueenkel__MQA` (GPL-3.0) | API/network bot (design doc class C, rejected). | Yes. Its data, mined from master.mdb, is reusable as facts. |
| sweepy family (`SweepTosher`, `loki-cmyk`, `disreconnected`, `KimochiDesu`, `LaughingMuffin`, `Symbioticresonation`) | Clones of each other. | No GC. loki-cmyk has a small URA duel handler. |
| `BrayAlter` / `TomerGamerTV` UAT-Global-Server, Umaplay (`Magody` / `ivanbarreto`), shiokaze family (`Ceilopty`, `cangwulu`…) | Clones within each family. | No GC logic (event data only). |
| `D\mee1080__umasim` (AGPL-3.0) | JP simulator with a Grand Live model and a JP research memo. | Yes (simulator plus a simple AI). |
| `D\hzyhhzy__UmaAi` (MIT) | JP/CN AI. The master branch has no Grand Live scenario (README: UAF is the most complete; project unmaintained). | No. |
| `D\daftuyda__UmaTools` (none), `C\jalbarrang__honse-tracker` (none) | Web planner and memory-reading tracker. | Song cost tables only. |
| `own\umabot` | The owner's old bot. Its GC tables came from umasim (`docs/game_knowledge/reference/umasim/` is an archived copy). | Yes: rules, playbook, simulator, tuned weights. |

---

## 1. Grand Concert: sources

### 1.1 AkiraVD/uma-autoplay (MIT, Steam Global, Linux)

The most complete screen-reading GC implementation found. It has been run in live Global careers, and its comments cite numbered careers and dates.

**Files**
- `A\AkiraVD__uma-autoplay\core\lessons.py` (1384 lines): reading the board, `choose()`, the shop loop, concert turns.
- `A\AkiraVD__uma-autoplay\data\grand_concert_songs.json`: 24 rows (21 buyable songs plus Make Debut and two GIRLS' LEGEND U variants).
- `core\logic.py`: `performance_bonus` (l.437), `filter_by_stat_caps` (l.675, GC exception), `gold_push_action` (l.1360), `career_ending` / `final_stretch_action` (l.1312/1338), `STAT_SOFT_CAP` (l.211).
- `core\state.py:875` `check_performance` (training-screen chips and red "N more" badges).
- `core\events.py:89-141`: the "Closer Together" lyrics event.
- `config.template.json` → `grand_concert` block.
- `docs\screen-map.md` §"Grand Concert scenario" (screen flow).

**Facts: the model of the scenario (`lessons.py` docstring, l.1-26)**
- A Technique is a small immediate gain. A Song gives an immediate bonus plus a bonus "from the next concert on". Every Song learned before a concert fills its Hype gauge. "Three Songs before a concert is a Great Success (+10 to every stat, and the stat caps go up); fewer is +3."
- Buying any card replaces all three cards, and nothing else changes the board.
- Whether a card can be bought is read off the card (gold "Learnable!" ribbon and a bright cost row), never worked out from the point totals.

**Facts: constants (`lessons.py`)**
```python
PATTERNS = {0: [1, 2, 3, 4, 4, 2, 3], 1: [2, 2, 2, 4, 5, 2, 2], 2: [2, 2, 2, 4, 5, 2, 2],
            3: [2, 2, 2, 4, 5, 2, 2], 4: [2, 2, 2, 4, 3, 2, 2]}       # l.213, techniques before each song page
def point_cap(segment): return 200 + 50 * segment                    # l.587
song_plan default [4, 8, 12, 16, 18]   # cumulative incl. Make Debut (l.247-252, config)
def hype_songs_needed(segment): return 2 if segment in (0, 4) else 3   # l.286 (Make Debut / GLU count)
RESERVE_DENT_COST = 2.0      # l.100  weighted-stat points per point of song reserve dented
OVERFLOW_MARGIN = 40         # l.105  spend a type within 40 of its cap
SONG_COST_SLACK = 6          # l.107
PACE_TOLERANCE = 1.0         # l.112
WASTED_TECHNIQUE_FLOOR = 3.0 # l.84
ENERGY_POINTS_PER = 1.5; ENERGY_OVERFLOW_POINTS = 0.05   # l.645/648
WIT_RECOVERY_ALLOWANCE = 10; ENERGY_REACH_MAX_SHORT = 20 # l.670/692
```
- Segments (`segment_of`, l.291): concerts close Junior Late Dec, Classic Late Jun, Classic Late Dec, Senior Late Jun and Senior Late Dec. A purchase on the concert's own turn still counts toward that concert.
- `songs_expected` (l.271): a straight-line pace inside each segment. In Senior H2 the pace is compressed to finish by Late Oct: "The 18-song check is taken at the end of the Senior Early Dec command, and a song bought that turn is too late (career 2)."
- Carry-over (`_record_purchase`, l.221): "A song bought as the segment's first purchase is a page carried over the concert, and counts as the new pattern's first step."
- `reserve()` (l.591): points per type kept for the cheapest remaining songs this segment still needs (at most 2), plus the next segment's first song. Reason given: "Senior songs are Da/Vi heavy, Speed techniques spent the Da, and the 18th song was 17 Da short."
- `technique_value` (l.754): stat × user stat weight, SP × 0.9, hint 2.0 × level. Energy uses `energy_value()` (l.722), the area under a falling line:
  `landed = (1.5 / cap) * (fits * headroom - fits**2 / 2) + (amount - fits) * 0.05`.
- `energy_offer` (l.778): **always buy an Energy technique unless it would spill**, counting the energy a Wit training would hand back. On the concert screen it buys anyway if Hype is still short. Reason given: "every one of the ten rests in the 2026-10-13 career was forced by the energy floor."
- The rules of `choose()` (docstring l.878-896, quoted in summary):
  1. Songs follow the plan of 4/8/12/16/18 in total. Once a segment's target is met, points are **held**, except to stop a cap overflow, for energy, and for the carry-over.
  2. When short of the target, buy the Technique that dents the song reserve least. The dent is priced at `value - dent * 2.0`, not used as a veto.
  3. When behind pace, or in Senior H2, buy the cheapest learnable song (rank decides within 6 points). On pace, buy the best-ranked song.
  4. With all 18 songs in Senior H2, buy techniques by value so their stats land before the Japan Cup and Arima.
  5. On the concert screen with Hype secured, leave the song page to carry over. Exception: a Friendship song still worth having. A page 1-2 techniques away is bought into.
- `spend_all` on the Grand Concert screen and in "Finale" (l.1215): "a song's concert bonus 'won't take effect', but its on-learn stats do". The career-end board is dimmed and cannot buy.
- `blocked_types()` (l.1240): when the whole board is locked techniques, it publishes the types the cheapest card needs, so training favours them.
- `logic.performance_bonus` (l.437): each facility chip naming a type the scheduled song is short of adds `PERFORMANCE_SHORT_POINTS = 0.75`, or `PERFORMANCE_URGENT_POINTS = 4.0` when urgent. The bonus is tapered by the facility's own stat headroom.
- `filter_by_stat_caps` (l.690): a capped facility stays eligible if it is the only one paying an urgent type.
- `gold_push_action` (l.1360): opt-in (`always_buy_gold_skill`). In Senior H2, while short of 18 songs, it takes the safest facility (failure at or below MAX_FAILURE) that pays the most short types, tie-broken by stat order.
- `STAT_SOFT_CAP = 1200; SOFT_CAP_GAIN_MULTIPLIER = 2.0` (l.211-215). Source note: "Measured over 1353 training reads… median 20 below 1200 and 10 at or above it."
- Wit energy (`logic.py` ~l.490, `lessons.py` l.649-671), measured: "0 rainbows +5.1 · 1 rainbow +9.3/+9.8 · 2 rainbows +14.4". So the Wit return is base 5 plus "Wit Friendship Recovery" per max-bond Wit card, and these stack (`WIT_RECOVERY_PER_RAINBOW = 4.75`).
- Energy bar: "the Grand Concert extends the bar, and the 2026-10-13 career ran at 97-104 for eighteen turns" (l.632-636).
- Lyrics event "Closer Together" (`events.py:89`): fixed option `lyrics_option` (default 5). It is detected by name, or by ≥3 lyric skill names among `("full speed","full tilt","concentration","focus","trackblazer","rosy outlook","come what may","all i've got","lane legerdemain")`.
- Default `song_priority` (config): Run for Our Dream!, Grow Up and Shine!, Precious Treasure Box, Fanfare for the Future!, Run n' Run!, Full Speed Ahead!, Here Comes Our Time, Our Blue Bird Days, Seven Colors Scenery, Zero Is Where…, Believe in Miracles!, Go This Way, Sunbeam Cheer, Dream Sky, Present March♪, Sky-Blue Spring, The World's at Our Whim, Hoppity Sunny Days♪, Ring Ring Diary, Hey, Guess What!, Getaway! Fallin' Love. Also `hold_for_top_songs: 2` and `energy_technique_below: 50`.
- Screen flow (`docs\screen-map.md` §Concert turns): a concert is not a turn of its own. The half-year's last turn shows "Concert begins after this turn" and is trained as usual. Then a Concert screen appears (no Back), with Lessons and Concert buttons. The sequence is "Ready to start the concert?" → Start → GREAT SUCCESS → schedule → event. "Make Debut! counts as one of the three; two learned songs filled the gauge."
- `grand_concert_songs.json` `on_learn` holds only coarse labels ("Extra Stat Gain", "Speed"). The exact mastery stat is missing (UMAT's naming).

**Screen data it needs**: the five point totals on the Lessons screen; per card: kind (header hue), title, two effect lines, cost row, Learnable ribbon, Scheduled pill. On the training screen: the per-facility chip type(s) and the red "N more" badges. Also energy and the max energy bar, year/turn text, the Hype gauge (implicit via song counts) and the stat caps.

**Quality signs**: dense live-career evidence in comments, a persisted song count (survives restarts), separate rules for each failure mode it has seen, and tests (`tests/test_lessons*`). Weakness: very stateful module globals.

**Assessment (OPINION)**: This is the best reference for **decision rules** in a screen-reading bot on Global. The energy-technique rules, the reserve, the carry-over and the gold push are directly relevant. The song table's `on_learn` field is too coarse; take mastery data from lhceist41 or MQA instead.

### 1.2 lhceist41/uma-auto-plus (GPL-3.0, Android, Global)

**Files** (`A\lhceist41__uma-auto-plus\android\app\src\main\java\com\steve1316\uma_android_automation\bot\`)
- `GrandConcertPolicy.kt` (768): scorer and spend rules.
- `GrandConcertSongCatalog.kt` (307): song catalog plus the technique-title table.
- `GrandConcertScenario.kt` (226): constants with provenance labels.
- `GrandConcertTraining.kt` (364): point-income model and point context.
- `campaigns\GrandConcert.kt` (1103): spend loop, concert escort, career-end drain.
- `Training.kt:1227` `calculateGrandConcertPointMultiplier`.
- Also `GrandConcertFan*.kt` (fan-goal race deferral), `GrandConcertRaceCalendar.kt` and `HOW_IT_WORKS.md` §12.

**Facts: constants with provenance**
- `GREAT_SUCCESS_SONG_FLOOR = Sourced(3, GLOBAL_CONFIRMED)`, from master `single_mode_live_live_data.great_success_songs = 3` for all five concerts (Policy l.14).
- `CONCERT_TURNS = (24, 36, 48, 60, 72)`, GLOBAL_CONFIRMED from `single_mode_live_live_data.turn` (Scenario l.71).
- `GRAND_CONCERT_SONG_THRESHOLD = 20`, GLOBAL_CONFIRMED (`grand_song_threshold`, a total setlist). `SPECIAL_SONG_TARGET = 18` is marked COMMUNITY_MODEL: "whether that equals 18 learned plus automatic songs is unconfirmed; do not raise this to 20."
- `baseStatCap`: Speed 1600, Guts 1500, Sta/Pow/Wit 1300. These are a floor; sparks raise them (Scenario l.60; Training.kt notes "1641 Speed seen").
- Scenario-link trainees: Light Hello, Agnes Tachyon, Silence Suzuka, Mihono Bourbon, Smart Falcon (JP_CONFIRMED).
- The fifth type is called **Composure** on Global; "Mental" is accepted on input only. Also "an unaffordable lesson is 'scheduled for later'" (HOW_IT_WORKS).
- Raceable turns are 12..72; finale off-turns 73/75/77 are not raceable; finale races are on 74/76/78 (`GrandConcertRaceCalendar.kt`, from `single_mode_turn.race_entry_type`).
- `STATIC_PRIMARY` facility→type (Speed Da, Stamina Pa, Power Vo, Guts Vi, Wit Co) is only a prior: "RANDOM PER TURN and shown by an icon… A fixture showed Guts previewing Dance."

**Facts: scoring (Policy)**
- `MASTERY_WEIGHTS` (l.248), quoted in part: `FREE_ALL 1000, SKILL_POINT_TRAINING_3 190, SKILL_POINT_TRAINING_2 160, SPEED_TRAINING_2 150, WIT_TRAINING_2 145, SPEED_TRAINING_1 115, WIT_TRAINING_1 110, POWER_TRAINING_2 105, IMMEDIATE_SKILL_POINTS 90, IMMEDIATE_SPEED_26 85 … GUTS_TRAINING_1 25`.
- `SCARCITY` (l.279): `DANCE 0.85, PASSION 1.10, VOCAL 1.30, VISUAL 1.00, COMPOSURE 0.85`. Source note: "Vocal is scarce on supply… lowered 1.50 -> 1.30 for a deck running Light Hello".
- Concert-bonus value per post-activation turn (l.452): `FRIENDSHIP_10 → 10.0, FRIENDSHIP_5 → 5.0, SPECIALTY_PRIORITY_5 → 1.5, SUPPORT_CHAIN_1 → 0.5 / 0.3 / 0` (by segment). This is multiplied by `postActivationTurns` (54/42/30/18/6) and, for Friendship, by `rainbowRate` (0.25/0.5/0.8/1.0/1.0). Before the Grand Concert the value is ×0.20; at career complete it is 0.
- Support-chain value comes from a cited JP measurement: "baseline trigger rate at 32.43% +/- 1.87% over 2400 turns and Level 3 at 31.50% +/- 4.45%".
- Song deadline term (l.284-298): +60 while the cycle is under 3 songs, +80 more at ≤4 turns, +80 more at ≤2 turns, +120 before the Grand Concert when the total is under 18.
- `score = mastery + concert + deadline − weightedCost(cost)`.
- Techniques (l.542): energy scores 250 at ≤45% energy, 45 at ≤70%, otherwise 8. SP 60; stat+SP 50; single stat 40→22 by priority, plus 1.5 per point above +5 (capped at +12); two stats 30; hint 5; unknown 15. Cost counts at half weight. At career end the cost weight is 0.02 with a floor of 1.
- `TECH_RESERVE_TOTAL = 70` (l.307): "sized from master.mdb's lesson-cost table (… square_type 4 = songs: median 44, p75 63, max 68)". The reserve is type-aware when the next song's cost vector is known: a technique may not drop a type below what that song needs.
- `PURCHASED_SONG_TARGETS = [3, 4, 4, 3, 3]` (l.312). That is 17 purchased, 18 with Make Debut.
- Spend order (campaign `spendVisit`, l.804): pre-concert hold → `chooseSongFirst` (any affordable song while the cycle is under 3) → `chooseSpend` (best at or above `SPEND_MIN_SCORE = 25`, subject to the reserve) → `chooseGateAdvance` (the cheapest technique when no song is offered and nothing clears; weighted-cost cap 20, or 40 when urgent).
- Pre-concert hold: when 3 songs are secured and the concert is next turn, buy nothing. Reason given: "a revealed song carries across the concert; a purchase would refresh it away".
- Training multiplier (`Training.kt:1227`, constants l.565-581): `1 + min(ceiling, 0.04 * effectivePoints * proximity)`. Effective points are clamped to the deficit and to cap headroom. Proximity is ×1.25 at ≤4 turns and ×1.5 at ≤2. The ceiling is 0.6, or 0.8 when behind the cycle floor near a concert. An unread amount is assumed to be 12. "Every ceiling stays below a real rainbow's 2.0x."
- Point caps are computed, never read from the screen: `200 + 50 * concertsPassed`.
- Song carry-over and "scheduling is inert" are treated as load-bearing distinctions: "a scheduled song is never counted toward a concert's song target" (HOW_IT_WORKS).
- Measured failure: "roughly two of five concerts missing the three-song Great Success condition (one career entered its Grand finale with zero new songs)". That is why the song-first and reserve rules exist.

**Facts: data** (`GrandConcertSongCatalog.kt`): there are 23 entries, with the Global titles, mastery and concert-bonus types and phases (see §4.1). The technique-title table (l.190) covers Energy ("Facial-Slimming Massage" +20, "Relaxing Body Massage" +30, "Full-Body Detox" +40), SP ("Watch an Up-and-Coming / Mid-Career / Top-Tier Idol's Concert" +5/+8/+12), the five single-stat families at 10/16/24 for +5/+8/+12 (Dance Step = Speed, Audience Involvement = Stamina, Vocal Training = Power, Makeup = Guts, Composure Training = Wit), and Group Lesson hints.

**Screen data it needs**: the same Lessons-screen reads as AkiraVD. In addition: the confirmation-dialog title (it must match the intended card exactly before Learn), the per-facility point gains from the Performance panel, the turn number, and energy %.

**Quality signs**: a provenance label on every fact, three-valued affordability (an unknown never collapses to false), verify-before-Learn, a receipt check after each buy, purchase limits, and a live Global run reported ("A+, estimated score 14176"). The header of `GrandConcertPolicy.kt` still says it never acts, while the campaign does buy; that comment is stale.

**Assessment (OPINION)**: This has the best-reasoned **song valuation** (turns of runway × bonus family) and the best **data hygiene**. It is more of a scoring framework than AkiraVD, and less battle-tested on edge cases (energy spill, gold push). Licence: GPL-3.0 means we should take ideas and facts, not the code text, unless the owner accepts GPL.

### 1.3 steve1316/uma-android-automation (GPL-3.0, Android)

**Files**: `A\steve1316__uma-android-automation\android\app\src\main\java\com\steve1316\uma_android_automation\bot\campaigns\GrandLive.kt` (728), `GrandLiveLessons.kt` (794), `GrandLiveTraining.kt` (71).

**Facts**
- Policy (`GrandLiveLessons.kt:779` `chooseLessonPurchase`): "We do not hoard tokens, so any affordable card is worth buying." On concert day (`forceMaxHype`) it buys a Song first until Hype is maxed. Otherwise it takes the best card by a lexicographic order (`bestLesson`, l.728):
  ranked song name → user category rank → hint-tag rank → category magnitude → Technique over Song → stat tie-break → row.
- Default category order (l.345): `TRAINING_EFFECTIVENESS, TRAINING_GAIN, SUPPORT_EVENTS, STAT_GAINS, SKILL_HINTS`. "Energy is deliberately unranked so it stays a last-resort purchase."
- Token hold (`GrandLive.kt:617`): only when Hype is maxed, it is not the finale, and a "sought-after" locked card (a top-2 ranked song or category, `SOUGHT_AFTER_TOP_RANKS = 2`) is on the board.
- Energy overflow guard: it reads the projected "<new> / <cap>" from the Energy card's confirm dialog and skips the card if it would overflow (`parseProjectedEnergy`, l.540).
- `TRAINING_EFFECTIVENESS_STAT_FLOOR = 20`: a raw stat gain of 20 or more appears only on Friendship songs, so it can stand in for an unreadable label.
- `GRAND_LIVE_SONGS` (l.206): the 21 buyable Global titles. Make Debut! and GIRLS' LEGEND U are deliberately absent.
- `GrandLiveTraining.kt`: token gains are read only for logging. "a token-bias-toward-needed-techniques pass is future work."

**Assessment (OPINION)**: Simple and robust, but it does not plan the token economy (no reserve, no song pacing, no carry-over). It is a useful contrast as the "spend-it-now" baseline. The owner's simulator found that spending early beats waiting for concerts (see §1.4), which partly supports steve's stance. **Ideas only.**

### 1.4 Owner's old bot `own\umabot` (branch `origin/port/3.3.48-3.3.62`)

**Files**
- `own:docs/grand_concert_playbook.md`: engineering guidance, 2026-11-05.
- `own:docs/research/grand_live_concert.md` (38 KB): 56 decision rules from videos, numbers table, conflicts and open questions.
- `own:docs/game_knowledge/02_scenarios.md` §Grand Concert and §URA.
- `own:uma_bot/game/knowledge.py` l.490-583: `GC_TOKEN_TYPES`, `GC_SONG_PRIORITY`, `gc_tokens`, `lesson_pick`, `hold_energy_technique`.
- `own:uma_bot/game/decide/home.py` l.33-36: open Lessons every turn.
- `own:uma_bot/sim/grand_concert.py`: GC simulator model.
- `own:docs/simulator_gc.md`: what the simulator can and cannot establish.
- `own:data/rank_weights_grand_concert.json`: tuned scorer weights.
- `own:data/scenarios.json`: master.mdb training tables and caps per scenario.
- `own:docs/research/unity_cup.md` §URA Finale: rules R1-R11.

**Facts: rules and constants**
- `lesson_pick` (knowledge.py l.578): it considers only Learnable cards. **Songs first** ("each one fills the hype gauge and 3 per concert earn Great Success"), ranked by `GC_SONG_PRIORITY`, then by effect tier (friendship > SP > Speed/Wit > Stamina/Guts). Techniques come next, by stat order and size. A technique paid from the scarcest type, or from **Visual** ("which the songs need most and no card in the deck earns"), loses 60 points.
- `ENERGY_LESSON_HOLD = 70`: an Energy technique waits when energy is ≥70 and the next concert is more than 2 turns away.
- `gc_tokens(stat, level, cards, link_cards) = int((S + level) * 1.15 ** cards + 2 * link_cards)` with S = 5 for Wit and 9 otherwise.
- `GC_TOKEN_TYPES`: speed→(dance, visual), stamina→(passion, vocal), power→(vocal, composure), guts→(visual, dance), wit→(composure, passion).
- `GC_SONG_PRIORITY` (all 21, best first): Precious Treasure Box, Fanfare for the Future!, Grow Up and Shine!, Run for Our Dream!, Our Blue Bird Days, Run n' Run!, Full Speed Ahead!, Here Comes Our Time, Dream Sky, Present March, The World's at Our Whim, Sky-Blue Spring, Believe in Miracles!, Zero Is Where…, Sunbeam Cheer, Seven Colors Scenery, Go This Way, Ring Ring Diary, Getaway! Fallin' Love, Hey, Guess What!, Hoppity Sunny Days.
- home.py comment: "points spent as they come compound through mastery and concert bonuses. Waiting for each concert cost about 1,170 rating in the GC simulator (a model, not a live result)".
- `rank_weights_grand_concert.json` (sim-tuned, 2026-11-08/10). Highlights: `stat_weight {speed 1.54, stamina 0.93, power 2.00, guts 0.15, wit 1.49}`, `wit_soft_cap 765`, `bond_weight 6.75`, `bond_cap 82`, `failure_cutoff 7`, `max_race_streak 1`, `race_min_energy 62`, `pre_summer_energy 57`. Validation note: "Maruzensky 1000 careers 11216 -> 14487 (+3271 +- 214)" in the simulator.
- Playbook facts worth keeping:
  - "Hype is progress toward concert success, NOT an independent stat multiplier."
  - "Training +X mastery is added to the final training amount… The activated friendship-song percentage applies once when friendship training occurs, including mastery additions."
  - "Specialty +5 raises the placement weight; do not model it as +5 percentage points."
  - Concert SP: "5 per lesson plus 20 per song, NOT 25 per song plus 5 per all lessons".
  - "Shop progression resets at concerts but the displayed offers persist."
  - The owner's live result: "~1,050 performance points left over" in a Hot Summer Maruzensky career (best 13,142).
- The research file adds:
  - Light Hello rules (rules 25-28): +20 of the lowest type at an uncertain rate; a planning value of 0.40.
  - "Rest and races give no tokens"; "a good run needs zero rests" (rule 17).
  - Energy lessons replace rests only when they enable a double-rainbow (rule 21).
  - Token reserve "keep each type at or above 16-21" (rule 31).
  - "Never hold more than about 100 of one type while another sits at 0" (rule 32).
  - "Do not start a lesson chain right before summer camp" (rule 33).
  - Song pace checkpoints: "16 by early November Senior… 18 by early December Senior… 19 as the safe target" (rule 40).
  - Fan checks 5k / 60k / 70k / 120k (rule 46).
  - Pacing benchmarks: Speed ~500 at end of Junior, 1000 at early Senior, 1200 at Senior summer (rule 52).
- `own:data/scenarios.json` GC record: hard caps 1600/1300/1300/1500/1300, `scenario_stat_bonus_raw {speed 400, stamina 100, power 100, guts 300, wit 100}`. Training table from master.mdb: Wit Lv1 `{speed 2, wit 6, skill_pts 5, energy +5}` … Lv5 `{speed 4, wit 10}`. Speed Lv1 `{speed 8, power 4, skill_pts 4, energy -19}`.
- Simulator (`sim/grand_concert.py`): `PRIMARY_WEIGHTS = (65, 26, 3, 3, 3)`, `HEAD_MULT = (10, 11, 13, 15, 17, 20)`, the same `PROGRESSION` as AkiraVD's PATTERNS, Make Debut at turn 5 (+10 all points, +5 specialty), and the final check at turn 71: `len(learned)+len(free) >= 18 and interval_songs >= 2`.

**Facts: data error found**: the simulator lists "JP: Nige Kiri Fallin Love" at `{"vocal": 21, "visual": 21}`, copied from umasim JP. Global master.mdb (via MQA), AkiraVD, lhceist41, daftuyda and honse-tracker all give **Getaway! Fallin' Love = Dance 21 + Visual 21**.

**Quality signs**: honest limitation notes; simulator results are labelled as not live evidence; video-sourced rules carry source IDs and confidence. The live lesson picker is simple (songs first, cheap filtering) and has no reserve or pacing, which fits the "~1,050 points left over" result.

**Assessment (OPINION)**: The best **knowledge base** (Light Hello, deck, pacing, races, conflicts). The live lesson logic is weaker than AkiraVD's or lhceist's. The tuned weights come from a simulator with known gaps (guests, second-colour rule, token formula), so take them as starting values only.

### 1.5 mee1080/umasim (AGPL-3.0, JP simulator) and its JP memo

**Files** (`D\mee1080__umasim\core\src\commonMain\kotlin\io\github\mee1080\umasim\`): `scenario\live\LiveStore.kt` (526), `LiveCalculator.kt` (98), `LessonProvider.kt` (78), `LiveStatus.kt`, `GrandLiveScenarioEvents.kt`, `simulation2\SimulationStateUpdater.kt:604-716`, `ai\GrandLiveFactorBasedActionSelector.kt` (336). Also `D\mee1080__umasim\data\grand_live_memo.md` (the JP research memo, about 1000 lines).

**Facts: formulas**
- Points per training (`LiveCalculator.kt:60`):
  `(base + trainingLevel) * mult / 10 + 2 * linkCount`, where `base = 5 (Wit) else 9` and `mult = {0:10, 1:11, 2:13, 3:15, 4:17, 5+:20}` by participant count. Link cards count only non-guests. The memo adds: "理事長、編成外ライハ含まず" (the director and a non-deck Light Hello do not count).
- First token type (`LiveStore.kt:22`): 65% primary, 26% secondary, 3% each of the others (Speed: Dance 65 / Visual 26; Stamina: Passion / Vocal; Power: Vocal / Mental; Guts: Visual / Dance; Wit: Mental / Passion).
- Second type on a friendship training (`LiveCalculator.kt:81`): if the first type is not the minimum and `Random.nextInt(100) >= 85`, take a minimum type; otherwise roll from the weights without the first type.
  - CONFLICT with the memo: "90%程度の確率で最も少ないパフォーマンス" (about 90% the lowest type). The owner already flagged this as "appears to invert the memo's 85% branch".
- Friendship-song bonus: `calcTrainingUp(value, up) = (value * up + 50) / 100`, applied on top of (base + mastery training bonus). Mastery `TrainingBonus` adds to the stat only "if upInTraining(training.type, target)".
- Concert rewards (`SimulationStateUpdater.kt:656`):
  - SP: `techniqueCount * 5 + songCount * 25`.
  - Promo concert: all performance +10; ≥3 new songs → +10 all stats and fans base ×10; else +3 and the base (base 100/200/550/650 for Junior/Classic1/Classic2/Senior).
  - Grand Concert normal: ≥3 → +12 all stats and 2000 fans; else +5 and 200.
  - Special: +15 all stats and 9000 fans.
- Scenario events (`GrandLiveScenarioEvents.kt`): turn 4 starts the scenario and gives Make Debut! (all performance +10, specialty bonus). Turn 71: special GLU if `learnedSongs.size >= 18` (this count includes Make Debut). End of career: +15 all stats and +50 SP (director bond max).
- Wit training table (`LiveStore.kt:500`): `W lvl1 Status(2,0,0,0,6,5, +5)`, so **Wit restores 5 energy**. Speed lvl1 costs −19.
- Song offer cadence (`LessonProvider.isSong`): Junior `count % 16 in {2,5,9,14}`; Senior2 `count % 15 in {2,5,8,13}`; others `count % 17 in {2,5,8,13}`. When ≥3 unlearned songs exist, the board is 3 songs.
- Technique table (`LiveStore.kt` l.~225-430): see §4.2. Junior single stat 10→+5; Classic 16→+8; Senior 24→+12; dual stats 8+8 / 12+12; hints 15/25/30 for Lv1/2/3; energy 25/30/35 for +20/30/40. Category slot weights are in `liveTechniqueCategoryRate` (l.435).

**Facts: JP memo highlights (`grand_live_memo.md`)**
- Value per point (l.91-120): stat techniques +5/+8/+12 give "1パフォ=1 / 0.81 / 0.71ステ". In the Finals period the +5 SP bonus is gone (0.5). Energy is valued at "体力70=ステ87", so Energy +20/30/40 is worth 1.20/1.41/1.56 stat per point. Conclusion: "ステ上昇より効率が良い" (better than stat techniques).
- Hint Lv2/Lv3 beat stat techniques only if more than 33% / 25% of the candidate skills are wanted.
- Song-carry vs song-buy before a concert (l.138-176): buying a Friendship +5% song before the concert is worth it. For other songs, prefer stability.
- Song-offer timing after a concert (l.121-125): refresh 2, 5, 8, 13, 19…; Junior 2, 5, 9…
- Event gates (l.300-332):
  - After the Senior June concert, ≥16 songs → 夢の途中 hint.
  - Senior late-Nov event, ≥16 songs → a skill choice; gold if the matching link card is in the deck, else white. Options: Falco 全速前進!/まっしぐら; Bourbon コンセントレーション/集中力; Suzuka 切り開く者/前途洋々; Tachyon 決死の覚悟/ありったけ; 5th "歌でつながる" → レーンの魔術師.
  - Senior late-Dec: special if "合計曲数18以上かつ新曲2以上".
- Light Hello +20 to the lowest type: "実測37.5%（302/483）".
- Point cap: promo concert "全パフォーマンス上限+50、全パフォーマンス+10".
- Basic policy (l.177-180): Junior: cheapest stat techniques to cycle. Classic/Senior: hint Lv1 is cheaper than stat. Senior: energy if the song count allows.

**AI** (`GrandLiveFactorBasedActionSelector.kt`):
- `calcLessonScore` (l.229): Friend10 song 40000, Friend5 30000, Speed-training songs 18000×v, SP-training 10000×v, Power 500; Energy technique 1000.
- `checkWaitLesson` (l.258): a song-save condition per period (Junior: ≥4 new songs and friendship-after-live ≥10, etc.).
- Training ignores points (`performanceFactor = 0.0`).

**Assessment (OPINION)**: The best source of **mechanics formulas** (point income, concert payouts, event gates), but these are JP-version values. Global data overrides it where they differ (Getaway! Fallin' Love). `selectLessonImmediately` uses `minByOrNull` over a "higher is better" score, which looks inverted; do not copy the AI. AGPL-3.0: use the formulas as facts, do not copy code.

### 1.6 Mcqueenkel/MQA (GPL-3.0, API bot, Global)

**Files**: `A\Mcqueenkel__MQA\career_bot\scenarios\grand_live.py` (849), `data\grand_live_squares.json` (269 squares, generated from Global master.mdb by `career_bot\core\master_data.py:848` `synthesize_grand_live_squares`).

**Facts**
- master.mdb tables used: `single_mode_live_square` (cost columns `perf_type_N` / `perf_value_N`), `single_mode_live_master_bonus` (reward), `single_mode_live_song_list`, `single_mode_live_live_data`, title text category 209.
- The extractor keeps only `master_bonus_gain_type_1`, so two-effect techniques lose their second effect. **The table is lossy.**
- `single_mode_live_live_data`: `great_success_num = 3` on all five rows; `turn_num` 24/36/48/60/72; row id 5 `live_type 10`, `song_num 20`, `special_music_id 1029`.
- `SONG_TARGET_BY_CONCERT = {24: 4, 36: 7, 48: 11, 60: 15, 72: 20}` (totals including Make Debut).
- Point caps from the API: "each max 200". The facility's point type comes per turn from `command_info_array`.
- Song bands (`SONG_SQUARE_SCORE`): SP bonus 200 > Friendship +10% 160 > Friendship +5% 150 > Specialty 100 > Support chain 50.
- Value per point: `efficiency = reward / cost`, used for non-song squares. While short of the per-concert target, songs are chosen first.
- Song hold: hold for an unaffordable song scoring ≥150, at most `HOLD_FOR_SONG_MAX_TURNS = 12` turns. Never hold while the next concert is short of songs ("career 1509 held turns 48-58 for one song… lost its Great Success").
- `SONG_POINT_WEIGHT = 0.03` per point that closes the gap to the best unaffordable song on the board (training term).
- Light Hello: `LIGHT_HELLO_DATES = 5`. Date timing: dates 1-3 in Classic at ≤70 energy on a "dead" board, 4-5 in Senior at ≤60, any year at <30. Always take the energy option on her events. Light Hello support IDs: R 10083, SSR 30052; chara 9008.
- GC race policy: goals only. Source note: "A run with a 40-race schedule… lost its must-win T72 goal at 0 energy in 4 of 5 careers. Goals only: A+/SS."

**Assessment (OPINION)**: The data file is the most authoritative Global **cost** table available here (it comes from master.mdb), and our own master.mdb reader can rebuild it with the same SQL, keeping all gain columns. The strategy constants are a useful cross-check. Its targets (20 total by the finale) are more aggressive than everyone else's (18).

### 1.7 Kisegami/Uma-Musume-Auto-Train "UMAT" (no licence)

**Files**: `A\Kisegami__Uma-Musume-Auto-Train\core\Grandlive\lesson_handling.py` (842), `assets\grandlive\grand_live_song_lessons.json`.

**Facts**
- Per-concert song requirement: `{"minimum": 3, "maximum": 4}` for all 5 concerts. Options: `catch_up_missed_minimum` and `try_learn_18_before_grand_concert` (both default False).
- Technique category order: `["stat", "recovery", "skill_hint"]`; selection method default `"save_best"`.
- Grand Live state comes from a packet API (`grand_live_api.md`), not from the screen.
- The song JSON is the source of AkiraVD's table. It contains `master_bonus_id` (40000…), `availability_part`, and purchase / successful-live bonus effect names with values.

**Assessment (OPINION)**: Packet-based and has no licence. Ideas only: the min/max per-concert config is a clean way to express pacing.

### 1.8 Data-only sources

- `D\daftuyda__UmaTools\public\js\token-planner.js` l.20-213: the 21 songs with effect text and costs, plus 3 preset plans (Year 1: Here Comes Our Time, Run n' Run!, Full Speed Ahead!; Year 2: Run for Our Dream!, Grow Up and Shine!; Year 3: the six Senior songs). Technique chips 1-2-3-4-4-2-3 / 2-2-2-4-5-2-2 / 2-2-2-4-3-2-2. No licence.
- `C\jalbarrang__honse-tracker\src\song_catalog.rs`: 21 songs (from uma.guide's calculator). `CONCERT_CAPS = [200, 250, 300, 350, 400]`. The guide's default plan skips Go This Way, Getaway! Fallin' Love and Ring Ring Diary. No licence.
- `C\xf8410__hlpatch\reverse\scenario_03_Live.md`: IL2CPP method names only (`TreeSquareInfoArray`, `ReservedTreeSquareId`, `TrainingBonusArray`). Nothing to port.

---

## 2. URA Finale: sources

### 2.1 AkiraVD (MIT)
- `core\duel.py` (201). FACT, from the docstring: "Option 1 is always the trained facility's own stat; the other two are drawn from the five stats plus Energy. Winning one pays a stat, a +4 stat cap, 30 skill points and… a hint level for the matching `Racing Spirit` skill. Losing pays a fraction of the stat and nothing else."
- The Predictions glyphs rank ◎ > ○ > △ > ×. `GOOD_GLYPHS = ("d", "c")`.
- `pick(rows, targets)` (l.161):
  1. The first wanted contest with good odds.
  2. Never a cross.
  3. Otherwise the best odds.
  4. With no glyphs read, use the label.
- Default `ura.duel_targets = ["energy", "sta"]`. `chase_duels: true`. `force_buy_skills: ["Racing Spirit: Mood"]`.
- `logic.duel_action` (l.1388): take a Duel!-badged facility **only at 0% failure** ("A failed training cancels the duel"). Stamina first ("training Stamina is the only way `Contest of stamina!` is guaranteed"). Never on an empty tank. It runs before the normal scorers.
- `filter_by_stat_caps`: a capped facility carrying Duel! stays eligible (the hint and the cap raise still pay).
- The event handler checks for the duel before any config override (`events.py`).
- Live evidence (`docs\TODO.md` l.796-850): "10 badges seen, 4 refused on failure rate, 6 taken, 6 duel screens read, 6 won. The badge is *common* - roughly every other lobby turn". A won duel's +4 cap is visible ("spd went 1464 -> 1468 -> 1472"). Energy contests raise max energy and a *random* cap.
- Finale handling (`docs\screen-map.md` §URA Finale race day): the year text reads "Finale Underway". `career_ending()` covers Senior Dec plus the 3 finale training turns. `final_stretch_action` (l.1338): on those turns any safe training beats resting ("A rest banks about 50 for turns that are about to stop existing").
- Known bug noted: skill points were not read on Finale race days ("This run finished with 1927 unspent skill points").
- **Assessment**: the best URA duel logic (odds first, 0% gate, live-verified). **Adapt.**

### 2.2 steve1316 (GPL-3.0) `campaigns\UraFinale.kt` (202) and `UraFinaleTraining.kt`
- `chooseDuelContest` (l.48): the best odds among the target stats rated GOOD or better; otherwise the best odds overall; ties go to stat priority.
- `DuelBiasLevel` (l.95): `OFF 1.0, MODERATE 1.25, AGGRESSIVE 1.6` multiplier on the badged facility. It is applied only if the failure rate is readable and within the maximum, and the base score is above 0 (`applyDuelTrainingBias`, l.126).
- Parent-farming guard: `DUEL_LEVEL_MAX = 6`, `DUEL_LEVEL_BEFORE_MAX = 5`. `shouldAvoidDuelFacility(level) = level == null || level == 5` (l.162). The level is read from "Duel Lvl N" under Meek's portrait and dead-reckoned with +1 per duel entered (`advanceDuelLevel`).
- From `HOW_IT_WORKS.md` §9.1: "Winning 5 duels takes Happy Meek to Duel Lvl MAX, which strengthens her in the Finals — and beating that version is what grants the '+' spark."
- The duel is detected by the raw OCR title ("Happy Meek" plus "Challenge"), because the event database fuzzy match would mis-resolve it.
- **Assessment**: the best **level / parent** logic. Its bias multiplier is gentler than AkiraVD's hard override. **Ideas** (GPL).

### 2.3 Others
- **lhceist41 `campaigns\UraFinale.kt:34`**: it pages a carousel to the trainee's **highest stat**, ignoring the odds. Its comment admits the capture was "not our supported resolutions". **Skip.**
- **Kisegami `core\Ura\duel_handling.py`** (338): sorts by prediction first, then configured priority (`DEFAULT_DUEL_CHOICES = ["speed","stamina","power","guts","wits","energy"]`). Training score `"happy_meeks_duel": 1.0` point (the template). There is also an allowed-trainings list.
- **loki-cmyk sweepy `event_handlers.py:123`**: takes the first ◎, else ○, else △ row whose contest is **not yet tried this career**. Training bonus +0.1 (README).
  - OPINION: the "new contest" idea collects more distinct Racing Spirit hints.
- **samsulpanjul `core\events.py:258`**: clicks the best "affinity" template (3 → 0). It is crude.
- **MQA `scenarios\ura.py`**: `URA_VERSUS_BONUS = 5.0`, a dominant flat bonus for facilities flagged with `versus_event_partner_id`. `DEFAULT_STAT_CAPS = (1400,)*5` ("game base 1200 + URA's cap bonus (+200 to every stat, per master.mdb single_mode_scenario id 1)"). URA goal races are mandatory (`ura_force_races`). The finals are at 74/76/78.
- **UmamusumeResponseAnalyzer** `Gallop\SingleModeUraCommandInfo.cs`: packet field `versus_event_partner_id` per command, confirming the duel is per-facility.
- **Owner `own:docs/research/unity_cup.md` R1-R11**: the URA turn ladder (bond value ≥3 > rainbow with ≥2 cards > bond value 2 > …), New Year option energy thresholds, fan checkpoints 60k/70k/120k, finale must-wins (alarm clocks), stat floors (Speed > 600, Power 450-600 to win the finale), and R11: "Avoid Happy Meek plus sparks by stopping at duel level 4".
- **umasim**: own:02_scenarios.md: "URA Finale (3 races at turns 74, 76, 78; rewards ≈ +5 to 5 stats ×10 and +40/60/80 SP before race bonus, per umasim)".

---

## 3. Conflicts and open facts

| Topic | Values | Sources | Lean (OPINION) |
|---|---|---|---|
| Wit training energy in GC | **+5 energy** (plus about 4.75 per max-bond Wit card) vs "Wit costs only 6 energy" | +5: umasim `LiveStore.kt:500`, own `scenarios.json` (master.mdb), AkiraVD measured +5.1/+9.5/+14.4. "Costs 6": our research doc §1 (GameTora/Game8) | +5. Read it from the screen. Fix our research doc. |
| Getaway! Fallin' Love cost | Da21/Vi21 vs Vo21/Vi21 | Global: MQA (master.mdb), AkiraVD, lhceist, daftuyda, honse-tracker. JP: umasim, owner sim | Da21/Vi21 (Global). |
| 5th point type name | Composure vs Mental | Global client (lhceist, daftuyda) vs JP / guides | "Composure"; accept both on input. |
| Special Grand Concert gate | ≥18 total incl. Make Debut **and** ≥2 new this period, vs a total setlist of 20 | 18: JP memo, umasim l.71, AkiraVD live ("career 2" missed at 17), own sim. 20: master `song_num` / `grand_song_threshold` (MQA, lhceist marks it unconfirmed) | Target ≥18 incl. Make Debut before Senior Early Dec ends, with ≥2 new that period; log what happens for 19-20. |
| Point cap growth | +50 per concert (200…400) vs +50 then +15 | AkiraVD, lhceist, honse-tracker, JP memo vs one video (owner rule 50) | +50 per concert; read the "/NNN" on screen if possible. |
| Second token on rainbow | about 85-90% the least-held type vs inverted in code | JP memo vs umasim code | The least-held type is likely; never rely on it. |
| Light Hello +20 rate | 37.5% (302/483) vs 20-45% | JP memo vs videos | 0.375 as a prior. |
| Technique hint Lv3 cost | 30 vs 35 | umasim/memo/MQA 30 vs EN guide 35 (owner playbook) | 30 (master.mdb via MQA). |
| Songs per concert target | 3 floor; 3-4-4-3-3 purchased (lhceist); 4/8/12/16/18 totals (AkiraVD); 4/7/11/15/20 totals (MQA); min 3 / max 4 (UMAT) | — | 3 is a hard floor; aim for 18 total. Make it config. |
| Spend now vs save | Spend immediately (steve, own sim −1,170 rating for waiting) vs hold once on plan (AkiraVD) vs reserve (lhceist, MQA) | — | Spend surplus above a type-aware reserve for the next needed song; never wait for the concert itself. |
| Happy Meek parent guard | Skip at Lvl 5 (steve) vs stop at Lvl 4 (owner R11) | steve code vs video | Steve's numbers (5 wins → MAX) look more precise; verify on screen. |
| Duel odds use | Odds first (AkiraVD, steve, Kisegami, sweepy) vs highest stat (lhceist) | — | Odds first. |
| URA caps | 1400 (MQA from master `single_mode_scenario`) vs 2000 (own `scenarios.json` "stat_caps_hard") vs 1200 (older guides) | — | Always read the "/NNNN" cap from the screen. |
| AkiraVD `on_learn` per song | "Extra Stat Gain" vs a specific stat training +N | UMAT naming vs master.mdb (MQA) / lhceist | Use the master.mdb mastery. |

---

## 4. Game-data tables we can lift directly

All values below are FACTs from the cited sources. Where 3+ sources agree, they are listed once.

### 4.1 Songs (Global titles; cost order Da / Pa / Vo / Vi / Co)

Mastery applies on learning. The concert bonus applies after the next concert. "Phase" is the first concert cycle in which the song can appear (1 = before the 1st concert).

Sources: MQA `data\grand_live_squares.json` (master.mdb, square ids 40000-40020), lhceist41 `GrandConcertSongCatalog.kt:61`, daftuyda `token-planner.js`, AkiraVD `grand_concert_songs.json` (costs and segments), honse-tracker. They agree on all costs.

| Square | Song | Phase | Cost Da/Pa/Vo/Vi/Co | Mastery (immediate) | Concert bonus |
|---|---|---|---|---|---|
| 40001 | Here Comes Our Time | 1 | 0/0/32/0/12 | Power +22 | Friendship +5% |
| 40002 | Full Speed Ahead! Umadol Power☆ | 1 | 32/0/0/12/0 | Speed +22 | Friendship +5% |
| 40003 | Run n' Run! | 1 | 14/0/0/16/14 | Skill Pts +22 | Friendship +5% |
| 40020 | Zero Is Where the Center Stands! | 1 | 21/0/0/21/0 | Speed Training +1 | Support chain +1 |
| 40007 | Believe in Miracles! | 1 | 0/21/0/0/21 | Wit Training +1 | Specialty +5 |
| 40006 | Go This Way | 1 | 0/0/21/0/21 | Power Training +1 | Support chain +1 |
| 40010 | Ring Ring Diary | 1 | 0/21/0/21/0 | Stamina Training +1 | Support chain +1 |
| 40009 | Getaway! Fallin' Love | 1 | 21/0/0/21/0 | Guts Training +1 | Support chain +1 |
| 40000 | Run for Our Dream! | 2 | 0/21/0/21/0 | Skill Pt Training +2 | Specialty +5 |
| 40011 | Our Blue Bird Days | 2 | 21/0/0/42/0 | Speed Training +2 | Specialty +5 |
| 40013 | Hey, Guess What! | 2 | 42/0/0/21/0 | Guts Training +2 | Specialty +5 |
| 40004 | Grow Up and Shine! | 3 | 21/0/21/0/21 | Skill Pt Training +3 | Support chain +1 |
| 40008 | Seven Colors Scenery | 3 | 0/0/21/0/42 | Power Training +2 | Specialty +5 |
| 40005 | Sunbeam Cheer | 3 | 0/42/0/0/21 | Wit Training +2 | Support chain +1 |
| 40017 | Hoppity Sunny Days♪ | 3 | 0/42/21/0/0 | Stamina Training +2 | Specialty +5 |
| 40019 | Precious Treasure Box | 4 | 42/0/0/26/0 | Speed +26 | Friendship +10% |
| 40018 | Fanfare for the Future! | 4 | 26/0/0/42/0 | Guts +26 | Friendship +10% |
| 40016 | Present March♪ | 4 | 0/0/22/0/22 | Power +22 | Friendship +5% |
| 40015 | Dream Sky | 4 | 0/22/0/0/22 | Wit +22 | Friendship +5% |
| 40012 | The World's at Our Whim | 4 | 0/32/12/0/0 | Stamina +22 | Friendship +5% |
| 40014 | Sky-Blue Spring | 4 | 12/0/0/32/0 | Guts +22 | Friendship +5% |
| (40091) | Make Debut! (free, scenario start) | — | 0 | All performance +10 | Specialty +5 |
| (40092) | GIRLS' LEGEND U (free, after Senior Early Dec; normal or special) | — | 0 | All stats +10 | Friendship +10% |

Totals per type (AkiraVD, which says they match GameTora): Da 252, Pa 201, Vo 150, Vi 275, Co 196. Visual and Dance are the bottleneck types.

### 4.2 Techniques (Global master.mdb via MQA; matches umasim JP)

| Family (title) | Cost | Effect |
|---|---|---|
| Dance Step / Audience Involvement / Vocal Training / Makeup / Composure Training — Basics / Intermediate / Advanced | 10 / 16 / 24 of Da / Pa / Vo / Vi / Co | Speed / Stamina / Power / Guts / Wit +5 / +8 / +12 |
| Watch an Up-and-Coming / Mid-Career / Top-Tier Idol's Concert | 10 / 16 / 24 of one random type | Skill Pts +5 / +8 / +12 |
| Expression, Dancing and Singing, Jazz Dance, Isolation, Vocal Expression, Acting, Mic Performance, Harmony, Rap, Flexibility (two-stat) | 8+8 / 12+12 / 16+16 | two stats +4 / +6 / +8 each (the 2nd stat is lost in MQA's lossy extract; umasim lists the pairs) |
| Formation, Yoga, Vocal Theory, Visuals Research, Idol History (stat + SP) | 10+6 / 14+10 / 20+12 | stat +4 / +6 / +8 and SP (amount per umasim: 4 / 6) |
| Rhythm, Fan Interaction, Abdominal Breathing, Hair Styling, Solo Performance, Autograph | 8 / 12 / 18 | gain row `[stat, 2, 3/5/8]`; lhceist calls these "range ('+3 to 7') families". Unresolved. |
| Group Lesson Basics / Intermediate / Advanced | 15 / 25 / 30 of one type | Skill hint Lv +1 / +2 / +3 (tag in parentheses, e.g. "(Pace Chaser)") |
| Facial-Slimming Massage / Relaxing Body Massage / Full-Body Detox | 25 / 30 / 35 of one type | Energy +20 / +30 / +40 |

Tier by period (umasim, memo): Junior: stat +5, hint Lv1, energy +20/30. Classic: +8, hint Lv1-2, energy +20/30/40. Senior and Finals: +12, hint Lv1-3. Hints only appear for A-aptitude tags.

Recommendation: build this table ourselves from **our** master.mdb (`single_mode_live_square` joined to `single_mode_live_master_bonus` with **all** `master_bonus_gain_type_N`, text category 209), following MQA's `synthesize_grand_live_squares` as the recipe.

### 4.3 Scenario constants

- Concerts at the end of turns **24, 36, 48, 60, 72** (Junior Late Dec, Classic Late Jun, Classic Late Dec, Senior Late Jun, Senior Late Dec). The finale races are on 74/76/78.
- Great Success = **3 new songs** this period (Make Debut counts for concert 1, per AkiraVD live). Reward: +10 all stats; else +3. All performance +10 and the point cap +50 per promo concert. Grand Concert normal: +12 / +5. Special: +15 (umasim, memo).
- Concert SP = 5 × lessons this period + 20 × songs this period (equivalently 5 × techniques + 25 × songs); free songs excluded.
- Point cap: 200 / 250 / 300 / 350 / 400 by concerts passed.
- Techniques before each new song page: before concert 1: 1-2-3-4-4-2-3; concerts 2-4: 2-2-2-4-5-2-2; Grand Concert: 2-2-2-4-3-2-2. The pattern resets at each concert; the board persists.
- Points per training: `floor((base + facilityLevel) × {1:1.1, 2:1.3, 3:1.5, 4:1.7, 5:2.0}[participants]) + 2 × linkCards`, base 9 (Wit 5). The type is shown per facility per turn on screen; read it, don't infer it.
- Base stat caps: Speed 1600, Stamina 1300, Power 1300, Guts 1500, Wit 1300. Gains above 1200 are printed halved.
- Event gates: ≥16 songs by the Senior late-Nov event → link-skill choice ("Closer Together" on Global: gold if the matching link card is in the deck). ≥18 songs (incl. Make Debut) and ≥2 new by the Senior late-Dec check → special Grand Concert.
- Light Hello: +20 to the lowest type, about 37.5% per training with her (JP measured). 5 dates.

### 4.4 URA duel facts
- Contests: option 1 = the trained facility's stat; 2-3 drawn from 5 stats plus Energy (AkiraVD).
- Win: stat, +4 cap on that stat (Energy: max energy plus a random cap), 30 SP, Racing Spirit hint Lv+1 (AkiraVD).
- Predictions ◎ ○ △ ×.
- 5 wins → Meek "Lvl MAX", a stronger Meek in the Finals; beating her gives a "+" spark (steve).

---

## 5. Ranked shortlist with port recommendations

| # | What | Source (file / function) | Port recommendation | Why (OPINION) |
|---|---|---|---|---|
| 1 | Song / technique / energy tables | Rebuild from our master.mdb using the recipe in `A\Mcqueenkel__MQA\career_bot\core\master_data.py:848` `synthesize_grand_live_squares`. Cross-check against §4.1 and `GrandConcertSongCatalog.kt:61` | **Port as-is (data)**, re-derived from our own file and keeping all gain columns | Authoritative Global costs; facts, so no licence problem; fixes the owner-sim Fallin' Love error. |
| 2 | Lesson decision core: segment / pace / reserve / carry-over / energy rules | `A\AkiraVD__uma-autoplay\core\lessons.py` `segment_of`, `PATTERNS`, `song_target`, `songs_expected`, `reserve`, `extra_deficit`, `energy_value`, `energy_offer`, `choose`, `_record_purchase`, `point_cap` | **Adapt** (MIT; copy with a source comment). Remove the module globals, take the board as input, unit-test it. | Live-hardened on Global; covers the failure modes (energy spill, 18th-song Da shortage, restart losing counts). |
| 3 | Song valuation by remaining runway + type-aware reserve + song-first floor | `lhceist41 … GrandConcertPolicy.kt` `scoreSong` (l.501), `concertPerTurn` (l.452), `postActivationTurns` (l.424), `chooseSongFirst` (l.363), `reserveBlocksTechnique`, `chooseGateAdvance` (l.391); pre-concert hold in `campaigns\GrandConcert.kt:804` | **Ideas only** (GPL-3.0): reimplement the formulas | Replaces AkiraVD's fixed song ranking with value = bonus × turns left; the gate-advance and pre-concert hold rules are good. |
| 4 | Training-scorer term for points the next song needs | AkiraVD `logic.performance_bonus` (l.437) + `filter_by_stat_caps` exception (l.690) + `gold_push_action` (l.1360); lhceist `Training.kt:1227` multiplier (0.04/pt, cap 0.6 / 0.8, proximity ×1.25 / ×1.5, below a rainbow's 2.0) | **Adapt** AkiraVD's code; use lhceist's bounds as the shape | Two independent bots added this after real song shortfalls. |
| 5 | Mechanics formulas for planning and the replay simulator | umasim `LiveCalculator.calcPerformanceValue` (l.60), `firstPerformanceRate` (`LiveStore.kt:22`), `applyLive` (`SimulationStateUpdater.kt:656`), memo §告知ライブ / パフォーマンス / レッスン | **Ideas only** (AGPL): encode the numbers as constants with a source comment | The best formula source; JP values flagged where Global differs. |
| 6 | Knowledge rules: Light Hello, no rests, energy lesson vs rest, token reserve 16-21, no lesson chain before summer, goals-only racing, pacing benchmarks | `own:docs/research/grand_live_concert.md` rules 9-56; `own:docs/grand_concert_playbook.md` §2-6 | **Adapt** (the owner's own work) into config defaults and scorer terms | Most complete strategy knowledge; already conflict-checked. |
| 7 | Lyrics / link-skill event | AkiraVD `events.py:89-141`; memo l.300-320 (option per link card) | **Adapt**: choose the option of a link card in the deck (gold), else option 5 (Lane Legerdemain) | Free gold skill with the right deck. |
| 8 | Career-end / finale drain | AkiraVD `visit(spend_all)` on the Grand Concert and in "Finale"; lhceist `drainLessonsAtCareerComplete` (l.517, flat cost, floor 1); memo: techniques bought in Finals give no +5 SP, so drain in Senior Dec | **Adapt** | The owner left about 1,050 points unspent. |
| 9 | URA Happy Meek duel: contest pick and training gate | AkiraVD `core\duel.py:161` `pick` + `logic.duel_action` (l.1388, 0% failure gate, Stamina first); steve `UraFinale.kt:48` `chooseDuelContest`, `:126` `applyDuelTrainingBias`, `:162` `shouldAvoidDuelFacility` (parent mode) | **Adapt** AkiraVD (MIT); **ideas** from steve (bias multiplier as an alternative to a hard override; Lvl-5 guard as a parent-farming flag); sweepy's "prefer an untried contest" as a tie-break | Live-verified 6/6 wins; the 0% gate is the key rule. |
| 10 | URA finale turns | AkiraVD `career_ending` (l.1312) + `final_stretch_action` (l.1338); MQA `ura_force_races`; owner R6/R7 | **Adapt** | Small, clear rules: train, don't rest, in the last 5 turns; finale races are must-win. |
| 11 | Steve's lexicographic lesson ranker / category priorities | `GrandLiveLessons.kt:728/779` | **Ideas only** | Useful as a user-override layer ("rank songs by name first"); too naive as the core. |
| 12 | MQA strategy constants (song bands, 12-turn hold cap, date timing) | `grand_live.py` | **Ideas only** (API bot, GPL) | Cross-check values; the Light Hello date timing is worth testing. |
| 13 | Owner's sim-tuned GC weights | `own:data/rank_weights_grand_concert.json` | **Ideas only** (starting values) | Tuned on a simulator with known gaps; retune on logged live runs. |
| 14 | umasim AI lesson selector, lhceist URA duel carousel, samsulpanjul Meek workaround, UMAT packet logic, UmaAi | — | **Skip** | Inverted / naive / packet-based / absent. |

### Minimal GC decision spec this suggests (OPINION, for the builder)
1. **Every turn, open Lessons when the "!" badge shows** (buying costs no turn). Always on the concert screen. A drain visit on the Grand Concert / Finale.
2. Read: the five balances; per card: kind, title (fuzzy-match to the §4.1/§4.2 tables), cost, learnable, scheduled.
3. **Songs**: while this period has fewer than 3 new songs, buy any learnable song. Prefer the value `mastery + bonus/turn × turns left after the next concert − scarcity-weighted cost`. Above 3, buy only if the type-aware reserve for the next needed song survives. Aim for 18 total (incl. Make Debut) by Senior Early Dec. The last turn before a concert with 3 secured: buy nothing (carry the page over), unless it is a Friendship song.
4. **Techniques**: Energy if it fits without spilling (count Wit's +5 / +4.75-per-max-bond-card return). Otherwise the best value per point that does not dent the reserve; a gate advance (the cheapest) when the board holds no song and nothing scores. Spend any type within 40 of its cap.
5. **Training term**: bonus for chips paying a short type, bounded below a rainbow. In Senior H2, while short of 18, take the safest facility paying a short type (optional).
6. **Events**: Closer Together → a link card's option, else 5. Light Hello → energy option.

---

## 6. Licence notes (OPINION)
- **MIT**: AkiraVD, hzyhhzy. Code may be copied with the licence and attribution.
- **GPL-3.0**: steve1316, lhceist41, MQA. **AGPL-3.0**: umasim. Copying their code would make our bot a derived work under those licences. Game facts and numbers (costs, turns, rates) are not covered.
- **No licence**: UMAT, daftuyda, honse-tracker. All rights are reserved; read for facts only.
- The owner allows copying with a source comment, so the remaining decision is whether a GPL-licensed result is acceptable. Until that is decided: copy code from MIT sources only; reimplement everything else from the formulas.
