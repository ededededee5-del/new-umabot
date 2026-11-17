# Champions Meeting 22 (Aquarius Cup): team advice, 2026-11-17

Advice for the owner only. Nothing here enters CM: the bot has no CM automation and this document adds none.

**Race:** Tokyo Dirt 1600 m, left-handed, soft, snow, winter (February Stakes). uma-skill-tools course id **10611**
(`tools/sim/uma-skill-tools/data/course_data.json`: raceTrackId 10006, surface 2 = dirt, distance 1600).

## Recommendation

**El Condor Pasa (Pace Chaser, the ace) + Grass Wonder (speed Debuffer, Late) + Agnes Tachyon (speed Debuffer, Pace).**
Swap Tachyon for **Nice Nature** (stamina + speed Debuffer, Late) if Tachyon's build doesn't get her card-hinted
debuffs (her own kit's debuffs are Medium-only, see below). Upgrade path if 7★ of pink Dirt sparks can be borrowed:
**Maruzensky (Front Runner)** instead of Pasa, for the stronger Front + 2 Debuffers shape.

## Sources and dates

| Source | What | Date |
|---|---|---|
| uma.moe CM data (Hakuraku sims), via `docs/research/2026-11-16-community-sites.md` | field share, win %, team win %, team shapes | snapshot 2026-11-16 |
| uma.guide "Aquarius Cup (CM22)" guide (`/guides/cm22-guide`) | course facts, accel/velocity skill picks, stat line, recommended umas | page last updated 2026-11-10, read 2026-11-17 |
| uma.guide Grand Concert guide (`/guides/grand-concert`) | shop skill hints follow A+ Style/Distance aptitudes; scenario gold hints | read 2026-11-17 |
| Erzzy's Global reference document (`docs/reference/umamusume-global-reference-document.txt`) | pink spark star costs, debuff build notes | owner's copy, 2026-11-13 |
| Repo data: `data/roster.json`, `data/owned_trainees.json`, `data/owned_supports.json` (in-game 2026-11-16), `data/sim/trainee_skills.json`, `data/sim/support_cards.json` (master.mdb) | aptitudes, kits, support hints | 2026-11-15/16 |
| uma-skill-tools `gain.ts` via `tools/cm_skill_check.py` | length gains below | run 2026-11-17 |

Fresh uma.moe CM numbers could not be fetched: the CM Data page loads `https://hakuraku.moe/api/simdata/...`, and
`hakuraku.moe` is not an allowed host for this session (proxy refused the connection). uma.moe's own API needs an API
key or browser proof. The 2026-11-16 snapshot below is the only win-rate data used.

## Why this team (uma.moe snapshot, 2026-11-16, 12,457 players)

| Team shape | Team win % |
|---|---|
| Front Runner + 2 Debuffers | 51 |
| Pace Chaser + 2 Debuffers | 43 |

| Owned uma (original outfit) | Role in snapshot | Field share % | Team win % |
|---|---|---|---|
| Grass Wonder | Debuffer | 7.7 | 43.9 (best of all listed) |
| Agnes Tachyon | Debuffer | 2.9 | 42.8 |
| Nice Nature | Debuffer | 3.0 | 35.9 |
| El Condor Pasa | Pace Chaser | 3.9 | 22.9 (win 9.0) |

- The owner has no Dirt-native Front Runner (Copano Rickey, Smart Falcon not owned). Pasa is the only owned trainee
  with Dirt B, Mile A and Pace A, so she is the cheapest real racer. uma.guide names her among the easy-to-train Pace
  Chasers for this CM, with a lower ceiling than Front Runners.
- Two Debuffers fits the two best shapes in the snapshot, and the owner already has the three meta Debuffers.
  Grass Wonder and Tachyon have the highest team win % of the three.
- Meta threats to aim debuffs at (snapshot field share): Agnes Digital End 8.4 %, Copano Rickey Front 8.3 %,
  Taiki Shuttle Pace 7.4 %, Smart Falcon Front 5.8 %, Oguri Cap End 3.2 %. So: Front Runners and End Closers first,
  Pace Chasers next.

## Dirt aptitude: problems and fixes

Aptitudes from `data/roster.json` (owned cards):

| Trainee | Dirt | Mile | Front | Pace | Late | End |
|---|---|---|---|---|---|---|
| El Condor Pasa [El☆Número 1] | **B** | A | E | A | A | C |
| Grass Wonder [Stone-Piercing Blue] | **G** | A | F | A | A | F |
| Agnes Tachyon [Tach-nology] | **G** | D | E | A | B | F |
| Nice Nature [Poinsettia Ribbon] | **G** | C | F | B | A | D |
| Maruzensky [Hot☆Summer Night] (upgrade path) | **D** | A | A | E | G | G |
| Haru Urara [Bestest Prize ♪] (side option) | **A** | B | G | G | A | B |

**Pink spark cost** (Erzzy, Mechanics > Raising Aptitude): at career start the stars of one pink type summed over
parent + grandparents raise that aptitude by 1 rank for 1★, 2 ranks for 4★, 3 for 7★, 4 for 10★ (max 4 ranks; more
only at an Inspiration proc). Pink spark proc odds at Inspirations are low (1/3/5 % base per 1/2/3★,
`docs/reference/game-knowledge/06_inheritance_and_skills.md`).

**What the aptitude costs** (gain.ts `-S`, same uma as below, Pace, soft; lengths vs. Dirt A, 20 samples, seed 1):

| Dirt | S | A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|---|---|
| lengths | +0.75 | 0 | −1.81 | −3.90 | −6.53 | −14.39 | −26.41 | −59.97 |

Surface aptitude scales acceleration (S 1.05 … G 0.1, `05_race_mechanics.md`), and soft dirt also takes 100 Power
(`ToolCLI.ts` GroundPowerModifier), so the gap grows on this track.

- **Pasa: B → A needs 1★ pink Dirt** in the legacy (any parent or grandparent). Worth ~1.8 lengths. Also needed so the
  Grand Concert shop offers Dirt hints (uma.guide: shop hints follow A-or-better aptitudes; the CM22 guide points to
  the Dirt hint pool for Forward, March!). Her career goals are turf, so Dirt aptitude doesn't affect the career.
- **Maruzensky: D → A needs 7★ pink Dirt** (e.g. 3★ + 3★ + 1★ across the six ancestors). Only worth it with borrowed
  Dirt parents (uma.moe Parent Finder, spark code 12xx, needs the owner's browser).
- **Debuffers stay at G.** The 10★ maximum only reaches C (still −3.9 L), and they don't need to finish well: their
  debuffs mostly need `order_rate>50` (back half), which a slow G-dirt runner meets. Erzzy notes bad-aptitude
  debuffers (Urara on turf) are used on purpose. Spend their legacy on blue Wit/Power and white debuff sparks
  instead. Not checked: whether a debuffer ~60 L behind is still in range of every debuff's target set; watch a
  room-match replay before relying on it.
- Haru Urara is Dirt A already; as an End Closer she'd need 1★ pink End (B → A) and 1★ pink Mile (B → A). uma.guide
  lists her among End Closer options, but her kit has no Mile accel; not recommended over the plan above.

## Stat targets (Tokyo dirt mile, soft, snow)

| Uma | Speed | Stamina | Power | Guts | Wit | Source |
|---|---|---|---|---|---|---|
| Pasa (ace) | 1600 | 650–700 | 1200 | 600 | 1000 | uma.guide CM22 (Speed 1600, Stamina 650+, Power 1200, Guts 600+, Wit 1000); owner's plan for Pasa in `data/trainee_plans.json` is 1600/700/1200/500/1000, so raise Guts toward 600 |
| Debuffers | any | ~300+ | ~900 | any | 1200 | Erzzy's debuff build (Wit is what counts; e.g. 500/300/900/300/1200); soft dirt takes 100 Power |

uma.guide's derived points: 600 Stamina is the survival floor and a Speed threshold on this course; snow raises HP
use, so aim for 650 + one white recovery or ~700. Soft dirt's Power penalty hurts the spurt, so Power before Wit on
the ace. Keep the last-spurt rate near 100 %; HP running out ~15 m before the line hardly matters.

Wit check chance in gain.ts is `100 − 9000/Wit` %: 1000 Wit → 91 %, 1200 → 92.5 %.

## Skills per member

Gains are mean lengths (バ身) from gain.ts, soft ground, 300 samples, seed 1, uma 1600/700/1200/600/1000, all
aptitudes A (Method below). "Own" uniques use the trainee's own id; inherited uniques the 9xxxxx id. Sources: **kit** =
the trainee's own skill set (potential level that unlocks it, 0 = from the start); **hint** = an owned support card
(`owned_supports.json`) that hints it; **GC shop** = Grand Concert shop hints (uma.guide).

### El Condor Pasa: Pace Chaser ace

| Priority | Skill | Gain (L) | Where from |
|---|---|---|---|
| 1 | Victoria por plancha ☆ (own unique; needs top 2 entering the final straight) | 5.33 | kit (unique) |
| 1 | Budding Blossom (inherited; needs 3rd or lower within top 40 %) | 3.59 | parent: Nishino Flower [Layered Petals] (not owned, borrow) |
| 1 | Louder! Tracen Cheer! (inherited; final straight, no position condition in its listed condition) | 3.11 | parent: King Halo [Cheerleader in Noble White] (not owned, borrow) |
| 2 | Neck and Neck (gold) / Head-On (white) | 3.91 / 2.20 | none owned (uma.guide: Agnes Tachyon or K.S.Miracle cards, or inherit) |
| 2 | Forward, March! | 1.99 | hint Inari One [Laughing through the Mud] (power, lb1); GC shop Dirt hints |
| 2 | Got the Spirit! (dirt only) | 1.99 | GC shop Dirt hints |
| 2 | Lightning Surge / Leap Forward (pass-in-late-race accel) | 3.94 / 2.26 | none owned (inherit; uma.guide: Daiichi Ruby card) |
| 3 | Step on the Gas! / Acceleration | 2.05 / 1.23 | Acceleration: hint Gold City [Run(my)way] |
| 3 | Mile Maven (gold) / Productive Plan | 0.81 / 0.35 | Productive Plan: hint Biko Pegasus [Double Carrot Punch!] |
| 3 | Professor of Curvature / Corner Adept ○ | 0.90 / 0.37 | Corner Adept: hints Mayano Top Gun, Kitasan Black |
| 3 | See Ya Later! / Playtime's Over! | 0.86 / 0.38 | Playtime's Over!: hints Ines Fujin ×2 |
| 3 | I Wanna Win with You (GC scenario gold, 18 songs) | 0.76 | scenario |
| 3 | Corner Acceleration ○ | 0.72 (median 0) | hint Nice Nature [It's Just Water] |
| low | Mile Corners ○, Pace Chaser Corners ○, Straightaway Adept, Pace Chaser Straightaways ○, Mile Straightaways ○ | 0.25–0.46 | Straightaway Adept and PC Straightaways ○ are kit (lv 0); others hinted by owned cards |
| skip | Final Push (Front only), Hawkeye / Up-Tempo (Medium only), Calm and Collected / Stamina to Spare (recovery, value not simulated) | 0 | kit |

uma.guide's view (paraphrased): Budding Blossom often fails for Pace Chasers here (Front Runners take the spots,
the mid-race no-zone lines runners up), so carry secondary accel (Head-On/Neck and Neck, Forward, March!, Got the
Spirit!). Early-race position matters most because the wide corner makes passing hard: Mile Maven-type skills.

### Grass Wonder: speed Debuffer (Late Surger, Late A)

| Skill | Gain (L, slows one runner by) | Where from |
|---|---|---|
| Keen Eye (gold; Mile, back half) / Watchful Eye | 1.08 / 0.26 | Watchful Eye: hints Gold City [Run(my)way], Seeking the Pearl |
| Battle Formation (gold accel debuff; Mile, back half) / Opening Gambit | 0.78 / 0.18 | Opening Gambit: hint Agnes Digital [Digital's Recharge Station] (power, lb1) |
| Hesitant Front Runners / End Closers / Pace Chasers (−0.15 speed each, aimed by style) | 0.30 each (measured on the Late version; same effect) | Front: hint Shinko Windy; End: hint Air Groove [Nothing Escapes the Vice Prez]; Pace: hints Seiun Sky ×2 |
| Flustered Pace Chasers (stamina) | not simulated | kit (lv 0) |
| skip: Dominator / Tether (Medium only) | 0 | kit |
| skip: Slick Surge / On Your Left! (2.33 / 4.28 for a racer; a G-dirt debuffer won't contend) | – | kit |

### Agnes Tachyon: speed Debuffer (run as Pace, Pace A for full Wit)

Her kit's debuffs (Tether, Dominator) are `distance_type==3` (Medium) and never fire on a mile, so her debuffs must
come from support hints and white sparks. The useful ones are style-free: Keen Eye/Watchful Eye, Battle
Formation/Opening Gambit, Hesitant ×. Split targets with Grass Wonder, e.g. Grass takes Hesitant Front Runners +
End Closers, Tachyon takes Hesitant Pace Chasers (Seiun Sky cards) + Hesitant Late Surgers (Curren Chan [Cutie Pie
with Shining Eyes] or Nice Nature [It's Just Water]). Greed for Speed / Speed Eater (1.83 / 1.23) need top 3,
which a G-dirt runner won't reach. As a trainee she is a Grand Concert link character (+2 Performance Points and
the gold hint Come What May at 16 songs), so she trains easily.

### Nice Nature: alternative (Late Surger, Late A)

The only one of the three whose kit fits a mile: Sharp Gaze (lv 0) / All-Seeing Eyes (lv 5) stamina debuffs, and
Hesitant Late Surgers (lv 2). Stamina debuffs aren't simulated (gain.ts has no HP model); uma.guide's note that snow
already pushes many runners to run out of HP near the line suggests they can bite here, but that is unverified.

### Debuffer extras (both)

Erzzy: debuffers want Summer Gold Ship's unique 564 Escapades (random gold skill trigger) inherited (borrow; the
owner's [Red Strife] Gold Ship is a different outfit), buy no golds except debuffs, and grab every debuff hint.

### Maruzensky: Front Runner upgrade path (needs 7★ pink Dirt)

Front, same stats: Angling and Scheming inherited 3.53 (Seiun Sky [Reeling in the Big One], borrow), Victoria por
plancha ☆ inherited 1.91 (from a Pasa parent), Forward, March! / Got the Spirit! 1.91, Final Push 1.28, Escape Artist
0.98, Top Runner 0.82, Mile Maven 0.80 (kit lv 5), Productive Plan 0.35 (kit lv 0). Her unique A Kiss for Courage needs
a recovery skill first and top 3; it gave 0 here. Dust Cloud Idol / Dust Cloud (dirt, leading early) slow the runner
behind by 1.24 / 0.75 L.

## Support cards (owned) worth a slot

uma.guide's stable deck for this CM is 3 Speed, 2 Wit and Light Hello with 6–9★ Stamina sparks. Light Hello is in
the owner's current Grand Concert deck but not in `owned_supports.json`; check, or borrow her. Owned cards whose hints
matter here: Gold City (Acceleration, Watchful Eye), Inari One (Forward, March!), Agnes Digital power (Opening Gambit,
Mile Straightaways ○), Biko Pegasus (Productive Plan), Daitaku Helios (Speed Eater, Mile Corners ○, Shifting Gears),
Seiun Sky ×2, Shinko Windy, Air Groove guts, Curren Chan, Nice Nature guts (Hesitant ×), Narita Taishin (Intense
Gaze). uma.guide singles out Taiki Shuttle's card (Mile Maven event chain); the owner doesn't have it.

## Method (reproduce)

```
cd tools/sim/uma-skill-tools && npm ci --ignore-scripts    # once; node_modules is git-ignored
python tools/cm_skill_check.py --course 10611 --ground soft --style Pace --stats 1600,700,1200,600,1000 \
    --apt A,A,A --trainee 101401 --nsamples 300 --skills "Victoria por plancha ☆;Neck and Neck;Forward, March!"
python tools/cm_skill_check.py ... --inherited     # inherited (9xxxxx) uniques
# surface aptitude cost: gain.ts -c 10611 -g soft -s 200242 -N 20 --seed 1 -S <letter> <uma.json>
#   (200242 Snowy Days ○ never fires in gain.ts, so the result is the aptitude difference alone)
```

gain.ts races one uma with and without the skill (Node 22, uma-skill-tools @ 8b3f5e2, GPL-3.0). For a debuff it
applies the negative effects to the copy without the skill, so the number is how far one runner with these stats is
slowed; for Greed for Speed and Speed Eater it also includes their self speed buff. Limits: no other runners
(position conditions are assumed met, so Victoria, Budding Blossom, Angling and Keen Eye show their best case), no HP
model (stamina, recoveries and stamina debuffs read 0), weather, season and ground-condition skill conditions are
not evaluated (Snowy Days, Winter Runner, Wet Conditions read 0), and wit checks are off (every skill fires).
Treat the numbers as relative value, not race outcomes.

## Not done

- No fresh uma.moe CM data: its CM page reads from hakuraku.moe (not allowed from this session); its API needs a key
  or browser proof. Used the 2026-11-16 snapshot.
- Debuff target range for a far-behind G-dirt debuffer, stamina debuff value and HP survival on this course: not
  simulated. uma.moe's HP calculator or Race Simulator (in the owner's browser) can check those.
- Pasa's event-chain skills are not in the repo data; the kit list above is from `available_skill_set` only.
