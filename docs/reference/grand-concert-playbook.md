# Grand Concert playbook (Umabot, milestone 4)

Starting rule set for the bot's first unattended Career in **Our Grand Concert** (Global, Steam). The goal is consistent **S (rating ≥ 14,500)** and **S+ (≥ 15,900)**. Written 2026-11-13 from the sources listed in §1.2. Nothing here has been checked in a live run yet: every number is a source's number, and every rule is a starting point to test against logged runs.

---

## 1. Purpose and how to read it

### 1.1 How the rules are written

- Every rule has an id: `GC-<GROUP>-NN` (groups: DECK, PHASE, TRAIN, ENERGY, LESSON, SONG, CONCERT, RACE, SKILL, EVENT, END).
- Every rule is a **condition → action** that the bot can check from screen readings. *Reads* names the existing fields from `umabot/core/state.py` (`TurnState.*`, `FacilityRead.*`), new screen readings (marked **NEW**, listed in §6), or bot-side counters (marked **BOT**, kept by the bot because the game doesn't show them).
- **Confidence:**
  - **high**: 3 or more sources agree, or the game shows it on screen (a dialog, label or log line seen in frames).
  - **medium**: 2 sources agree.
  - **low**: 1 source, or a presenter's guess.

  Two videos by the same presenter (MrDrPancakes: DP1, DP2, V08-UF) count as one source when they say the same thing.
- **Sources** are cited as `KEY time`. Times are mm:ss in the video. The two runs without timestamps (LL, MV) are cited by in-game date. Text files are cited by section or line.
- "Owner decision" marks anything the bot must not decide alone (abandoning a run, TP use beyond the norm).
- The hard rules in `CLAUDE.md` override everything here. The bot never spends carats, and when it is unsure it stops and saves the frame.

### 1.2 Source key

| Key | File | What it is |
|---|---|---|
| SN | `docs/reference/videos/mIB8xBRyK1Q.md` | Static Nexus, "BEST Grand Live Guide" (guide + Oguri run, no final rating) |
| DP1 | `docs/reference/videos/oKgEfnwMXIc.md` | MrDrPancakes, "Simple Fixes" (slides; UF1 Opera O shown) |
| JX | `docs/reference/videos/tkPmZLgA6sc.md` | JackieX, "Grand Concert Career Guide" (Oguri, UG9 23,655) |
| DP2 | `docs/reference/videos/LWcPt4Oxblw.md` | MrDrPancakes, "How To Make Good Umas" (Mejiro Ryan, UG4 21,342) |
| DD | `docs/reference/videos/Rgrwkf8fjSQ.md` | DorDyl, "7 Essential Tips" (part JP footage) |
| LL | `docs/reference/videos/run-pa784w7_9bE.md` | La Luunee run (McQueen Long, UG5 22,014) |
| MV | `docs/reference/videos/run-mFAAdyQvFrI.md` | MaybeVoid run (Grass Wonder Long, UG8 23,393) |
| JR | `docs/reference/videos/run-kdsnygXu6dI.md` | Junior run (Oguri Mile, mostly-SR deck, UG4 21,449) |
| RS | `docs/reference/videos/runs-search.md` | Search log and the cross-run summary |
| GP | `data/trainee_plans.json` → `grand_concert_reference` (keys quoted) and `trainees` | The owner's trainee guide |
| GK01–GK04 | `docs/reference/game-knowledge/01_…04_*.md` | Game knowledge (training formulas, scenarios, rating, strategy) |
| V08 | `docs/reference/game-knowledge/08_videos.md` | Older transcripts: V08-UF (MrDrPancakes "First UF") and V08-TC (TopCutTactics "To Its Limits") |
| CD | `docs/reference/umamusume-global-reference-document.txt` | Community guide (cited by line number) |
| SST | `docs/reference/game-knowledge/data/stat_score_table.csv` | Exact stat → rating table |

### 1.3 Turn map (derived)

24 turns per year, two per month (Early/Late), then 6 finale turns (GK02). Turn = 24 × (year index) + 2 × (month − 1) + (1 for Early, 2 for Late). This matches every "Concert in N" reading in the sources: for example, DP1 shows 9 turns at Junior Early Aug, and LL shows 6 at Junior Late Sep.

| Turn(s) | Date | What happens |
|---|---|---|
| 1–4 | Junior pre-debut | No tokens, Lessons locked (JX 12:45) |
| 5 | Junior pre-debut | Tokens appear: three videos show 10/200 each, "7 turns left" and "Concert in 19" (DP1 5:50, DP2 3:15, JX 13:20). See conflict C-07 |
| 12 | Junior Late Jun | Debut goal (derived from "7 turns left" at turn 5) |
| **24** | Junior Late Dec | **1st concert** |
| **36** | Classic Late Jun | **2nd concert** |
| 37–40 | Classic Early Jul – Late Aug | Classic summer camp |
| **48** | Classic Late Dec | **3rd concert** |
| 51 / 55 | Senior Early Feb / Early Apr | Unique-skill fan milestones 1 and 2 |
| **60** | Senior Late Jun | **4th concert** |
| 61–64 | Senior Early Jul – Late Aug | Senior summer camp |
| 69 | Senior Early Nov | "Closer Together" (needs 16 songs) |
| 71 | Senior Early Dec | 18-song check; GIRLS' LEGEND U; fan milestone 3 (see C-05) |
| **72** | Senior Late Dec | **Grand Concert** |
| 73–78 | Finale | 3 training turns plus the 3 URA Finale races (SN 26:20, JX 32:35, GK02) |

The bot reads `TurnState.turn`, `date_text` and `concert_in`. If `concert_in` and the turn map disagree, the bot stops and saves the frame.

### 1.4 The loop in one paragraph (what all sources share)

Tokens (Performance Points: Da, Pa, Vo, Vi, Co) come from training: one type on a normal training and two on a friendship (rainbow) training. They buy techniques; every few techniques unlock a song. Songs give an instant "mastery" effect plus a concert bonus that starts after the next concert. The friendship-training-effectiveness songs make rainbows stronger, so more tokens and more stats follow: the run snowballs. Races give no tokens. A run lives or dies on early bonds, Light Hello, 3–4 songs per concert, the SP songs, the six Senior friendship songs before Senior summer, and 18 songs by Senior Early December. (RS "What all three agree on"; SN Summary; DP1 Summary; JX Summary; DD Summary.)

---

## 2. Rules

### 2.1 Deck and parents (checked before the Career starts)

The bot doesn't build decks in milestone 4. These rules are pre-run checks: read the Career Profile and the deck screen, and warn the owner when the setup breaks a rule.

- **GC-DECK-01** (high). *When* the deck has no Light Hello (Pal, scenario link) *do* warn the owner before starting; don't start until the owner confirms. *Reads:* NEW deck/Career Profile reader. *Sources:* SN 05:20; DP1 2:23; JX 02:00 and slide 06:15; DP2 2:03; LL setup; MV setup; GP "Standard", "Light Hello". Dissent: JR setup (not strictly required; he showed a UG5 without her) and CD l.224 (the R version is serviceable), against LL setup (SSR even at 0 LB, never the R).
- **GC-DECK-02** (high). *When* choosing the Speed-card count *do*: trainee Speed growth ≥ 15 % → 2 Speed cards; 0–10 % → 3 Speed cards. *Reads:* `data/roster.json` growth. *Sources:* DP1 slides 2:25–3:30; JX slide 03:10; JR setup; V08-TC; MV setup (0 % → 3); CD l.2533. Conflicts with GP "Standard" (always 3 Speed); see C-06.
- **GC-DECK-03** (high). Two Wit cards (never fewer than one). The free slot is Wit for Sprint/Mile and Stamina (Super Creek) for Medium/Long. Skip the Stamina card when the trainee has a gold recovery and Stamina sparks. *Sources:* SN 05:20; JX slide 03:10 and 03:30; LL setup; MV setup (Superior Heal, no Stamina card); GP "Standard"; CD l.2540.
- **GC-DECK-04** (high). No Power card and no Guts card in the standard decks. Power comes from Speed training side gains. *Sources:* SN 05:20, 06:40; DP1 4:24; DD 0:30.
- **GC-DECK-05** (high). When picking between cards, favour Specialty Priority and starting friendship. For Wit cards, favour friendship recovery. Race Bonus matters little. *Sources:* SN 08:20; DP1 3:04; JX slide 01:40; CD l.2709.
- **GC-DECK-06** (medium). Borrow slot: a strong Speed SSR (DP2 1:43) or Agnes Tachyon (DP1 4:08; GP "Standard"). A scenario-link card (Tachyon, Mihono Bourbon, Smart Falcon, Silence Suzuka) unlocks a gold skill at "Closer Together" (JX 11:45; JR setup; GP "Scenario gold skills").
- **GC-DECK-07** (medium). Parents: blue sparks by distance. Sprint/Mile → Power + Power; Mile/Medium → Power + Stamina; Medium/Long → Stamina + Stamina (SN 07:50). Stamina sparks matter because the scenario gives little Stamina without a Stamina card (DD 11:48). A green spark from a parent whose growth matches raises those caps at the inspirations (SN 17:40; GP "Raising caps"). Blue sparks raise caps at start: 1★ +4, 2★ +9, 3★ +16 (GK02; GP "Raising caps").

### 2.2 Career phases

- **GC-PHASE-01: Junior turns 1–4** (high). *When* `turn ≤ 4` *do* maximise friendship gain: pick the training with the most support cards whose bond is below orange. Use Wit as the tie-break, because it costs no energy and keeps energy for later. Score friendship gain above raw stats. *Reads:* `FacilityRead.bonds`, `bond_fill`, `hints`, `facility`. *Sources:* JX slide 12:45; DP1 5:24; JR 08:20; MV Junior pre-debut; SN 09:40; LL Junior pre-debut.
- **GC-PHASE-02: arrive at token start with high energy** (high). *When* `turn == 4` and `energy ≤ ~50` *do* Rest, so that turn 5 starts near full (JX slide 12:45). More generally, enter the scenario start with energy near full (SN 10:00; DP1 slide 5:50; DP2 2:46). Which turn the sources mean differs (5 vs 8); see C-07. *Reads:* `turn`, `energy`, `concert_in` (the scenario has started once it is readable; SN says it shows "?" before then).
- **GC-PHASE-03: scenario start → 1st concert (turns 5–24)** (high). Goals for this stretch:
  1. click Light Hello once as soon as possible (GC-TRAIN-03);
  2. rush 1–2 cards to rainbow (GC-TRAIN-05);
  3. level Speed and Wit;
  4. buy at least 3 songs before turn 24, including the friendship songs (GC-SONG-02, GC-SONG-07).

  *Sources:* SN 09:40–10:40; DP1 5:40–6:29; JX 13:30–16:40; DD 0:24; DP2 3:11; V08-UF (end of Junior: Speed and Wit facilities Lv2–3, Speed 400+, Wit 250–300).
- **GC-PHASE-04: Classic Jan–Jun (turns 25–36)** (high). *Do* buy the SP song Run for Our Dream! on sight, then any missed friendship songs, then Our Blue Bird Days. Aim for 3–4 songs before turn 36. On turn 35 (Classic Early Jun), prepare for camp (GC-ENERGY-03). *Sources:* JX slides 22:40, 26:30, 26:45; DD 6:15; CD l.2793; DP2 4:54, 14:19; LL Classic Early Jun.
- **GC-PHASE-05: Classic Jul–Dec (turns 37–48)** (high). *Do* buy Grow Up, Shine! first. Fill up to 3 songs with the cheapest ones and stop at 4. From late Classic, save tokens for Senior, Visual and Dance above all (Senior's six friendship songs need Vi 100, Da 80, Pa 54, Co 44, Vo 34, from the costs in §2.6). *Sources:* JX slide 27:20, 28:05; SN 17:28; CD l.2817, 2855; DP2 17:22; DD 6:15.
- **GC-PHASE-06: Senior Jan–Jun (turns 49–60)** (high). *Do* buy all six friendship songs as early as possible, the two +10 % ones first. Target friendship-training effectiveness of +40–50 % entering Senior summer (see §3). Every turn should be a strong training (DP2 12:55). *Sources:* SN 21:53, 23:20; JX slide 29:10; DD 6:44; DP2 17:22–22:09; CD l.2847.
- **GC-PHASE-07: summer camps (turns 37–40, 61–64)** (high). *When* `turn ∈ {35, 59}` (the last June turn) *do* GC-ENERGY-03. In camp:
  1. train rainbows;
  2. with no rainbow, take the facility Light Hello is on (SN 19:40);
  3. with low energy, no good training and no Light Hello, Rest (SN 24:40).

  *Sources:* SN 18:00, 19:40, 24:40; LL Classic Early Jun and Senior summer; MV "Before summer"; GK04 phase 3; CD l.1897.
- **GC-PHASE-08: Senior Jul–Dec (turns 61–72)** (high). Every turn should be a strong training. Reach 16 songs by turn 69 and 18 by turn 71. From turn 69, reserve the token types the remaining songs need (GC-SONG-10). No song saving after the 4th concert (GC-LESSON-10). *Sources:* SN 23:40–26:20; JX slide 11:52, 11:15; JR 50:30–54:46; DP2 27:02; LL Senior autumn.
- **GC-PHASE-09: Finale (turns 73–78)** (high). Three training turns, then the three URA Finale races. Keep buying techniques on every finale turn so no tokens are stranded. Energy has no future value, so take the highest-gain training (subject to GC-TRAIN-10). *Sources:* SN 26:20; JX frames 32:35, 32:40; JR 58:30; GK04 phase 5.

### 2.3 Training choice

**Tier order.** No source gives numeric weights for the whole score. The sources do agree on this ordering, which the scorer must reproduce before any tuning (milestone 3+ autoresearch tunes the weights).

| Phase | Order (best first) | Sources |
|---|---|---|
| Turns 1–4 | most below-orange cards → Wit tie-break | JX 12:45; DP1 5:24; JR 08:20 |
| Scenario start → end of Junior | rainbow/bond training with 3+ cards → card one click from orange → Light Hello on the facility → 2-card training → Wit | DP1 slide 5:50; JX 15:00, 16:20; DD 1:11; LL rule 1 |
| Classic | rainbows (most rainbow cards, best token types) → Light Hello facility → Light Hello outing if energy is needed → Wit → Rest | DP1 8:15; LL rule 1; RS loop 2 |
| Senior | biggest rainbow regardless of stat → Light Hello facility → Speed (dead turn) or Wit (energy) | DP1 10:36; DP2 12:55; MV rule 9 |

- **GC-TRAIN-01** (high). Count tokens in every training's value. A friendship (rainbow) training pays two token types and a normal one pays one. *Reads:* `FacilityRead.performance_gain` (the "+N" preview; two keys on a rainbow), plus NEW `token_badges`. *Sources:* SN 02:20; DP1 Summary 1; JX 07:30; DD 0:09 (JP frame: +18 on two rows vs +14 on one); CD l.2658; on screen in DD 8:10 (Global log: Speed Lv5 paid Passion +18 and Vocal +18).
- **GC-TRAIN-02** (high). *When* the scenario has started and it is still Junior *do* rank: 3+ bond-gaining cards > Light Hello on the facility > 2 bond-gaining cards. Exception: a card one click from orange beats Light Hello (GC-TRAIN-05). JX values Light Hello at about two bond-ups. *Reads:* `bonds`, `bond_fill`, NEW `light_hello`. *Sources:* DP1 slide 5:50, speech 5:40–6:05; JX 15:00–15:30; DD 1:11; LL rule 1.
- **GC-TRAIN-03** (high). *When* Light Hello has not been trained with yet and she is on any non-terrible training *do* take it. The first click gives a mood up and unlocks her token event, and her outings start later. *Reads:* NEW `light_hello`, BOT `lh_clicked`. *Sources:* JX slide 15:05; LL Junior; JR 16:30; V08-TC; GK02 "Light Hello".
- **GC-TRAIN-04** (medium). *When* Light Hello is on a facility *do* add a bonus:
  - her repeat event pays +20 of the lowest token type (plus small Guts/SP);
  - her energy-cost cut applies on friendship trainings.

  The event chance is 45 % per SN 05:40, GK02 and GP "Light Hello". That figure is a presenter claim not seen on screen (low). DD 0:40 and JR 10:30 show the +20 payout but give no rate. *Reads:* NEW `light_hello`, `TurnState.performance`. *Sources:* SN 05:40–06:20; JX slide 15:05 (event contents); DD 0:40; JR 10:30; CD l.2706; GP "Light Hello".
- **GC-TRAIN-05** (high). Rush 1–2 cards (the strongest Speed card first) to rainbow rather than raising all bonds evenly. *When* a card on a facility has `bond_fill` within one training's gain of orange (bond +7 per training, orange at 80, GK01 §4) *do* add a bonus to that facility. JX's example: Speed with one nearly-orange Kitasan beat Wit with 3 cards. *Reads:* `bonds`, `bond_fill`, NEW `bond_types` (the card's specialty, so the bot knows whether orange will rainbow on this facility). *Sources:* JX slide 16:20, 16:40; DD 0:24–1:10; DP2 8:26; DP1 5:50 exception.
- **GC-TRAIN-06** (medium). In Junior, build bonds on the facilities that will rainbow (Speed and Wit in a Speed/Wit deck). Avoid bond clicks on Stamina, Power or Guts unless 4 cards are there or Speed and Wit have none. Guts is a fair early click for its Vi/Da tokens (JX 13:45). *Sources:* CD l.2709 (bond on stats that will rainbow); JX slide 13:45.
- **GC-TRAIN-07** (high). From Classic, take the rainbow. In Senior, take the biggest rainbow whatever its stat; stop balancing Speed, Power and Wit. *Sources:* DP1 slides 8:15, 10:36; DP2 12:55; SN Summary; LL rule 1.
- **GC-TRAIN-08** (high). **Token-colour tie-break.**
  - *When* two trainings score within a small margin *do* prefer the one whose token badge pays a type the next reserved song is short of.
  - *When* a scheduled song needs a few tokens of one type and buying it now pays off *do* take a weaker training that pays that type (SN 24:15: Stamina over Speed to buy Hoppity Sunny Days at once).

  *Reads:* NEW `token_badges`, NEW `scheduled_more` (the "N more" tags), BOT `reserved`. *Sources:* DP1 slide 7:05; SN 24:15–24:40; DP2 23:11; MV rule 5; JR 20:30.
- **GC-TRAIN-09** (medium). Don't click Power unless it is a rainbow or carries a high-value event. Speed training already raises Power. *Sources:* DP1 4:24; SN 06:40.
- **GC-TRAIN-10** (high). **Failure gate.**
  - *When* the sum of the training's stat gains is below 2 × `failure` *do* not take it; take a recovery action (GC-ENERGY-01) instead.
  - Never take a training at ≥ 40 % failure.
  - Milestone 4 takes no failure "gambles": the LL 29 % and MV moderate-failure gambles are noted, not copied.

  *Reads:* `FacilityRead.gains`, `failure`. *Sources:* CD l.2655; GK01 §2 (Erzzy rule); GK04 (hard cap ~20 %); MV Senior autumn (refused 42 %); JR 32:00–34:00 (took a Light Hello outing over a 12 % training); LL rule 11 and caveat.
- **GC-TRAIN-11** (high). Wit is the energy-positive token source (+5 energy, more with Wit friendship-recovery cards on a Wit rainbow). Use it to fund training turns instead of resting. *When* energy is getting low and Wit has cards or a rainbow *do* prefer Wit. *Reads:* `energy`, `FacilityRead(wit)`. *Sources:* SN 02:00, 07:00–07:40; DP2 7:21; MV rule 2; JR 08:20; JX 03:30; GK04.
- **GC-TRAIN-12** (medium). Speed is the main stat. On a dead turn in Senior take plain Speed rather than rest (MV rule 9). Late in Senior, once Speed can't reach about 1,500, move clicks to Wit (DP2 29:06). Gains past 1,200 may be halved; see C-01. *Reads:* `stats`, `caps`, `turn`. *Sources:* SN 06:40; DP2 15:21, 29:06; MV rule 8–9.
- **GC-TRAIN-13** (high). **Token-yield estimate** (fallback when no preview is read): `floor((9 + level) × 1.15^cards + 2 × link_cards)`, with 5 in place of 9 for Wit. About 60 % of rolls give the primary type, 30 % the secondary and 10 % another. Facility types (primary/secondary): Speed Da/Vi, Stamina Pa/Vo, Power Vo/Co, Guts Vi/Da, Wit Co/Pa. Always prefer the on-screen `performance_gain` and the badges over this table: DD 8:10 shows a Speed training paying Pa and Vo. *Sources:* JX slides 06:15, 07:45; SN 01:45 table, 02:25; CD l.2658–2700; GK02. See C-12 for an off-by-one in the card count.
- **GC-TRAIN-14** (high). A facility levels up every 4 uses, and level raises its token yield. In ties, pick the more-trained facility. An early Speed Lv5 is a big boost. *Reads:* `FacilityRead.level`. *Sources:* JX 13:30–14:00; DP2 26:18; GK01 facility level rules; CD l.2591.

### 2.4 Energy, mood, rest and recreation

- **GC-ENERGY-01: recovery order** (high). *When* energy is too low for a good training (GC-TRAIN-10 fails) *do* the first available of:
  1. a Wit training with cards or a rainbow;
  2. a Light Hello outing (Recreation → Light Hello);
  3. an energy technique, only if a high-value training is on the board this turn (GC-ENERGY-07);
  4. Rest.

  Plain Rest is the last resort; count rests per run and keep the count low. *Reads:* `energy`, NEW `recreation` (outings left), lesson shop offers. *Sources:* SN 16:00–16:40; DP1 slide 1:05; JX slide 13:05; LL rule 2; MV rule 2; JR rule 5; RS loop 2.
- **GC-ENERGY-02** (high). A Light Hello outing replaces Rest: it gives energy plus mood (Good → Great in LL; one outing gave 77 energy in JR 36:00; one date choice gives Energy +70 per JX slide 17:45). She has 5 outings (a 5-step Event Progress bar). *Reads:* NEW Recreation dialog, `energy`, `mood`. *Sources:* LL Junior low energy; JR 25:00, 36:00; JX slide 17:45; SN 20:22 frame; GK04.
- **GC-ENERGY-03: pre-camp top-up** (high). *When* `turn ∈ {35, 59}` *do* make sure energy is near full and mood is Great going into camp:
  - take a Light Hello outing, even over two rainbows (LL);
  - unless a double-Wit rainbow is on the board (MV);
  - or Wit friendship, or buy Relaxing Body Massage (+30 energy for 30 of one type, SN 11:25).

  No source gives an exact energy number for "near full". *Reads:* `turn`, `energy`, `mood`. *Sources:* SN 18:00–18:40, 22:40–23:00; LL Classic Early Jun; MV "Before summer"; GK04 phase 3; CD l.1897.
- **GC-ENERGY-04** (medium). *When* in camp with low energy, no good training and no Light Hello *do* Rest. Summer Rest gives +40 energy, mood +1 and cures conditions (GK01 §5). In camp, Rest and Recreation share one button. *Sources:* SN 24:40–25:00; LL Senior summer; DP1 (merged button frame 11:26); DD 8:10 UI notes.
- **GC-ENERGY-05: outing budget** (medium). Use most Light Hello outings in Junior and Classic, keeping 1 (at most 2) for Senior mood drops or energy emergencies (DP2 12:55, 19:07). Hold a date while energy is above 60 % (JX 17:45). Use her last outing before it expires (MV rule 3). SN keeps outings for emergencies and pre-camp. *Reads:* BOT `outings_used`, NEW `recreation.lh_progress`. See C-15.
- **GC-ENERGY-06** (medium). Plain Recreation (no Light Hello) is low priority. *When* mood is below Normal and no Light Hello date is available *do* Recreation. Light Hello repeatedly gives mood: on the first click, from her event, at the date unlock and on each date. *Reads:* `mood`. *Sources:* JX slides 17:20, 17:45; GK04 mood rule.
- **GC-ENERGY-07: energy techniques** (high). Don't buy energy techniques early: they cost 25–35 tokens and slow song cycling. Buy one only when energy is the bottleneck on a high-value turn (Senior summer, or a big rainbow you would otherwise skip). Before camp it is an alternative top-up (SN). Leaving an energy technique unbought in the shop is fine, since lessons don't expire (DD 2:42). *Reads:* lesson shop offers, `energy`, best `FacilityRead`. *Sources:* JX slide 18:45; DP2 11:34, 19:07, 26:18; MV rule 6; JR 23:00; V08-TC; DD 2:42–3:44; SN 18:00. GP "Energy" says to keep them in reserve; see C-11. Costs: Energy +20 for 25, +30 for 30, +40 for 35 (GK02; SN 11:25 Relaxing Body Massage +30 for 30; MV Facial-Slimming Massage +20 for 25 Pa).
- **GC-ENERGY-08** (high). Energy options in events are worth more in this scenario than elsewhere, because energy turns into tokens and bonds. Weight energy above the default in the event scorer. Example: "Tracen Idol" Energy +15 over Passion +20 unless energy is already high (SN 01:45). The "extra training" after-event: take the energy option unless you are about to rest or refill (CD l.2927). *Sources:* JX 25:30–26:00; SN 01:45 table; CD l.2927; GK04.
- **GC-ENERGY-09** (medium). Don't rest or sit at full energy right before a guaranteed energy event. Ending Junior at about 50 % energy is fine, because New Year plus a Light Hello outing refills it (V08-TC). MV went into the Classic New Year at about 45 energy. *Reads:* `turn`, `energy`. *Sources:* V08-TC; GK04 energy rules; MV Classic Late Dec.

### 2.5 Lessons and techniques

- **GC-LESSON-01: the cadence counter** (high for the 2nd–5th periods; disputed for Junior, see C-03). The game doesn't show how many techniques remain before the next song (SN 04:12: the banner in his video is an edit overlay), so the bot keeps **BOT** `techniques_since_song` and `period_song_index` and resets both after every concert. Techniques needed before each song:

  | Period | Sequence | Then repeats | Sources |
  |---|---|---|---|
  | Before 1st concert | **1-2-3-4-4-2-3** (default) | 4-4-2-3 (LL) | SN 04:12; JX slide 10:15; LL cheat sheet; GK02. Alternatives: 1-2-3-4-4-2 (DD 9:40; CD l.2714); 1-2-3-4-4-2-2-3 (JX slide 10:45) |
  | Before 2nd–4th concerts | 2-2-2-4-5-2-2 | 4-5-2-2 | SN; JX 10:15; DD 9:40; LL; CD l.2717; GK02 |
  | Before the Grand Concert | 2-2-2-4-3-2-2 | 4-3-2-2 | SN; JX 10:15; DD 9:40; LL; CD l.2720; GK02 |

  The bot checks its counter against the shop: a song card appearing in the offers marks a song unlock. A mismatch means the bot stops and saves the frame. *Reads:* NEW lesson-shop offers (Songs vs Technique tag), Log tab lines.
- **GC-LESSON-02** (high). *When* the tokens on hand can't pay for every technique still needed to reach the next song **before this concert** *do* buy no techniques; carry the tokens over (the counter resets anyway). Exception: before the Grand Concert, spend everything (GC-END-01). *Reads:* BOT counter, `performance`, `concert_in`, shop costs. *Sources:* DD 9:05–10:58; JX 20:00–20:30; CD l.2723; SN 19:00, 20:40–21:20.
- **GC-LESSON-03** (high). Buy the cheapest technique that advances the counter. Pay with the type you hold most of, never dipping below the reserve (GC-LESSON-04). A technique's own effect matters little. *Reads:* shop costs, `performance`. *Sources:* SN 11:20–11:50; JX slide 18:45; LL rule 5; JR rule 2; DP2 5:57.
- **GC-LESSON-04: reserve check** (high). Before any technique, require `performance[t] − cost[t] ≥ reserved[t]` for every type t. Here `reserved` is the summed cost of the next wanted songs: those on screen or scheduled, plus the next period's priority songs from §2.6. *Reads:* `performance`, NEW `scheduled_more`, BOT `reserved`. *Sources:* JX slide 18:45; DP1 6:49–7:09; V08-TC; MV rule 5; SN 25:40–26:10.
- **GC-LESSON-05: spend order** (high for "Visual last", medium for the rest). When several types could pay, spend Vocal first, then Passion/Composure/Dance, and Visual last. Songs need these totals across the whole Career: Da 252, Pa 201, Vo 150, Vi 275, Co 196. *Sources:* totals in SN 11:50, JX 05:45, DD 4:15 and CD l.2684 (and they match the song table in §2.6 exactly); "protect Da and Vi" in SN 11:20–11:50; Vocal first in DD on-screen 4:45; Dance spendable in DD narration 4:54 (see C-14).
- **GC-LESSON-06** (high, on screen). Learning any offer locks the other two, and the confirm dialog warns about this. Treat every pick as final. This dialog costs tokens, never carats: the carat guard must check it but must not cancel it by reflex. *Reads:* NEW confirm-dialog reader. *Sources:* SN 13:30; DP1 frames 6:15, 9:20; DP2 dialog; DD 8:40; LL screen facts.
- **GC-LESSON-07** (medium). Technique choice:
  - prefer cheap single-type 10-token techniques (DP2 11:34);
  - two-type split techniques help balance colours (JR 28:00);
  - skill-hint techniques only with a surplus type that no reserved song needs (JX 18:45), and not early (DP2 11:34, 21:29), but they are a good end-of-run sink (DP2 30:08).

  Costs seen: basic 10 (+5 stat); intermediate 16 (+8) or split; advanced 24 (+12) (SN 11:25, 15:30; JX 28:30, 32:40; MV Senior costs).
- **GC-LESSON-08** (medium). Technique tiers cost more after each concert (SN 13:40–15:40). Junior techniques cost 10 (DP1 6:15); Senior ones cost 24 for +12 (MV). Cheap Junior techniques are why early lessons are good value (V08-TC).
- **GC-LESSON-09: when to open Lessons** (medium; disputed, see C-04). Default for milestone 4:
  - From token start, open Lessons once per turn when the Lessons button shows its "!" badge.
  - Buy only what passes GC-LESSON-02 and GC-LESSON-04, plus priority songs.
  - Also open it whenever any `performance[t]` is within one training's gain of its cap: tokens over the cap are lost.
  - Schedule priority songs as soon as they show (GC-LESSON-11).

  *Sources (spend steadily):* DP1 slides 6:58–7:20; JR 20:30; MV Junior Early Aug; JR 11:20. *Sources (hold until the concert turn):* SN 10:40–11:00; LL Junior Late Dec.
- **GC-LESSON-10: song saving (holding a song across a concert)** (high that it works; medium on when to use it).
  - *When* a song appears in the shop on or just before a concert turn and it is **not** a friendship-bonus song, **not** an SP song and **not** a Specialty song, and the period already has ≥ 3 songs, *or* it can't be afforded: *do* leave it in the shop and run the concert.
  - Right after the concert, buy it (or schedule it). It counts as the first technique of the new cadence and keeps its old price.
  - Never hold a song after the 4th concert (turn 60): songs can't be bought after the Grand Concert.

  The bot must verify this with a saved fixture before relying on it (DD caveat 5). *Reads:* shop offers, BOT counter, `concert_in`. *Sources:* SN 13:40–15:40, 18:40–19:00, 23:40–24:00; JX slide 24:10; DD 7:56–9:05; LL rule 7; JR 34:30; DP1 7:44 (old price kept); CD l.2726 (works, but generally don't). See C-10.
- **GC-LESSON-11** (high, on screen). *When* a priority song is offered but not affordable *do* Schedule it. The training screen then shows "N more" per type, and a Schedule Notification with a To Lessons button appears once it is affordable; follow it and buy. Scheduled songs count toward the 16-song check (JR 50:30). *Reads:* NEW Schedule dialog, notification popup, `scheduled_more`. *Sources:* SN 14:40, 19:52, 20:49; MV Junior Early Aug; JR 11:20; DP2 HUD notes; GK02 ("reserve").
- **GC-LESSON-12** (high). In Classic (2nd and 3rd periods), stop at 4 songs per period, because the 5th song needs 5 techniques. After the 4th, buy only an energy technique (GC-ENERGY-07) or techniques paid entirely from types no reserved song needs. *Reads:* BOT `songs_this_period`. *Sources:* JX slide 27:20, speech 25:00–27:20; GP "Pattern"; DD 9:40 (few players pass the 4th). Senior's first half is the exception: buy all six friendship songs (GC-SONG-05).

### 2.6 Songs

**Song table** (Global names; costs are Da/Pa/Vo/Vi/Co). Built from SN 16:45, 17:28 and 21:53, JX 10:48–11:15, DP1 0:42, DD 6:44 and CD l.2750–2850. The Da/Pa/Vo/Vi/Co sums of these 21 buyable songs equal the published totals (252/201/150/275/196) exactly. The "Learned x/23" album also includes Make debut! and GIRLS' LEGEND U.

| Period | Song | Mastery (instant) | Concert bonus | Cost |
|---|---|---|---|---|
| 1 | Run n' Run! | SP +22 | Friendship +5 % | Da14 Vi16 Co14 |
| 1 | Full Speed Ahead! Umadol Power☆ | Speed +22 | Friendship +5 % | Da32 Vi12 |
| 1 | Here Comes Our Time | Power +22 | Friendship +5 % | Vo32 Co12 |
| 1 | Zero Is Where the Center Stands! | Speed training +1 | Chain +1 | Da21 Vi21 |
| 1 | Believe in Miracles! | Wit training +1 | Specialty +5 | Pa21 Co21 |
| 1 | Go This Way | Power training +1 | Chain +1 | Vo21 Co21 |
| 1 | Ring Ring Diary | Stamina training +1 | Chain +1 | Pa21 Vi21 |
| 1 | Getaway! Fallin' Love | Guts training +1 | Chain +1 | Da21 Vi21 |
| 2 | Run for Our Dream! | SP gain +2 | Specialty +5 | Pa21 Vi21 |
| 2 | Our Blue Bird Days | Speed training +2 | Specialty +5 | Da21 Vi42 |
| 2 | Hey, Guess What! (name from SN 24:20) | Guts training +2 | Specialty +5 | Da42 Vi21 |
| 3 | Grow Up, Shine! (also written "Grow Up and Shine!") | SP gain +3 | Chain +1 | Da21 Vo21 Co21 |
| 3 | Seven Colors Scenery | Power training +2 | Specialty +5 | Vo21 Co42 |
| 3 | Sunbeam Cheer | Wit training +2 | Chain +1 | Pa42 Co21 |
| 3 | Hoppity Sunny Days♪ | Stamina training +2 | Specialty +5 | Pa42 Vo21 |
| 4 | Precious Treasure Box | Speed +26 | Friendship +10 % | Da42 Vi26 |
| 4 | Fanfare For The Future | Guts +26 | Friendship +10 % | Da26 Vi42 |
| 4 | Present March♪ | Power +22 | Friendship +5 % | Vo22 Co22 |
| 4 | Dream Sky | Wit +22 | Friendship +5 % | Pa22 Co22 |
| 4 | The World's at Our Whim | Stamina +22 | Friendship +5 % | Pa32 Vo12 |
| 4 | Sky-blue Spring | Guts +22 | Friendship +5 % | Da12 Vi32 |
| auto | Make debut! | All tokens +10 | Specialty +5 | free, after turn 4 (JX 11:15) |
| auto | GIRLS' LEGEND U | All stats +10 | Friendship +10 % | free, Senior Early Dec with 18+ songs (JX 11:15) |

Period cost totals (all songs of the period): P1 Da88 Pa42 Vo53 Vi91 Co68 · P2 Da63 Pa21 Vi84 · P3 Da21 Pa84 Vo63 Co84 · P4 Da80 Pa54 Vo34 Vi100 Co44 (summed from the table). Songs left unbought stay in later shops: LL's 2nd-concert shop showed period-1 songs, and MV's 4th-concert shop showed Getaway!, Hey, Guess What! and Hoppity.

- **GC-SONG-01: value by concert bonus, by period** (high on the ordering within each period; see C-08 for the cross-period dispute). Rank a song mainly by its concert bonus: Friendship % > Specialty / SP gain > Chain. Use the instant line only as a tie-break: "+2 Speed training" beats "+22 Power" (DP1 12:00–12:10). In Classic the SP songs come first (GC-SONG-03, GC-SONG-04). *Sources:* DP1 slides 12:00, 12:10; CD l.2729; LL rule 6; MV rule 4; JX 21:00–22:30.
- **GC-SONG-02: period 1 (turns 5–24)** (high). Must-buy: the three friendship songs (Run n' Run!, Full Speed Ahead! Umadol Power☆, Here Comes Our Time); prefer Run n' Run! first (SP). Take Zero Is Where the Center Stands! early when offered (SN 12:20–13:20; CD l.2772). Believe in Miracles! is high value (DP1 0:42). Stamina/Guts training songs are low. *Sources:* SN 16:45; DP1 0:42, 8:53–9:34; JX slide 21:40; DD 5:38–6:05; DP2 3:11; GK02.
- **GC-SONG-03: period 2 (turns 25–36)** (high). Hold Pa 21 and Vi 21 from late Junior and buy Run for Our Dream! on sight, ideally in January. Then buy any missed friendship songs, then Our Blue Bird Days. *Reads:* `performance`, shop. *Sources:* JX slides 22:40, 26:30, 26:45; DD 6:15–6:44; CD l.2793; GK02; RS (Game8 tier list).
- **GC-SONG-04: period 3 (turns 37–48)** (high). Hold Da 21, Vo 21 and Co 21 and buy Grow Up, Shine! on sight. Then Seven Colors Scenery and Sunbeam Cheer; take the Stamina song only if the build needs it. Fill to 3 with the cheapest and keep the rest for Senior. *Sources:* SN 17:28; JX slides 26:45, 28:05; DD 6:15; CD l.2817; GK02; DP2 4:54, 10:11.
- **GC-SONG-05: period 4 (turns 49–60)** (high). Buy all six friendship songs as early as possible, the +10 % pair first, all before Senior summer. DP2 aims for about 5. Visual and Dance gate them: Vi 100 and Da 80 for the six. In Senior, Passion is valuable too, because several of these songs cost Pa (DP2 20:40). *Sources:* SN 21:53, 23:40; JX slide 29:10; DD 6:44–7:05; DP2 17:22–17:42; CD l.2847.
- **GC-SONG-06: period 5 (turns 61–72)** (high). A concert bonus bought now only affects the last 3 turns (JX 30:30), so rank by count, mastery and cost. The goal is the song count: 16 by turn 69 and 18 by turn 71. *Sources:* JX 30:30–30:45; SN 23:40–24:00; JR 52:00; LL rule 8.
- **GC-SONG-07: songs per concert** (high). Buy at least 3 songs before each concert: that is a Great Success (+10 all stats; fewer gives +3). Target 4. *When* `concert_in ≤ 2` and BOT `songs_this_period < 3` and a song is affordable *do* buy it. *Reads:* BOT counter, NEW Concert Info (songs learned). *Sources:* JX slide 25:10, speech 08:30–09:00; GK02; RS (uma.guide); DP1 6:09–6:29; DP2 13:58; JR 15:00; DD 7:13 (Junior: 4–5 songs; Classic/Senior: 3–4).
- **GC-SONG-08: 18 songs** (high). Reach 18 learned songs before Senior Early December (turn 71) and get a Great Success at the Grand Concert. Together these give the special Grand Concert, the gold skill "I Wanna Win with You" and the epithet. Without them you get "On the Way to Our Dream" (SN 21:53). Neither the debut song (SN 23:20) nor GIRLS' LEGEND U (JR 54:46) counts toward the 18. Buy songs during the season, not all on the last turn (LL rule 8). *Reads:* NEW Songs Learned "Learned x/23", BOT `songs_bought`. *Sources:* SN 21:53; JX slide 11:15; DP2 27:02; LL Senior Late Dec; JR 54:46; GP "Scenario gold skills". The count-offset question is C-13.
- **GC-SONG-09: 16 songs by Senior Early November** (high). 16 songs (scheduled ones count, per JR) by turn 69 trigger "Closer Together" and its scenario-link gold option (GC-SKILL-03). *Sources:* JX slide 11:52, speech 30:30–31:00; JR 50:30; GP "Scenario gold skills".
- **GC-SONG-10: Senior November accounting** (medium). *When* `turn ≥ 69` *do* sum the costs of the songs still needed to reach 18 each turn, and never spend those types on techniques. SN lost 2 songs by spending Visual on a technique (1 Vi left, both missing songs needed 21 Vi). DP2 checks the song count in early December. *Reads:* shop offers, `performance`, BOT `songs_bought`. *Sources:* SN 25:40–26:10; DP2 27:02–27:23.
- **GC-SONG-11** (high, on screen). The instant line applies at once; the concert bonus applies after the next concert. So buy priority songs early rather than late, except the deliberate hold in GC-LESSON-10. *Sources:* DP1 11:57–12:38; JX slide 11:45; DP2 6:00 and 14:15 (the confirm dialog says the bonus takes effect after the concert); SN Summary 1.
- **GC-SONG-12** (medium). For stat-training songs, match the deck: Speed and Wit beat Power and Guts. Stamina and Guts songs only if the deck has that card type. *Sources:* DD 7:05; DP2 11:34–12:34; GP "Song priority".

### 2.7 Concerts

- **GC-CONCERT-01** (high, on screen). Concerts fall on turns 24, 36, 48, 60 and 72. Read `concert_in`; on the concert turn the box shows "Concert begins after this turn", and after the Grand Concert it shows FINISHED. Don't hard-code the schedule; a mismatch with §1.3 means stop and save the frame. *Sources:* SN 01:20; DP1 C1 frames; JX slide 08:45; DD 8:10; LL; GK02.
- **GC-CONCERT-02** (high, on screen). On the concert turn the screen offers **Lessons** and **Concert**. Do the lesson step first (GC-SONG-07, GC-LESSON-10, GC-END-01), then Concert → "Ready to start the concert?" → Start. The Grand Concert confirm has a "Skip the Grand Concert cutscene" checkbox and no carat cost: tick it, then Start. *Sources:* SN 19:09, 26:16; JX frame 31:12.
- **GC-CONCERT-03** (high). What a concert pays:
  - stats (+10 all on a Great Success);
  - +50 to every token cap (200 → 250 → 300 → 350 → 400);
  - +10 of each token (+5 more per type for a scenario-linked trainee);
  - 25 SP per song and 5 SP per technique bought since the last concert;
  - it switches on the concert bonuses of songs bought before it.

  The bot sanity-checks token caps against this sequence. *Reads:* NEW `performance_caps`. *Sources:* SN 14:20, 19:00–19:20, 01:45; JX 08:50–09:10; GK02; CD l.2706, 2732; RS (uma.guide); JR 26:20.
- **GC-CONCERT-04** (medium). Before a concert, if a song can't be bought, try to end the lesson step with a song card showing (it keeps its old price; DP1 7:44). Use Concert Info to log hype, songs learned and the friendship/specialty/chain changes (DP1 C2). *Sources:* DP1 7:44–7:55, frames 7:44, 9:15, 10:55; DP2 14:15.

### 2.8 Races

- **GC-RACE-01** (high). Race only career goals. Races pay no tokens, and each one costs a training turn (DD estimates 25–50 tokens of lost income). On a goal turn the game locks the other races. *Reads:* `goal_text`, `goal_turns_left`, race list. *Sources:* SN 00:40, 07:20, 21:00; DP1 9:34–10:16; JX 30:00–30:30; DD 1:24–2:40; DP2 28:00; LL rule 9; MV rule 10; JR rule 6; GK02; GP "Races".
- **GC-RACE-02: fan-goal exception** (medium). *When* the goal is a fan count (for example "Earn 3000 fans") and it will be missed at the current pace *do* enter a race the trainee can win, a G1 if possible. *Reads:* `goal_text`, `goal_turns_left`, NEW `fans`. *Sources:* LL Junior Late Nov (G3 Kyoto Junior Stakes); JR 25:45 (Asahi Hai FS, G1 preferred).
- **GC-RACE-03: unique-skill fan milestones** (medium). 60k fans by Senior Early Feb (turn 51); 70k plus a green Director Akikawa bond by Senior Early Apr (turn 55); 120k by Senior Early Dec (turn 71). Dirt-only trainees: 40k / 60k / 80k. Each level is +170 rating at 3★+ (GK03 §4). *When* a milestone will be missed *do* add the GP `extra_races` entries marked "optional: fans" for this trainee. *When* that race lands on an excellent training turn *do* consider skipping the milestone (JX 29:45). *Reads:* NEW `fans`, NEW `akikawa_bond`, GP `trainees[].extra_races`. *Sources:* JX slide 29:30; GP "Unique skill level-ups"; GK02 (Late Dec; see C-05); GK03 §4.
- **GC-RACE-04: secret events** (medium). Race a non-goal race only when GP `extra_races` names it for a hidden event and the trainee's aptitude is B or better. Example: Summer Maruzensky's Radio Nikkei Sho, which falls on Classic Early Jul, a camp turn; GP says to skip it unless sparks raised her Long aptitude. *Sources:* JX R1; GK02; GP `trainees[].extra_races`.
- **GC-RACE-05** (low). Parse "Place 1st" against "top N" in `goal_text`. For must-win goals, prepare energy and mood ahead. *Sources:* DP2 22:09–22:29.

### 2.9 Skills

- **GC-SKILL-01** (high). Buy skills at the end (after the Grand Concert or on the Career-complete screen) and spend all SP. Exception: hint trimming (buying a hinted skill early to push future hints elsewhere). Use the existing knapsack on `grade_value × aptitude multiplier` (GK03 §9). *Reads:* `skill_pts`, skill list reader. *Sources:* GP "Spend everything"; GK03 §3, §9; SN 26:40; MV End; DP2 31:30; V08-TC (hint trimming); CD l.2900.
- **GC-SKILL-02** (medium). For a rating build, prefer many cheap matching skills over one expensive gold. The knapsack settles it by rating per SP. *Sources:* DP2 31:54–32:14; GK03 §3. GP and MV buy golds first; see C-16.
- **GC-SKILL-03: "Closer Together"** (medium). Senior Early Nov, 16+ songs: five choices, each hinting one skill:
  1. Smart Falcon: Full Tilt / Full Speed!
  2. Mihono Bourbon: Focus / Concentration
  3. Silence Suzuka: Rosy Outlook / Trackblazer
  4. Agnes Tachyon: All I've Got / Come What May
  5. Lane Legerdemain

  The gold version needs that character as the trainee or a deck card; otherwise you get the white one. *When* the event shows *do* pick the choice whose linked character is in the deck or is the trainee. Otherwise pick the hinted skill highest on GP `skills_buy`; otherwise the build's style skill (SN: front-runners can take Focus). Read the exact hint names from the side panel. *Reads:* NEW event-choice reader + side-panel Choices. *Sources:* JX slide 11:52, 30:45–31:10; SN 25:20–25:30; JR 50:30; GP "Scenario gold skills".
- **GC-SKILL-04** (medium). Value SP sources highly; SP is scarcer here than in Trackblazer. Hence the SP songs are buy-on-sight. *Sources:* JX 26:30; DD 6:22–6:44; DP1 4:08–4:49.
- **GC-SKILL-05** (medium). Light Hello's date chain hints See Ya Later! (gold Playtime's Over!). Finishing her chain is worth it; it is another reason to click her. *Sources:* GP "Light Hello"; JX V3; DP2 13:58; GK02.

### 2.10 Events

- **GC-EVENT-01** (high). Use the Skip and Quick buttons; read effects from the side panel's Choices view (CLAUDE.md). *Sources:* DP1 V1; DP2 V1; CLAUDE.md.
- **GC-EVENT-02: Light Hello date invitation** (medium). Take the top option (accept the outing); the bottom option ends her dates. *Sources:* LL rule 4; JR 30:00. See C-17 for how this relates to GC-EVENT-03.
- **GC-EVENT-03: end-of-Junior Light Hello date** (low). Take the bottom option (Energy +21, Guts +12) unless you want the Front Runner or Pace Chaser Savvy hint, or mood isn't Great yet. *Sources:* JX slide 17:20. Only JX gives this; it was seen at 0 LB, so the numbers may differ by limit break.
- **GC-EVENT-04: energy choices** (high). See GC-ENERGY-08. MV took Light Hello's energy option over the shrine energy, and took her stats option when energy was fine (MV Junior Late Dec, Classic autumn).
- **GC-EVENT-05** (low). "Proposal! A New Single": Passion +20 vs Composure +20 (both with Akikawa bond +10). Take the type the reserve is short of. *Sources:* SN 01:45 table.
- **GC-EVENT-06** (medium). Support events can pay tokens (for example Dance +20 in DP1 11:20). Include token gains in event scoring, weighted by shortage. *Sources:* DP1 11:20; DP2 5:15.
- **GC-EVENT-07** (low). The opening Tazuna tutorial: pick "No, I think I'm okay." *Sources:* JX log 13:20.
- **GC-EVENT-08** (medium). New Year events: take energy unless energy is full; then SP. *Sources:* GK04 (Erzzy); MV Junior Late Dec (bottom option, SP, at the year-end event).
- **GC-EVENT-09** (high, on screen). Inspiration in Classic April and Senior April: nothing to click. A green spark can raise caps; re-read `caps` afterwards. *Sources:* SN 17:40–18:00, 22:20–22:40; LL Senior Early Apr; MV Senior spring.

### 2.11 End of career

- **GC-END-01** (high). On the Grand Concert turn (72), before pressing Concert, spend all tokens. Buy every affordable song first (SN 26:10), then techniques: each technique adds +5 SP at the concert, each song +25. *Reads:* `performance`, shop. *Sources:* SN 26:10–26:20; DD 9:40; CD l.2732; GK02; V08-TC; JX F2.
- **GC-END-02** (high). On finale turns 73–78, keep buying any learnable technique every turn. *Sources:* JR 58:30; JX frame 32:40; SN 26:20.
- **GC-END-03** (high). On the Career-complete screen, spend the remaining tokens on techniques, then the SP on skills, before finishing. *Sources:* SN 26:36–26:45; LL URA Finale; MV End; DP2 30:08–31:12.
- **GC-END-04** (low). Keep tokens balanced at the end. An unbalanced stock can leave no offer affordable; spend the over-stocked type first. *Sources:* DP2 30:30–30:52.
- **GC-END-05** (low). With 21 songs before the Grand Concert, a technique can show next to the last 2 songs. In the last ~3 turns, score songs only by instant value. *Sources:* JX 32:30.
- **GC-END-06** (low). Near the end, take Wit to avoid being stuck at low energy on the last three turns. *Sources:* JR 52:00–53:30.

---

## 3. Checkpoint targets

### 3.1 What the runs scored

Stat score = Σ `SST[stat]` (exact table). Residual = final rating − stat score = unique-skill levels + skills. The residual covers the uniques and every skill each run bought with 2,000–2,900 SP.

| Run | Final Spd/Sta/Pow/Gut/Wit | Stat score | Rating (rank) | Residual |
|---|---|---|---|---|
| DP2 Mejiro Ryan (Medium) | 1445/571/1188/513/1028 | 14,628 | 21,342 (UG4) | 6,714 |
| JR Oguri (mostly SR deck) | 1460/399/1118/604/1215 | 15,294 | 21,449 (UG4) | 6,155 |
| LL McQueen (Long) | 1337/1133/964/820/1154 | 16,317 | 22,014 (UG5) | 5,697 |
| MV Grass Wonder (Long) | 1574/446/1179/652/1290 | 17,975 | 23,393 (UG8) | 5,418 |
| JX Oguri | 1607/446/1304/544/1122 | 17,816 | 23,655 (UG9) | 5,839 |
| DP1 Opera O (shown only) | 1575/705/1058/600/1302 | 17,959 | 24,611 (UF1) | 6,652 |
| DD (unnamed, no rating) | 1613/473/1040/602/1255 | 17,238 | — | — |

Every published run is UG or better (RS observation). Nobody uploads S/S+ runs, so the S/S+ targets below are **derived**.

### 3.2 What S and S+ need at the end (derived)

Two residual cases:

- **Run-like residual:** about 5,400 (the lowest observed).
- **Conservative residual:** about 2,950. Built from GK03 numbers: 2,030 SP (the lowest SP spend seen, DP2 31:30) × 1.2 rating/SP (white skills at full price, GK03 §3), plus unique Lv3 × 170 = 510. No source gives a bot's real residual, so this is an assumption to replace with logged runs.

| Target | Run-like residual | Conservative residual | Example line (stat score) |
|---|---|---|---|
| S (14,500) | stat score ≥ 9,100 | ≥ 11,550 | 1200/400/900/400/900 = 9,413 · 1300/500/1000/500/1000 = 11,652 |
| S+ (15,900) | ≥ 10,500 | ≥ 12,950 | 1250/400/1000/450/1000 = 10,803 · 1350/450/1100/500/1100 = 13,056 |

For comparison, GP's per-trainee targets give 14,353–18,236 stat score (median 15,938) on their own. Every GP target line is already S/S+ territory before skills.

### 3.3 Checkpoints by phase

Observed numbers come from the sources. The "S+ floor" column is derived: the needed final stat score divided by the observed checkpoint-to-final multiplier of the runs (EJ ×10.3–10.6 from LL and MV; EC ×2.3–2.6 from JR; pre-summer ×1.7 from DP2; Grand Concert ×1.27 from JR). The runs that produced those multipliers snowballed well, so a weaker run will grow less and the true floors are **higher** than shown. Use these as alarms, not targets.

| Checkpoint | Observed (Spd/Sta/Pow/Gut/Wit → stat score) | Source targets | Derived S+ floor (stat score) run-like / conservative |
|---|---|---|---|
| **End of Junior** (turn 24) | LL 287/338/263/237/273 → 1,587 · MV 426/188/312/194/291 → 1,695 · SN Classic Late Jan 347/318/330/256/289 → 1,858 | Speed 400+, Wit 250–300, Speed and Wit facilities Lv2–3 (V08-UF; GK03 §6) | ~1,000 / ~1,250 |
| **End of Classic** (turn 48) | JR 916/241/648/387/697 → 5,813 (6,588 after techniques) · SN Classic Early Dec 678/514/525/364/429 → 4,342 | ~900 Speed, ~500 in other maxed stats (DP1 slide 10:28; DP2 15:21); Speed 900, Power and Wit 600 (V08-UF) | ~4,000–4,500 / ~4,900–5,600 |
| **Before Senior summer** (turns 56–60) | DP2 Early Jun 1130/500/864/411/740 → 8,482 · SN Late Jun 1126/700/791/456/552 → 8,306 · MV Late Mar 1145/295/750/411/810 → 7,896 · DP1 Late Apr 1062/491/781/448/542 → 7,196 · LL Early Apr 815/914/598/544/629 → 7,480 | ~1,200 Speed (DP2 15:21), Wit 800, Power 800 (V08-UF) | ~6,100 / ~7,500 |
| **Grand Concert** (turn 72) | JR 1357/325/1003/504/1056 → 12,070 | — | ~8,250 / ~10,200 |
| **Final** | §3.1 | GP per-trainee `targets` | 10,500 / 12,950 |

**Friendship-training effectiveness (FTE), specialty and chain** (Active Concert Bonuses / Concert Info):

| When | Observed | Source targets |
|---|---|---|
| After 1st concert | +10 % (DP1 7:44, 4 songs; DP2 6:00); SN +5 %, Specialty +10, Chain Lv2 (04:30) | ≥ +10 % (DP2 3:11). 2 of the 3 Junior friendship songs = +10 % is runnable (DD 5:38) |
| After 2nd concert | +15 %, Specialty +15, Chain Lv1 (DP2 14:15, 7 songs) | — |
| Early Senior | +15 %, Specialty +25, Chain Lv2, 10 songs (DP2 18:45) | — |
| After 4th concert (Senior summer) | SN +40 %, Specialty +25, Chain Lv5 (22:30); DP1 good run +35 % (16 songs) vs bad run +20 % (13 songs, Mild Hype) (10:55, 9:15); DP2 +40 % (22:00); JX 35 % ("far from ideal") | ~45 % (DD 11:26; JR 43:20; DP1 10:36, his own high-roll number); +50 % strong, +40 % works, +30 % weak (DP2 21:01); 30–35 % OK (JR 43:20) |
| End | JX +65 %, Specialty +30, Chain Lv5 (32:30) | — |

**Songs** (bought, excluding Make debut!): ≥ 3 per concert, target 4 (GC-SONG-07). Seen: 4 at the 1st concert (DP1 7:44), 5 (JR 26:20); 7 total by the 2nd concert (DP2 14:15; SN shows 7/23 at Classic Late Jan, whose count may include the debut song); 16 at the 4th concert (DP1 good run; SN 23:20); 18 by Senior Early Dec (DP2 27:02; JR 54:46). Planned path: 4 + 4 + 4 + 4–6 + 2–4 → 16 by turn 69 and 18 by turn 71.

**Token caps:** 200 / 250 / 300 / 350 / 400 by period (SN frames; DP2; DD 9:15; JX 29:20).

**SP seen:** 1,592–1,742 by Senior Late Jun (DP1 9:20; SN 22:56); 2,092–2,148 by Senior Sep–Nov (DP1 11:51; SN 25:20); 2,030–2,914 to spend at the end (DP2 31:30; MV End).

---

## 4. Restart and abandon signals (owner decisions)

The sources' presenters restart weak runs freely.

**Owner's policy (2026-11-13): "keep playing; if it's a really bad start, then restart."** Every signal in the table below is logged with its frame, and the bot keeps playing. A restart is reserved for a *really bad start*. The thresholds are Claude's reading of that policy, as owner-overridable config defaults:

- **GC-RESTART-01:**
  - **When:** only at the 1st concert (turn 24) or earlier. After turn 24 the bot always plays the career out: the TP is already spent, and two runs (LL, JR) recovered from early shortfalls.
  - **What counts as really bad:** at least two of these three at turn 24:
    - (a) 0–1 of the three Junior friendship songs owned;
    - (b) no consistent rainbow by the end of Junior, i.e. no card at orange or max bond;
    - (c) Speed and Wit facilities both still Lv1.
  - A single signal is not enough.
- **GC-RESTART-02:** a restart goes through the career menu's give-up path, with the same carat check as every confirm. Giving up costs no carats; the next career's TP is allowed. The give-up step is a commit edge that only this policy may open. Path-finding never uses it.
- **GC-RESTART-03:** after 2 restarts in a row for the same trainee, the bot keeps playing the third career whatever its start, and notifies the owner. This stops a TP-burning loop.
- **Checking the thresholds:** the restart count and each restart's signals go in the run DB, so the thresholds can be checked against real outcomes.

| Signal | Check (reads) | Sources | Counter-evidence |
|---|---|---|---|
| Fewer than 3 songs (only 2) bought by the 1st concert | BOT `songs_this_period` at turn 24 | DP1 7:30 (restarts) | JR rule 8 (don't abandon over quotas); LL bought few songs before concert 1 and reached UG5 |
| 0–1 of the three Junior friendship songs by the 1st concert | BOT owned-song set | DD on-screen 6:10 (end the run), 10:58–11:26 | DD itself says 2 of 3 is runnable |
| Friendship songs don't show up with enough tokens before the 1st concert | shop history | JX 22:00–22:30 (min-maxers restart) | GC-SONG-03 (buy missed ones in Classic; MV accepted missing one) |
| No consistent rainbow by the end of Junior | count of turns with ≥ 1 rainbow card | DP1 slide 8:41 (run is dead) | — |
| FTE below +10 % after the 1st concert | NEW `fte_pct` | DP2 3:11–3:54 | — |
| No +10 % friendship song and no SP song before the second summer | owned-song set at turn 60 | DP1 9:13 (weak run) | — |
| SP songs missed in Classic | owned-song set at turn 48 | DD 10:58–11:26 | V08-TC (missing the SP song a few turns is ~16 SP, not run-ending) |
| Speed short of ~900 at the end of Classic | `stats.speed` at turn 48 | DP2 15:21–15:41 (commonest reason runs miss UG); DP1 slide 10:28 | Aimed at UG, not S |
| Facilities still Lv1 late in Junior; bonds not orange by Classic summer; restart only before ~turn 24 | `FacilityRead.level`, `bonds` | GK04 "When to restart" | — |
| No Fast Learner from a hint | — | MV Classic spring ("may as well restart", then continued to UG8) | MV continued and finished UG8 |

---

## 5. Conflicts between sources

| # | Topic | Side A (sources) | Side B (sources) | What settles it | Playbook default |
|---|---|---|---|---|---|
| C-01 | **"Gains over 1,200 halved"** | The game's lesson/song confirm dialog says attribute gains above 1,200 are halved (on screen: DP1 9:20; DD 8:40 notes; DP2 dialog; LL screen facts). GK02 repeats "gains above 1200 are halved". V08-UF: blue tokens after 1,200 Speed are weak. JX: 1,600 shown acts like ~1,400 | GK03 §2: the **rating** doesn't halve stats above 1,200, only races do. GP "Caps": the race effect above 1,200 is halved but the displayed stat (used by rating) is not. MV: gains halved, but the stat still counts fully for rating | **On-screen test:** buy a fixed +12 technique, or train, on a stat at ~1,190 and at ~1,210, and compare the preview and the Log line with the actual change. **master.mdb:** Grand Concert scenario tables. **Rating check:** the final stat score from SST plus skills should equal the rating screen | Assume displayed gains above 1,200 are halved (the game says so) and that the displayed stat counts in full for rating. The scorer values a point past 1,200 at its SST value but expects half the raw gain |
| C-02 | **When to spend tokens** | Spend steadily, never hoard; saving risks three same-colour techniques locking you out (DP1 6:58–7:20); spend as soon as learnable to see which colour you are short of (JR 20:30); roll the shop to reach an energy lesson (DD 3:24) | Save: bank all of Junior and buy at the 1st concert (SN 10:40); never buy techniques that can't reach a song before the concert (DD 9:05; JX 20:00; CD l.2723); carry tokens at max hype (V08-TC); GP "Pattern": stop after the 4th song | **Test runs** comparing the two (agenthub A/B), measured by songs per concert and tokens wasted at cap | GC-LESSON-09 hybrid: open each turn; buy only what reaches a song this period and passes the reserve; never sit at a cap |
| C-03 | **Junior lesson cadence** | 1-2-3-4-4-2-3 (SN 04:12; JX slide 10:15; LL cheat sheet; GK02) | 1-2-3-4-4-2 (DD 9:40, a fan doc; CD l.2714, unsure past the 6th) / 1-2-3-4-4-2-2-3 (JX slide 10:45) | **On-screen:** count techniques per song unlock in the Log tab during a Junior period; a fixture per unlock. **master.mdb:** Grand Concert lesson/song tables | 1-2-3-4-4-2-3; verify the counter against the shop and stop on a mismatch. Only the first 4–5 entries matter in practice |
| C-04 | **Junior: don't open Lessons vs spend as soon as learnable** | Don't open Lessons until the 1st-concert turn; bank to the cap (SN 10:40–11:00; LL first lessons at Junior Late Dec) | Spend as soon as learnable (JR 20:30); open and schedule a song mid-Junior (MV Junior Early Aug; JR 11:20 pre-debut); spend steadily (DP1 6:58) | **Test runs:** songs at concert 1 and Junior tokens lost at cap | GC-LESSON-09: open from token start, buy only counter-advancing techniques that reach a song before turn 24, schedule priority songs |
| C-05 | **Last fan milestone** | Senior **Early** Dec, 120k (dirt 80k) (JX slide 29:30; GP "Unique skill level-ups") | Senior **Late** Dec (GK02 header; GK03 §4) | **master.mdb** (unique-skill level conditions) or an on-screen check of when the level-up event fires | Use Early Dec (turn 71) as the safe deadline |
| C-06 | **2 vs 3 Speed cards** | Growth-based: ≥ 15 % Speed → 2, below → 3 (DP1 2:25–3:30, 2 Speed + 3 Wit best at 20 %; JX 03:10; JR setup; V08-TC; CD l.2533) | Always 3 Speed + 2 Wit (GP "Standard"; DP2 D5/D6 offers both). SN: 2 Speed + 2 Wit + flex; 3 + 2 fine if growth suits | **Test runs** per trainee; the owner's actual cards | Growth-based (GC-DECK-02); the deck is the owner's call in milestone 4 |
| C-07 | Scenario start turn | Tokens/lessons from turn 5 (JX 12:45; frames show tokens 10/200 with "Concert in 19" = turn 5 in DP1 5:50, DP2 3:15 and JX 13:20) | "Turn 8" when Light Hello arrives and the scenario starts (SN 10:00; DP1 5:50 speech; DP2 2:46; JR 09:30 "about turn 8") | **On-screen:** the turn `concert_in` first appears and Light Hello first appears on a facility | Tokens from turn 5; treat "turn 8" as when Light Hello is usually first seen. Key everything on `concert_in` being readable |
| C-08 | Song priority across periods | SP songs first (GP "Song priority"; DD 11:40–11:48: SP > friendship > stat) | Friendship songs first (DP1 12:00; LL rule 6; MV rule 4; CD l.2729; JX Junior; V08-TC) | Mostly a non-conflict: each period's pool differs (§2.6). Settle the rest by A/B test runs | Per-period lists (GC-SONG-02…06). Friendship songs are always top in period 1 and period 4; the SP song is top in periods 2 and 3 |
| C-09 | Specialty vs stat-gain songs | Specialty over instant stat (DP2 6, 11:34; DP1 12:10 bottom line first) | Speed/Wit gain over Specialty (LL rule 6; GP "Song priority": stat gain > specialty) | A/B test runs | Concert bonus first (GC-SONG-01); stat-gain songs win only when they match the deck's main stats |
| C-10 | When to hold a song across a concert | Always once hype is full, except friendship songs (SN 13:40–15:40) | Only weak-bonus or unaffordable songs (JX 24:10); generally don't, because you lose the bonus (CD l.2726); a fan trick to test first (DD 7:56) | **On-screen fixture** that the shop offer persists across the concert and that the counter starts at 1 | GC-LESSON-10 (only non-priority or unaffordable songs; never after turn 60) |
| C-11 | Energy techniques | Keep in reserve to skip Rest, especially before camp (GP "Energy"); buy Relaxing Body Massage before camp (SN 18:00); hold in the shop for a big turn (DD 2:42) | Avoid early; it slows cycling (JX 18:45); avoid unless desperate (JR 23:00); rest instead early (V08-TC); only Senior summer (MV) | Test runs | GC-ENERGY-07: only on a high-value turn when energy is the bottleneck, or pre-camp |
| C-12 | Token formula card count | SN 01:45 table: Lv1 with "1 card" pays 10 | JX/CD/GK02 formula `(9+L)×1.15^cards` gives 11.5 for 1 card; the table matches the formula with cards − 1 | **On-screen:** log `performance_gain` against head count for 20+ trainings | Use the on-screen preview; the formula is a fallback only |
| C-13 | What counts toward 18 songs | Debut song excluded (SN 23:20); GIRLS' LEGEND U excluded (JR 54:46); album shows "Learned x/23" | Unclear whether "Learned x/23" includes Make debut! (SN 7/23 at Classic Late Jan) | **On-screen:** read the album right after Make debut! and after the first purchase | Track BOT `songs_bought` (purchases only) and target 18; cross-check with the album |
| C-14 | Which token type to spend first | Vocal (DD on-screen 4:45; totals: Vo 150 is the lowest) | Dance (DD narration 4:54); Pa/Vo/Co (SN 11:20) | The reserve check (GC-LESSON-04) settles it each turn | Vo → Pa/Co/Da → Vi, always subject to the reserve |
| C-15 | Light Hello outing budget | Spend most in Junior/Classic, keep 1–2 for Senior (DP2 12:55) | Save outings for energy emergencies and pre-camp (SN 25:00); hold while energy > 60 % (JX 17:45) | Test runs (rests per run, energy wasted) | GC-ENERGY-05 |
| C-16 | Skill buying | Golds first (GP "Skills to buy"; MV End) | Avoid expensive golds; buy cheap matching whites (DP2 31:54; GK03 §3) | The knapsack on rating/SP (GK03 §9) decides per case | Knapsack |
| C-17 | Light Hello date choices | Always the top option, since the bottom ends her dates (LL rule 4) | End-of-Junior date: bottom option, Energy +21, Guts +12 (JX slide 17:20) | **On-screen:** these are probably different events (an invitation vs a date's reward choice); read the event title | Invitation → top; date reward → GC-EVENT-03 |
| C-18 | Light Hello vs a 2-card training | Light Hello beats a 2-friend training after turn 8 (DP1 5:50) | Light Hello ≈ 2 bond-ups; a 3+ bond training beats her (JX 15:00) | Not a real conflict | GC-TRAIN-02 |
| C-19 | Bond focus vs spread | Rush 1–2 cards (JX 16:20; DD 0:24; DP2 8:26) | Spread bonds evenly, most non-orange cards (GK04 phase 1; general practice) | Test runs | Focus on near-orange cards (GC-TRAIN-05), head count otherwise |
| C-20 | Speed 1,600 | Push Speed toward 1,600 (GP "What that means"; MV: max Speed would have meant UG9; JX reached 1,607) | 1,600 isn't needed (DP1 11:37); don't chase it on a weak account (JX "gains halved" note) | C-01 test; logged runs | Speed first, with no special push past ~1,500 once gains halve (GC-TRAIN-12) |
| C-21 | Light Hello required? | Mandatory (SN, DP1, JX, DP2, LL, MV, GP) | Not required, UG5 without her (JR); the R version is serviceable (CD l.224) | — | GC-DECK-01 warns but doesn't block |
| C-22 | Light Hello's energy cut | 30 % less energy on friendship training (SN 05:40) | "30-point" cut (JX D3 slide 06:15, translated) | **On-screen:** compare the energy cost of a rainbow training with and without her | Treat as a discount; use the read energy preview when available |

---

## 6. New screen readings needed (for perception work)

Ordered by how many rules depend on them. Field names are proposals for `state.py`.

| # | Reading | Where | Proposed field | Rules that need it | Seen at |
|---|---|---|---|---|---|
| 1 | **Token badges** above each training button (1–2 of Da/Pa/Vo/Vi/Co) | Training screen | `FacilityRead.token_badges: tuple[str, ...]` | TRAIN-01, -08, -13; LESSON-04 | SN 02:25 and frames 10:05, 19:45, 24:55; DP1 12:45; JX 29:20; DP2 HUD |
| 2 | **Lesson shop**: 3 cards, each with kind (Technique green / Songs purple), title, instant line, concert-bonus line, cost per type, "Learnable!" and "Scheduled" tags; plus the token row and the Full Stats / Concert Info / Back buttons | Lessons screen | `LessonOffer{kind, name, instant, concert_bonus, cost: dict[PERF,int], learnable, scheduled}` ×3 | All LESSON, SONG and END rules | SN 11:25, 12:15, 15:05; DP1 6:15; JX 21:40, 28:30; DP2 11:30; DD 9:55 |
| 3 | **Light Hello on a facility** (her portrait on the right column) and **support-card type per bond bar** | Training screen | `FacilityRead.light_hello: bool`, `FacilityRead.bond_types` | TRAIN-02, -03, -04, -05; PHASE-07 | DP1 HUD notes; JX 15:05 |
| 4 | **Token caps** and the **"N more"** tags for scheduled songs | Left Performance Points panel | `TurnState.performance_caps`, `TurnState.scheduled_more: dict[PERF,int]` | LESSON-04, -09, -11; CONCERT-03; TRAIN-08 | SN 10:05, 17:35; DP1 9:58; DP2 HUD |
| 5 | **Active Concert Bonuses** (FTE %, Specialty, Chain Lvl, active songs) and **Concert Info** (concert name, hype, total songs learned, current ▶ after) | Popups from "Concert Bonuses (i)" and Lessons → Concert Info | `TurnState.fte_pct`, `specialty_bonus`, `chain_lvl`, `songs_learned` | §3 checkpoints; §4 signals; SONG-07, -08 | SN 04:30, 17:22, 23:25; DP1 7:44, 9:15, 10:55; JX 32:30; DP2 14:15, 18:45 |
| 6 | **Hype level** badge (Mild Hype, Great Hype MAX, Special Hype, plus the Beginner/Bronze tiers per LL) | HUD above the PP panel | `TurnState.hype` (enum) | SONG-07, -08 | SN 17:19; DP1 9:58; JX 30:45, 31:12 |
| 7 | **Songs Learned** album, "Learned x/23" | Hype (i) button | `TurnState.songs_learned` | SONG-08, -09; C-13 | SN 17:20–17:25 |
| 8 | **Learn confirm dialog**: item, Points Left Over, stat preview, the halving note, the "other 2 options" warning, Cancel / Learn; the carat guard must not fire on it | Popup | `LearnConfirm{name, left_over, preview}` | LESSON-06; C-01 test | SN 13:30, 16:45; DP2 6:00, 16:15; DD 8:40 |
| 9 | **Schedule dialog**, "Scheduling Complete" popup, **Schedule Notification** (Close / To Lessons) | Popups | screen classes | LESSON-11 | SN 19:55, 20:48, 20:49 |
| 10 | **Concert turn screen** (Lessons + Concert buttons, the "Concert begins after this turn" box), the concert confirm with the **skip-cutscene checkbox**, GREAT SUCCESS / Grand Concert banners, "FINISHED" | Career turn, popups | `TurnState.concert_turn: bool`, screen classes | CONCERT-01, -02; END-01 | SN 19:09, 26:16, 26:30; JX 31:12; DP2 28:00 |
| 11 | **"Closer Together"** event: 5 choices with character chibis and the side-panel hint names | Event screen + side panel | event reader with choice→hint mapping | SKILL-03 | SN 25:20; JX 30:45 |
| 12 | **Recreation dialog**: Light Hello row with friendship gauge and the 5-step Event Progress; the merged "Rest & Recreation" button in summer | Recreation popup / home | `RecreationRead{lh_available, lh_progress}` | ENERGY-01, -02, -05 | SN 20:22; DP1 11:26; DD 8:10 |
| 13 | **Lessons button badges**: red "!" (something learnable) and the "Scheduled" tag | Career home | `TurnState.lessons_badge` | LESSON-09 | JX 30:45; DD 8:10; DP1 HUD |
| 14 | **Fans** count and the **Director Akikawa bond** colour | Race list / Career Profile; side panel | `TurnState.fans`, `akikawa_bond` | RACE-02, -03 | JX 30:20; DP2 28:00 |
| 15 | **Log tab** lines (Lessons header: "Learned the song …", "Learned <technique>", "X went up by N", token gains per training) | PC side panel | log parser | Cross-check for every purchase and the cadence counter (LESSON-01) | DP1 11:55; JX 15:58; DD 8:10 |
| 16 | **Event text with token payouts** (for example "Dance went up by 20"), and the Light Hello date / Tracen Idol / Proposal! A New Single choices | Event screen + side panel | existing event reader + PERF parsing | EVENT-02…06 | DP1 11:20; SN 01:45 |
| 17 | **"Connecting"** overlay (top right) | Any | treat as a wait state | all | DP1 8:33; DD 10:45; DP2 |
| 18 | **Gold / Platinum / Silver pill** above the stats (meaning unknown) | Career home | capture a fixture, don't use yet | — | DP1 9:58, 11:26; DD 8:10; JX 30:45 |
| 19 | **Goal text** parse: "Place 1st" vs "Place top N", "Earn N fans" | Existing `goal_text` | parsed fields | RACE-02, -05 | DP2 23:30, 25:45 |
| 20 | **Deck / Career Profile** (cards, LB, scenario-link tags) | Side panel Career Profile | pre-run check | DECK-01…05 | JX 33:45; DP2 17:05 |

Overlays in the videos (cadence banners, "SONG SAVING" cards, drawn circles) are editing, not game UI. Don't cut templates from them (SN "What a screen-reading bot must recognise").

---

## 7. Where the owner's trainee guide (GP) differs from the videos

| Topic | GP says | Videos / runs say | Note |
|---|---|---|---|
| **Speed target** | 1,600 for 75 of 115 trainees, 1,500 for the other 40 ("Stat targets": floors Speed 1,500 / Power 1,000 / Wit 1,000) | 1,600 not needed (DP1 11:37). Final Speed in the runs: 1,337 (LL), 1,445 (DP2), 1,460 (JR), 1,574 (MV), 1,607 (JX). Three of five UG runs ended below GP's 1,500 floor | S/S+ doesn't need GP's Speed: §3.2's conservative S+ example uses 1,350 Speed |
| **Stamina** | Medium 800, Long 1,000 (32 trainees at 1,000), Mile 650; "never under Sprint 450 / Mile 650 / Medium 800 / Long 900" | MV Long Grass Wonder finished on 446 Stamina with Superior Heal and no Stamina card, and won the URA Finale; DP2 Medium Ryan 571; JR Mile/Medium Oguri 399; LL Long McQueen 1,133 (with Super Creek). CD stat goals: Medium 700–900, Long 1,000 | GP's Stamina is the racing minimum (Game8). For rating, Stamina points are cheap below 1,000 (SST), so the bot should hit goal-race needs first and not over-train Stamina |
| **Guts** | 500 for all 115 | Runs: 513–820. CD Mile 600–800 | GP is lower than every run; fine for rating |
| **Wit** | 1,000 (85 trainees) / 1,100 | Runs 1,028–1,302. CD: 1,200 for Mile and Medium. DP2 blames UG4 on low Wit; V08-UF wants ~1,100 Wit for UF | GP is at the low end of observed values |
| **Stat targets vs runs** | GP's targets alone score 14,353–18,236 (median 15,938, "S+ before skills") | Runs' final stat scores 14,628–17,975 | Comparable totals, but the runs put more into Speed/Wit/Power and less into Stamina than GP's Long lines |
| **Deck** | "Standard": 3 Speed + 2 Wit + Light Hello; Medium/Long swaps one for a Stamina card | Growth-based 2 or 3 Speed (C-06) | GP's own per-trainee decks don't always follow "Standard": Summer Maruzensky's main deck lists Tachyon, Kitasan, Mr. C.B., Bourbon, Fine Motion and Light Hello |
| **Song priority** | SP songs > friendship > stat gain > specialty > chain | Friendship first in Junior and Senior; SP first in Classic (C-08); specialty above stat gain (DP2) | Per-period lists (§2.6) |
| **Song pattern** | "Learn 4 songs every half-year… stop after the 4th song each half" | Senior first half: buy all six friendship songs (SN 21:53; CD l.2847; JX 29:10; DP2 ~5) | Following GP literally would skip 2 friendship songs in Senior; GC-SONG-05 overrides it for period 4 |
| **Cadence** | Junior 1-2-3-4, later halves 2-2-2-4 | Same first four entries; the videos add the later entries (C-03) | Consistent |
| **Energy techniques** | Keep them in reserve to skip Rest turns, especially before camp | Mixed (C-11) | GC-ENERGY-07 |
| **Fan milestones** | 60k / 70k / 120k by Early Feb / Early Apr / **Early Dec** | JX agrees (Early Dec); GK02/GK03 say Late Dec (C-05) | Use Early Dec |
| **Extra races** | 80 of 115 trainees have 2–8 `extra_races` (fans or hidden events) | Every source says race goals only; each race is a lost token turn (DD 2:18; DP1 9:34) | Only take GP extra races when the fan milestone would otherwise be missed (GC-RACE-03), never "just because" |
| **Light Hello** | 45 % chance of +20 lowest type; "best from 2LB (10 % Training Effectiveness)" | The 45 % is in SN and GK02 too, but no frame confirms it; nothing in the videos about LB levels except LL (SSR even at 0 LB) | Treat as low confidence until logged |
| **1,200 halving** | Race effect halved; the displayed stat counts | In-game text says gains are halved (C-01) | Both may be true |
| **Spend everything** | Spend all PP and SP at the end | All sources agree (GC-END-01…03) | Consistent |

---

## Appendix: bot-side counters this playbook assumes

| Counter | Reset | Used by |
|---|---|---|
| `techniques_since_song`, `period_song_index` | each concert | LESSON-01, -02 |
| `songs_this_period`, `songs_bought`, owned-song set | per concert / never | SONG-07, -08, -09; §4 |
| `reserved: dict[PERF,int]` | recomputed each turn | LESSON-04, TRAIN-08 |
| `lh_clicked`, `outings_used` | per Career | TRAIN-03, ENERGY-05 |
| `rests_used` | per Career | ENERGY-01 (logged metric) |
| signal log (§4) | per Career | owner review |
