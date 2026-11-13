# master.mdb findings for the Grand Concert playbook

Checks of `docs/reference/grand-concert-playbook.md` (§5 conflicts and the rules they touch) against the game's own Global data. Written 2026-11-13. The playbook itself is unchanged; these are findings to merge.

**Source.** `master.mdb` from the Steam Global client (file dated 2026-11-12, 17.6 MB), copied to a temp file and opened read-only (`file:…?mode=ro`). The original was never opened. Grand Concert is `single_mode_scenario.id = 3` (start date 2026-07-22, which matches GK02). Its turn set is `single_mode_turn.turn_set_id = 3`.

**Reproduce:** `python tools/gc_master_findings.py [path-to-a-copy]` prints every table quoted below. With no argument it copies master.mdb first, using `export_roster.open_copy`.

## Grand Concert tables in master.mdb

| Table | Rows | What it holds |
|---|---|---|
| `single_mode_live_live_data` | 5 | The 5 concerts: turn, songs needed for a Great Success, songs needed for the special Grand Concert |
| `single_mode_live_square` | 269 | Every lesson offer: kind (`square_type` 1 = stat/SP technique, 2 = skill-hint technique, 3 = energy technique, 4 = song) and cost per token type (`perf_type_n`/`perf_value_n`) |
| `single_mode_live_master_bonus` | 133 | Each offer's instant ("mastery") effect |
| `single_mode_live_song_list` | 24 | Each song's concert bonus (`live_bonus_type` 1 = Specialty Priority, 2 = Support Chain, 3 = Friendship Training Effectiveness %) |
| `single_mode_live_training_plate` | 3 | Display tiers 1–5 / 6–19 / 20+. Identical to `single_mode_ao_training_plate` and `single_mode_venus_training_plate`, so it is a UI icon tier, not a token formula |
| `text_data` 207 / 208 / 209 / 210 | — | Offer effect text / concert-bonus text (by song_list id) / offer names / song names (by music id) |

**Token type ids.** These are read from the technique names in category 209, for example 11001 "Dance Step Basics" costs type 1:

| Id | Token |
|---|---|
| 1 | Dance |
| 2 | Passion ("Audience Involvement") |
| 3 | Vocal |
| 4 | Visual ("Makeup") |
| 5 | Composure |

Every song cost in the playbook's §2.6 matches this mapping.

**Not in master.mdb.** These are server-side or held in client code:
- the lesson cadence (techniques per song);
- which songs each period offers;
- token caps and their +50 per concert;
- the token yield per training;
- concert payouts (stats, tokens, SP);
- event outcomes and odds (Light Hello's 45 %, every choice's effects);
- unique-skill fan conditions (`skill_up_scenario_condition` is empty);
- the "gains above 1,200 are halved" rule. Its dialog string isn't in `text_data` either.

---

## 1. Conflict rows the data settles

### C-07: scenario start turn. **Settled: Lessons (and tokens) from turn 5.**

`single_mode_turn.unique_command` is the scenario's own command. For Grand Concert it is 1 from turn 5 to turn 78 and 0 on turns 1–4.

```sql
SELECT turn_set_id, MIN(turn), MAX(turn) FROM single_mode_turn WHERE unique_command=1 GROUP BY turn_set_id;
-- 3 | 5 | 78     (Grand Concert)
-- 4 | 13 | 78    (Trackblazer: shop opens the turn after the turn-12 debut, which matches GK02, so the column means what we think)
```

This agrees with the frames (tokens 10/200 and "Concert in 19" at turn 5).

What the data can't say is when Light Hello first appears on a facility (the "turn 8" claims). `single_mode_unique_chara` (scenario 3, chara 9008) has `period=2` and `training_placement=0`, but nothing ties these to a turn. Keep the playbook default: key everything on `concert_in` being readable.

### C-22: Light Hello's energy cut. **Settled: a 30 % reduction, SSR only, from card level 30.**

```sql
SELECT d.id, d.rarity, d.outing_max, u.lv, u.type_0, u.value_0, u.value_0_1
FROM support_card_data d LEFT JOIN support_card_unique_effect u ON u.id=d.id WHERE d.chara_id=9008;
-- 10083 | 1 (R)   | 5 | NULL                      → the R card has no unique effect
-- 30052 | 3 (SSR) | 5 | 30 | 113 | 28 | 30
```

- `text_data` category 155, index 30052: "Training Energy Cost Reduction when Friendship Training occurs".
- Unique-effect type 113 means "when Friendship Training occurs, add `value_0_1` to support effect `value_0`".
- Support effect 28 is "Energy Cost Reduction" (`text_data` 151/154, index 28: "Decreases Energy consumed when training together"). That is the percentage stat cards normally carry at 5–25. A flat 30-point cut would exceed the whole cost of a training (19–26 energy per `single_mode_training_effect`, scenario 3).

So SN's "30 % less energy" is right, and JX's "30-point" is a translation of the same value. The effect needs the SSR at card level 30 or higher, which is the 0LB maximum, so a fully levelled 0LB SSR has it.

The card also has a base Energy Cost Reduction (`support_card_effect_table` id 30052, type 28) of 5 at level 25–30 and 10 at level 45. Whether the 30 adds to that is not in the data; check on screen.

### C-13: what counts toward "18 songs". **Partly settled: the game's threshold is 20 on the full album count.**

```sql
SELECT * FROM single_mode_live_live_data;
-- id | live_type | turn_num | great_success_num | song_num | normal_music_id | special_music_id
--  1 |  1 | 24 | 3 |  0 |    0 |    0
--  2 |  2 | 36 | 3 |  0 |    0 |    0
--  3 |  3 | 48 | 3 |  0 |    0 |    0
--  4 |  4 | 60 | 3 |  0 |    0 |    0
--  5 | 10 | 72 | 3 | 20 | 1036 | 1029
```

- Music 1029 is the special Girls' Legend U. Its `text_data` 128 blurb begins "I wanna win with you", the name of the gold skill.
- 1036 is the normal version.
- The album has 23 songs: the 21 lesson songs (`square_type=4`), Make Debut! and Girls' Legend U. These are the 23 distinct names in `single_mode_live_song_list`.
- 20 = 18 bought + Make Debut! + Girls' Legend U. That is exactly what SN 23:20 and JR 54:46 say ("neither the debut song nor GLU counts toward the 18").
- So "Learned x/23" includes Make Debut! (and GLU once granted). The bot should target **20 on the album**, equivalently 18 purchases.

Caveat: GLU shares `command_id` 1006 with Make Debut! (song_list rows 22 and 24 have `level=4`, row 1 has `level=1`). It may be an upgrade of the debut slot rather than an extra song. If so, the count would need 19 purchases. One on-screen read of the album at turn 71/72 settles it.

### C-01: "gains over 1,200 halved". **Partly settled: the caps are confirmed; the halving rule isn't in the data.**

```sql
SELECT id, max_speed, max_stamina, max_pow, max_guts, max_wiz FROM single_mode_scenario;
-- 2 (Unity Cup)     | 100 | 100 | 100 | 100 | 600   → 1300/1300/1300/1300/1800 (GK02 agrees)
-- 3 (Grand Concert) | 400 | 100 | 100 | 300 | 100   → 1600/1300/1300/1500/1300 (GK02 agrees)
```

The cap is 1200 plus the column value. That reading matches both scenarios GK02 lists, and it means the caps are stored in displayed units. Nothing in master.mdb says how gains above 1,200 are applied, and no halving string exists in `text_data`. The playbook's on-screen test stays the way to settle it.

Rating thresholds do match the playbook (see §2).

### C-15 and C-17: Light Hello outings and dates. **Partly settled: 5 outings; the dates are a separate event chain.**

- `support_card_data.outing_max = 5` for both the R card (10083) and the SSR (30052).
- `single_mode_story_data` (support_chara_id 9008) has 5 events with `show_progress_1` = 1…5 of `show_progress_2` = 5. These are the outing chain:

  | Step | Event id | Title |
  |---|---|---|
  | 1/5 | 809008005 | "Repose in the Lunar Mare" |
  | 2/5 | 809008006 | "Tycho's Radiance" |
  | 3/5 | 809008007 | "Hidden Beneath the Regolith" |
  | 4/5 | 809008008 | "Scaling Mons Huygens" |
  | 5/5 | 830052001 | "At Rainbow Cove", SSR-only |

- She has 7 more events without progress: 809008001–004 and 009–011, for example "Bonding with Light Hello: Letting Loose".

This supports C-17's reading: the invitation and a date's reward choice are different events. The data has no choice text or effects, so it can't say which title is which. The outing budget (C-15) is strategy.

### C-14 and the song totals. **Totals confirmed exactly; spend order stays strategy.**

```sql
WITH c AS (SELECT perf_type_1 t, perf_value_1 v FROM single_mode_live_square WHERE square_type=4
  UNION ALL SELECT perf_type_2, perf_value_2 FROM single_mode_live_square WHERE square_type=4
  UNION ALL SELECT perf_type_3, perf_value_3 FROM single_mode_live_square WHERE square_type=4)
SELECT t, SUM(v) FROM c WHERE t>0 GROUP BY t;
-- Da 252 · Pa 201 · Vo 150 · Vi 275 · Co 196   (21 songs, 1,074 tokens)
```

These are exactly the playbook's numbers. Vo has the lowest demand and Vi the highest, which backs "Vocal first, Visual last".

### C-11: energy techniques. **Costs confirmed; policy stays strategy.**

`square_type=3`, from `single_mode_live_square` joined to `single_mode_live_master_bonus`:

| Technique | Cost | Energy |
|---|---|---|
| Facial-Slimming Massage | 25 | +20 |
| Relaxing Body Massage | 30 | +30 |
| Full-Body Detox | 35 | +40 |

Each one exists in all 5 token types (15 rows).

### C-08 and C-09: song values. **Every concert bonus and instant effect is confirmed (song table below); the ordering stays strategy.**

One data detail: a chain song's `live_bonus_value` is 15 internally, though the game displays it as "Support Chain Event Frequency Lvl +1".

### C-20: Speed 1,600. The Speed cap is 1,600 (`max_speed` 400; see C-01). Whether to chase it is strategy.

### C-21: is Light Hello required? This is still the owner's call, but the data sharpens it:
- The R card (10083) has no unique effect, so no friendship energy cut. It reaches Training Effectiveness 5 only at level 40.
- The SSR has Training Effectiveness 5 at level 35 (1LB) and 10 at level 40 (2LB). That matches GP's "best from 2LB (10 % Training Effectiveness)".

This supports LL ("SSR even at 0 LB, never the R") over CD l.224.

## 2. Playbook numbers checked against the data

### Contradicted

1. **GC-SKILL-05 has gold and white reversed.** Grade values and descriptions are from `skill_data` and `text_data` 47/48:
   - **See Ya Later!** (201662) is the **gold**: rarity 2, grade 508, "Increase velocity when followed by another runner directly behind for a long time".
   - **Playtime's Over!** (201661) is the **white**: rarity 1, grade 217, "Slightly increase velocity…".

   The playbook says "hints See Ya Later! (gold Playtime's Over!)". It should read "hints Playtime's Over! (gold See Ya Later!)", or name the gold as the chain's reward, as GK02 does.
2. **GC-PHASE-09 / §1.3 finale order.** The finale alternates training and racing; it is not three trainings and then three races.
   ```sql
   SELECT turn, race_entry_type FROM single_mode_turn WHERE turn_set_id=3 AND turn>=73;   -- 73:0 74:1 75:0 76:1 77:0 78:1
   SELECT DISTINCT turn, race_type FROM single_mode_route_race WHERE scenario_group_id=701; -- 74:1 76:2 78:3
   ```
   `single_mode_scenario_group` puts scenario 3 in group 701. So turns 73/75/77 are training (and Lessons) turns, and 74/76/78 are the Qualifier, Semifinal and Final. GC-END-02 (keep buying techniques each finale turn) still holds. GC-PHASE-09's "Three training turns, then the three URA Finale races" should be reworded.
3. **GC-LESSON-07: the cheapest technique costs 8, not 10.** The "Rhythm / Fan Interaction / Abdominal Breathing / Hair Styling / Solo Performance / Autograph Basics" family (`square_type=1`, ids 12001–12006) gives a random stat +3 to +7 (or SP) for **8** tokens of one type: the same expected +5 for 20 % less. The full technique catalogue:

   | Family (ids) | Effect | Cost |
   |---|---|---|
   | Basics / Intermediate / Advanced (11xxx) | stat +5 / +8 / +12, single type | 10 / 16 / 24 |
   | "Watch a … Idol's Concert" (11006, 11106, 11206) | SP +5 / +8 / +12 | 10 / 16 / 24, in any of the 5 types |
   | Random (12xxx) | +3–7 / +5–9 / +8–12 | 8 / 12 / 18 |
   | Two-stat split (13xxx) | +4/+4, +6/+6, +8/+8 | 8+8, 12+12, 16+16 |
   | Stat + SP split (13xxx) | same gains | 10+6, 14+10, 20+12 |
   | "Group Lesson" skill hint (20xxx, `square_type=2`) | hint Lv+1 / +2 / +3 | 15 / 25 / 30 |

   Which tier a period offers is not in master.mdb, so GC-LESSON-08's "tiers cost more after each concert" can't be checked here.
4. **Global song names** (`text_data` 209/210). The bot's OCR matching needs these exact strings:

   | Playbook writes | Global name |
   |---|---|
   | "Grow Up, Shine!" | **Grow Up and Shine!** |
   | "Sky-blue Spring" | **Sky-Blue Spring** |
   | "Fanfare For The Future" | **Fanfare for the Future!** |
   | "Make debut!" | **Make Debut!** |
   | "GIRLS' LEGEND U" | **Girls' Legend U** |

   The other 17 names match character for character, including ♪ and ☆.
5. **GC-SONG-08 says "18 songs"; the data says 20** on the album count. That fits once the two automatic songs are counted (see C-13). Not a real contradiction, but the bot should compare against 20 when it reads "Learned x/23".

### Additions the data gives for rules near the conflicts

- **GC-SKILL-03 (Closer Together):**
  - Smart Falcon's pair is **Dirt-only**: Full Speed! (gold, 508) and Full Tilt (white, 217), both described "(Dirt)". That choice is near-worthless for a turf build.
  - Lane Legerdemain (gold, 334) has the white **Go with the Flow** (200502).
  - The other pairs (gold / white): Concentration 394 / Focus 129, Trackblazer 508 / Rosy Outlook 217, Come What May 508 / All I've Got 217.
  - The scenario-linked characters are exactly Silence Suzuka, Mihono Bourbon, Agnes Tachyon, Smart Falcon and Light Hello (`single_mode_special_chara`, scenario 3).
- **GC-SONG-08:** "I Wanna Win with You" (210071) is gold, grade 633. "On the Way to Our Dream" (210072) is white, grade 263. Both scale with fans.
- **Technique stat ↔ token type** (`square_type=1`; only SP techniques come in every type):

  | Token | Stat |
  |---|---|
  | Dance | Speed |
  | Passion | Stamina |
  | Vocal | Power |
  | Visual | Guts |
  | Composure | Wit |

  This matches each facility's primary token in GC-TRAIN-13.
- **Base training gains** (`single_mode_training_effect`, sub_id 1) are lower in Grand Concert than in URA. Speed gives +8 Spd / +4 Pow / +4 SP for 19 energy (URA: +11 / +6 / +4 for 21). Summer Speed gives +12 / +6 / +4 for 25.

### Confirmed (no change needed)

| Playbook claim | Data |
|---|---|
| Concerts on turns 24/36/48/60/72 (GC-CONCERT-01, §1.3) | `single_mode_live_live_data.turn_num` |
| 3 songs for a Great Success (GC-SONG-07) | `great_success_num = 3` for all five concerts |
| Summer camp turns 37–40 and 61–64; Rest and Recreation merged in camp (GC-ENERGY-04) | `period=2`, `training_set_id=2`, `rest_type=0` on those turns |
| Summer Rest gives +40 energy, mood +1 and cures conditions | command 304: target 10 = 40, target 20 = 1, target 101 |
| Debut on turn 12 | first `race_entry_type=1` |
| Fan milestone turns 51, 55, 69 and 71 are Senior Early Feb, Early Apr, Early Nov and Early Dec | `single_mode_turn` year/month/half |
| Wit training gives +5 energy (GC-TRAIN-11), summer Wit too | `single_mode_training_effect`, scenario 3, commands 106/605, target 10 = +5 |
| Stat caps 1600/1300/1300/1500/1300 (GK02) | `single_mode_scenario` id 3 (see C-01) |
| S = 14,500, S+ = 15,900 | `single_mode_rank` ids 15/16: 14500–15899 and 15900–17499 |
| §3.1 run ranks | `single_mode_rank`: 21,342 and 21,449 are UG4 (21200–21599); 22,014 is UG5; 23,393 is UG8; 23,655 is UG9; 24,611 is UF1 (24300–24799) |
| Every song's cost, instant effect and concert bonus (§2.6) | All 21 rows match (table below) |
| Make Debut! gives All Performance Points +10 and Specialty +5 | Matches |
| Girls' Legend U gives All Attributes +10 and Friendship +10 % | Matches |
| Light Hello has 5 outings (GC-ENERGY-02) | `outing_max = 5` |

## 3. Full song table from the data

Sources:
- Costs: `single_mode_live_square` (`square_type=4`).
- Mastery: `text_data` 207 at `square_content_text_id`.
- Concert bonus: `single_mode_live_song_list` via `single_mode_live_master_bonus.master_bonus_type_value` (= music id), with text from `text_data` 208.
- **Period:** not in master.mdb. The column below is copied from the playbook for comparison.

| Square id | Song (Global name) | Period (playbook) | Da | Pa | Vo | Vi | Co | Mastery (instant) | Concert bonus | Matches playbook |
|---|---|---|---|---|---|---|---|---|---|---|
| 40003 | Run n' Run! | 1 | 14 | | | 16 | 14 | Skill Pts +22 | Friendship +5 % | yes |
| 40002 | Full Speed Ahead! Umadol Power☆ | 1 | 32 | | | 12 | | Speed +22 | Friendship +5 % | yes |
| 40001 | Here Comes Our Time | 1 | | | 32 | | 12 | Power +22 | Friendship +5 % | yes |
| 40020 | Zero Is Where the Center Stands! | 1 | 21 | | | 21 | | Training Speed Gain +1 | Chain Lvl +1 | yes |
| 40007 | Believe in Miracles! | 1 | | 21 | | | 21 | Training Wit Gain +1 | Specialty +5 | yes |
| 40006 | Go This Way | 1 | | | 21 | | 21 | Training Power Gain +1 | Chain Lvl +1 | yes |
| 40010 | Ring Ring Diary | 1 | | 21 | | 21 | | Training Stamina Gain +1 | Chain Lvl +1 | yes |
| 40009 | Getaway! Fallin' Love | 1 | 21 | | | 21 | | Training Guts Gain +1 | Chain Lvl +1 | yes |
| 40000 | Run for Our Dream! | 2 | | 21 | | 21 | | Training Skill Pt Gain +2 | Specialty +5 | yes |
| 40011 | Our Blue Bird Days | 2 | 21 | | | 42 | | Training Speed Gain +2 | Specialty +5 | yes |
| 40013 | Hey, Guess What! | 2 | 42 | | | 21 | | Training Guts Gain +2 | Specialty +5 | yes |
| 40004 | Grow Up and Shine! | 3 | 21 | | 21 | | 21 | Training Skill Pt Gain +3 | Chain Lvl +1 | yes (name differs) |
| 40008 | Seven Colors Scenery | 3 | | | 21 | | 42 | Training Power Gain +2 | Specialty +5 | yes |
| 40005 | Sunbeam Cheer | 3 | | 42 | | | 21 | Training Wit Gain +2 | Chain Lvl +1 | yes |
| 40017 | Hoppity Sunny Days♪ | 3 | | 42 | 21 | | | Training Stamina Gain +2 | Specialty +5 | yes |
| 40019 | Precious Treasure Box | 4 | 42 | | | 26 | | Speed +26 | Friendship +10 % | yes |
| 40018 | Fanfare for the Future! | 4 | 26 | | | 42 | | Guts +26 | Friendship +10 % | yes (name differs) |
| 40016 | Present March♪ | 4 | | | 22 | | 22 | Power +22 | Friendship +5 % | yes |
| 40015 | Dream Sky | 4 | | 22 | | | 22 | Wit +22 | Friendship +5 % | yes |
| 40012 | The World's at Our Whim | 4 | | 32 | 12 | | | Stamina +22 | Friendship +5 % | yes |
| 40014 | Sky-Blue Spring | 4 | 12 | | | 32 | | Guts +22 | Friendship +5 % | yes (capital B) |
| — (music 1006) | Make Debut! | auto | | | | | | All Performance Points +10 | Specialty +5 | yes (capital D) |
| — (music 1036 / 1029) | Girls' Legend U | auto | | | | | | All Attributes +10 | Friendship +10 % | yes (case) |
| | **Totals (21 lesson songs)** | | **252** | **201** | **150** | **275** | **196** | | | yes |

## 4. Rows the data can't settle

| Row | Why not |
|---|---|
| C-02 When to spend tokens | Strategy. Needs A/B runs |
| C-03 Junior lesson cadence | The techniques-per-song sequence isn't stored in master.mdb (no table carries it); it is server-side lesson logic. Count it on screen |
| C-04 Opening Lessons in Junior | Strategy. The data only shows that Lessons exist from turn 5 (C-07) |
| C-05 Last fan milestone (Early vs Late Dec) | No unique-skill level-up conditions in the data: `skill_up_scenario_condition` is empty, and no route goal or story table carries fan thresholds for them. Needs an on-screen check |
| C-06 2 vs 3 Speed cards | Deck strategy |
| C-10 Holding a song across a concert | Shop persistence is server logic. Needs a fixture |
| C-12 Token formula card count | No token-yield table. `single_mode_live_training_plate` is only a display tier (1–5 / 6–19 / 20+), shared with Unity Cup and Grand Masters |
| C-16 Skill buying | Strategy. Grade values for the knapsack are in `skill_data.grade_value` (already exported to `data/skill_rating_global.csv`) |
| C-18 Light Hello vs a 2-card training | Not a real conflict. Event odds aren't in the data |
| C-19 Bond focus vs spread | Strategy |
| C-01 (the halving itself), C-08, C-09, C-11, C-14, C-15, C-17, C-20, C-21 | Only partly settled; see §1. The remaining part is strategy or needs the screen |

Also not in master.mdb, so they stay as source claims:
- Light Hello's 45 % token event;
- the +20 lowest-type payout;
- concert payouts: +50 caps, +10 tokens, 25 SP per song and 5 per technique;
- the +5 extra tokens for scenario-linked trainees;
- every event-choice number (Tracen Idol, Proposal! A New Single, the end-of-Junior date).
