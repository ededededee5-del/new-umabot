---
date: 2026-12-07
type: research
cm: 23
related: [../../config/cm/cm23.yaml, cm22-advice.md, ../runbooks/new-cm.md, ../milestones/m9-questions.md]
---
# Champions Meeting 23 (Pisces Cup, 2nd run): team advice, 2026-12-07

Advice for the owner and the plan's source (`config/cm/cm23.yaml`). Nothing here enters CM: the bot has no live CM
flow yet (M9 is offline; every CM screen still pauses). Back to [Home](../../Home.md); how a new cup is prepared:
[runbook](../runbooks/new-cm.md); the previous cup: [CM22 advice](cm22-advice.md).

**Race:** the Satsuki Sho. Nakayama Turf 2000 m, Medium, right-handed, inner course, Spring, Sunny, Firm.
uma-skill-tools course id **10504** (`tools/sim/uma-skill-tools/data/course_data.json`: raceTrackId 10005, surface 1 =
turf, distance 2000, course 2 = inner, turn 1 = right).

**Dates (UTC):** League Selection from **2026-12-14 22:00**, Round 1 from **2026-12-18 22:00** (master prompt §9;
GameTora lists the start as 2026-12-18). Third-party trackers disagree (mihono: 12-18 Dec estimate; others 15-21 Dec):
the in-game notice wins. The league choice locks when Round 1 starts.

## Recommendation

**Kitasan Black [Gilded Shrine to Glory] (Front Runner, the ace) + Grass Wonder (speed Debuffer, Late) + Nice Nature
(stamina Debuffer, Late).**

- Every guide puts Kitasan Black on top for this course (her New Year outfit [Crane's Ambition] is the SS pick; the
  owner has the original). She is Turf A / Medium A / Front A, and she is the trainee the bot has played most, so the
  run DB already has finished Kitasan careers for `umabot cm-team` to score.
- Two Debuffers is the "solo ace + double Dominator" shape neouniver lists first. Grass Wonder, Agnes Tachyon and
  Symboli Rudolf all carry **Dominator** in their kit (Tether at lv 0, Dominator at lv 3, repo data); neouniver's
  tier list has all three at S+. Nice Nature's kit is the stamina-debuff set (Sharp Gaze lv 0, Mystifying Murmur lv 3,
  All-Seeing Eyes lv 5), which mihono singles out against the 700-750 Stamina Front Runners this course invites.
- Alternatives in the plan, scored by the picker: Mihono Bourbon [MB-19890425] or Maruzensky (Medium B) as the Front
  ace; Symboli Rudolf for Grass Wonder; Agnes Tachyon for Nice Nature.
- Second shape, if the owner prefers two runners: Kitasan Black (Front) + Tokai Teio or Meisho Doto (Pace) + one
  Dominator debuffer. Not in the plan (the picker takes one plan per cup); say if you want it.

## The team today (`umabot cm-team`, run DB copy of 2026-11-26)

`umabot cm-team --plan config/cm/cm23.yaml --gains data/cm/cm23_gains.json` picks Kitasan Black career
`9e47b49c57f0` (S+ 16,596; 1273 / 675 / 562 / 481 / 1124) as the ace, score 1.28 L: she has Victory Cheer!, Angling
and Scheming, Taking the Lead and six more of the list, but is far under the CM line on Power (562 / 1200) and Guts
(481 / 800), because rank careers train for rating. Both debuffer slots are empty: no finished Grass Wonder, Rudolf,
Nice Nature or Tachyon career is in the run DB. So for CM23 the owner either enters hand-played veterans, or the bot
plays CM-mode careers before Round 1 (C4).

**2026-12-09:** C4 is built (`umabot run --cm config/cm/cm23.yaml`, [sim note](../notes/sim-2026-12-09-cm-mode-careers.md)):
in the simulator a CM-mode Kitasan scores +0.4 L over a rating career and clears the 570 Stamina floor in 97 % of
careers (64 % before), but still ends near Power 570-610: the Power line needs Power sparks in the legacy. C3 records
each career's legacies and real aptitudes from the packets, so `umabot cm-team` scores pink sparks from then on.

## Sources and dates

| Source | What | Date |
|---|---|---|
| GameTora Champions Meeting page (`gametora.com/umamusume/events/champions-meeting?cm=23`) | CM23 course and conditions; league and round rules (Open League: rank B or lower on Global) | site updated 2026-12-04, read 2026-12-07 |
| Mihono Studios CM23 guide (`mihonostudios.com/champions-meeting/23`) | course points, stamina per style with and without recoveries, Power 1200 threshold, tiers, skills, uniques, decks | updated 2026-11-30 for Global, read 2026-12-07 |
| MooMooCows / neouniver.se CM23 guide (`neouniver.se/moomoocows/guides/cm23-satsukisho`) | stat line, stamina by style, tier list, skills by phase and style, team shapes, decks | undated, read 2026-12-07 |
| uma.guide CM schedule (`uma.guide/cm-schedule/`) | CM23 = Nakayama 2000 Turf; CM24 Aries Cup = Kyoto 3200 | undated, read 2026-12-07 |
| Game8 "Pisces Cup 2 (CM23)" guide (`game8.co/.../archives/638136`) | baseline Speed 1500, Stamina 700, Power 1200, Guts 600, Wit 1100 (search-result snippet only) | page refused automated reads (HTTP 403) |
| Repo data: `data/roster.json`, `data/owned_trainees.json` (in-game 2026-11-16), `data/sim/trainee_skills.json`, the catalog `data/catalog/2026-11-15-c9fb54b3` | aptitudes, kits, skill names | 2026-11-15/16 |
| uma-skill-tools `gain.ts` (`--hp`, the game's HP model) via `tools/cm_skill_check.py` | skill gains, surface table, stamina floors below | run 2026-12-07 |

uma.guide has no CM23 guide yet (`/guides/cm23-guide` is 404) and umatools.net's CM23 page loads only in a browser.
No win-rate data: uma.moe's CM numbers need hakuraku.moe or an API key (as for CM22), and the cup hasn't run on Global.

## The course (mihono, uma.guide diagram)

- 2000 m, inner, clockwise. Corners at 375-625, 625-875, 1200-1450 and 1450-1690 m; final straight about 310 m (from
  ~1690 m), with an uphill at 1825-1935 m. Uphills also at 125-235 and 325-525 m; downhill 625-1025 m.
- Late race starts at ~1333 m, inside corner 3, before the final corner; so corner-3 accelerations matter and skills
  that wait for the final straight fire late (mihono's skip list: Red Shift, Shooting for Victory!, Condor's Fury,
  Unrestrained, Encroaching Shadow).
- Fronts and Paces are favoured (community view: mihono, neouniver). Historical JP use (2023 run): Pace Chaser is the
  largest style (36-41 %), End Closer the smallest (10-13 %).

## Stats

| | Speed | Stamina | Power | Guts | Wit |
|---|---|---|---|---|---|
| neouniver | 1500 | Front 750, Pace 800, Late 700, End 750 | 1200 | 800 | 1200 |
| mihono | 1400-1500 | see below | 1200+ (Fully Charged needs above 1200 effective) | 600+ (Front on the 750 line: 1000+) | 1000-1100 |
| Game8 (snippet) | 1500 | 700 | 1200 | 600 | 1100 |
| **plan (ace)** | **1500** | **750, floor 570** | **1200** | **800** | **1100** |

Stamina (mihono): no recovery Front 800 (Runaway 900), Pace 850, Late 800, End 800; with recoveries Front 750 (or 700
with one white, 570 with one gold), Pace ~570 with one gold, Late 720 / 670 / 550, End 730 / 680 / 560.

**HP model check (gain.ts --hp, this repo, 2026-12-07).** Speed 1500, Power 1200, Guts 600, Wit 1100, aptitudes A,
100 samples: a white heal (Corner Recovery ○) stops gaining anything, meaning the runner already reaches the line with
HP, from about **Front 520, Pace 540, Late 480, End 480** Stamina. gain.ts races one runner alone (no rushing, spot
struggle, position keeping or stamina debuffs), so these are lower bounds; the guides' numbers carry the field's cost.
The plan uses the guides' one-gold line as the ace's floor (570) and the solo Late line (480) for the debuffers.

**Surface aptitude** (gain.ts -S, Front, firm, 20 samples, vs Turf A): S +0.64, B -1.48, C -3.34, D -5.68, E -13.15,
F -30.75, G -70.43 lengths. Every owned candidate is Turf A.

## Skills

gain.ts means, 300 samples, seed 1, HP model on, sim line Speed 1500 / Stamina 750 / Power 1200 / Guts 800 / Wit 1100, aptitudes A (`data/cm/cm23_gains.json`). Both debuffer slots share one list and one result.

| Slot | Skill | Gain (L) | Priority | Group |
|---|---|---|---|---|
| Ace (Front) | Angling and Scheming | 2.63 | 1 |  |
| Ace (Front) | Victory Cheer! (own unique) | 1.81 | 1 | own_unique |
| Ace (Front) | G00 1st. F∞; (own unique) | 1.77 | 1 | own_unique |
| Ace (Front) | Burning Spirit PWR | 1.05 | 1 | spirit_pwr |
| Ace (Front) | Ignited Spirit PWR | 0.60 | 1 | spirit_pwr |
| Ace (Front) | A Kiss for Courage (own unique) | 0.00 | 1 | own_unique |
| Ace (Front) | Taking the Lead | 1.34 | 2 | early_lead |
| Ace (Front) | Bring on the Banquet! | 1.31 | 2 |  |
| Ace (Front) | Beeline Burst | 0.81 | 2 | straight |
| Ace (Front) | No Stopping Me! | 0.79 | 2 | navigator |
| Ace (Front) | Early Lead | 0.75 | 2 | early_lead |
| Ace (Front) | Professor of Curvature | 0.73 | 2 | corner |
| Ace (Front) | Nimble Navigator | 0.51 | 2 | navigator |
| Ace (Front) | Firm Resolve | 0.47 | 2 |  |
| Ace (Front) | Straightaway Adept | 0.36 | 2 | straight |
| Ace (Front) | Corner Adept ○ | 0.32 | 2 | corner |
| Ace (Front) | Groundwork | 0.00 | 2 |  |
| Ace (Front) | Swinging Maestro | 0.00 | 2 | heal |
| Ace (Front) | Corner Recovery ○ | 0.00 | 2 | heal |
| Ace (Front) | Medium Corners ◎ | 0.67 | 3 | medium_corner |
| Ace (Front) | Front Runner Corners ◎ | 0.67 | 3 | front_corner |
| Ace (Front) | Medium Straightaways ◎ | 0.59 | 3 | medium_straight |
| Ace (Front) | Front Runner Straightaways ◎ | 0.59 | 3 | front_straight |
| Ace (Front) | Triumphant Pulse | 0.59 | 3 |  |
| Ace (Front) | Fast-Paced | 0.50 | 3 |  |
| Ace (Front) | Operation Cacao | 0.46 | 3 |  |
| Ace (Front) | Medium Corners ○ | 0.41 | 3 | medium_corner |
| Ace (Front) | Front Runner Corners ○ | 0.41 | 3 | front_corner |
| Ace (Front) | Graceful Gait | 0.40 | 3 |  |
| Ace (Front) | Medium Straightaways ○ | 0.36 | 3 | medium_straight |
| Ace (Front) | Front Runner Straightaways ○ | 0.36 | 3 | front_straight |
| Ace (Front) | Fighting Spirit | 0.35 | 3 |  |
| Ace (Front) | Homestretch Haste | 0.29 | 3 |  |
| Ace (Front) | Tail Held High | 0.00 | 3 |  |
| Ace (Front) | Prudent Positioning | 0.00 | 3 |  |
| Ace (Front) | Dodging Danger | 0.00 | 3 |  |
| Ace (Front) | Concentration | 0.00 | 3 | gate |
| Ace (Front) | Focus | 0.00 | 3 | gate |
| Debuffers (Late) | Dominator | 0.88 | 1 | dominator |
| Debuffers (Late) | Tether | 0.52 | 1 | dominator |
| Debuffers (Late) | Keen Eye | 0.00 | 1 | eye |
| Debuffers (Late) | Watchful Eye | 0.00 | 1 | eye |
| Debuffers (Late) | All-Seeing Eyes | 0.00 | 1 | stamina_eye |
| Debuffers (Late) | Sharp Gaze | 0.00 | 1 | stamina_eye |
| Debuffers (Late) | Hesitant Front Runners | 0.00 | 1 |  |
| Debuffers (Late) | Subdued Front Runners | 0.00 | 1 |  |
| Debuffers (Late) | Battle Formation | 0.00 | 2 | formation |
| Debuffers (Late) | Opening Gambit | 0.00 | 2 | formation |
| Debuffers (Late) | Mystifying Murmur | 0.00 | 2 |  |
| Debuffers (Late) | Stamina Eater | 0.00 | 2 |  |
| Debuffers (Late) | Hesitant Pace Chasers | 0.00 | 2 |  |
| Debuffers (Late) | Subdued Pace Chasers | 0.00 | 2 |  |
| Debuffers (Late) | Hesitant Late Surgers | 0.52 | 3 |  |
| Debuffers (Late) | Subdued Late Surgers | 0.00 | 3 |  |
| Debuffers (Late) | Hesitant End Closers | 0.00 | 3 |  |
| Debuffers (Late) | Subdued End Closers | 0.00 | 3 |  |

Notes from the guides:
- **Front:** Angling and Scheming (Seiun Sky's unique, inherited: the earliest acceleration, the main Front
  inheritance in both guides); Groundwork, Taking the Lead / Early Lead; Front Runner and Medium corners and
  straights; Firm Resolve and Homestretch Haste late; Prudent Positioning with Dodging Danger.
- **Corner 3 accelerations** (mihono): Angling and Scheming (1st), Bring on the Banquet! (Kitasan NY's unique,
  1st-3rd with 600 m left), Neck and Neck, Moving Past, and Beyond, Let's Pump Some Iron!
- **General:** No Stopping Me! / Nimble Navigator, Burning Spirit PWR / Ignited Spirit PWR; Highlander can fire too
  early here. Velocity: Medium Straightaways, Beeline Burst / Straightaway Adept, Professor of Curvature / Corner
  Adept ○, Refraction Arc / Medium Corners.
- **Uniques worth inheriting:** Angling and Scheming, Bring on the Banquet!, Operation Cacao (Bourbon NY, mid-race
  velocity), Triumphant Pulse (Oguri Cap). Not owned as trainees: they need a borrowed parent.
- **Debuffs:** Dominator (speed, all runners) first; then style-targeted Hesitant (speed) and Subdued (stamina)
  debuffs aimed at Front and Pace; Nice Nature's All-Seeing Eyes and Mystifying Murmur.

What the gains mean: gain.ts races one uma with and without the skill; position conditions are assumed met (Angling,
Banquet and the order-rate debuffs show their best case); weather/season/ground skill conditions aren't evaluated; wit
checks are off. A debuff is applied to a copy **of the same style as the debuffer**, so a debuff aimed at another
style (Hesitant Front Runners from a Late debuffer) reads 0 here: score debuffs by the guides, not by these numbers.
Recoveries read 0 at the plan's 750 Stamina because the solo runner never runs short (see the HP check).
Other zeros on the ace (Groundwork, Tail Held High, Prudent Positioning, Dodging Danger, Concentration / Focus, and
Maruzensky's A Kiss for Courage) are skills whose trigger gain.ts can't meet alone (position, blocking, the start) or
that don't fire on this course in it; their priority comes from the guides. Kitasan's own unique (1.81 L) and
Bourbon's (1.77 L) are close, so the ace slot is decided by stats and skills bought, as it should be.

## Decks (guides; check against the owner's cards)

- neouniver: 2-3 Speed + 1-2 Wit + Progenitors and Guides + one flex (Stamina, Power or Guts by sparks). Kitasan Black
  [Fire at My Heels] in nearly every deck; the owner has it (Speed and Long decks), and it gives the Professor of
  Curvature gold hint (mihono).
- mihono: Mejiro Ramonu (Wit), Heirs to the Throne (Group), K.S.Miracle (Guts), Agnes Tachyon (Speed); fallback Heirs
  to the Throne / Light Hello. The owner borrows Light Hello in every deck now
  ([trainee runs](../reference/trainee-runs.md)).
- For the bot: the owner's **Medium** deck (Agnes Digital, Agnes Tachyon, Vodka, Gold City, Biko Pegasus) is the
  closest owned Medium deck; for a Kitasan ace the **Long-K** deck is what her rank careers use today.

## The owner's trainees that fit

All Turf A / Medium A unless noted ([roster](../../data/roster.json), [owned list](../../data/owned_trainees.json)).

| Trainee | Fit | Why |
|---|---|---|
| Kitasan Black [Gilded Shrine to Glory] | **Ace (Front A)** | top meta character; the bot's own most-played trainee |
| Mihono Bourbon [MB-19890425] | Front ace, alternate | Front A; guides rate her CODE: ICING outfit S, this one lower |
| Maruzensky [Hot☆Summer Night] | Front, alternate | Front A but Medium B (guides: B tier) |
| Grass Wonder [Stone-Piercing Blue] | **Debuffer (Late A)** | Dominator kit; S+ (neouniver) |
| Nice Nature [Poinsettia Ribbon] | **Stamina debuffer (Late A)** | Sharp Gaze / Murmur / All-Seeing Eyes kit |
| Symboli Rudolf [Emperor's Path] | Debuffer, alternate (Late A) | Dominator kit; S+ / A (neouniver) |
| Agnes Tachyon [Tach-nology] | Debuffer, alternate (Pace A, Late B) | Dominator kit; S+ (neouniver) |
| Tokai Teio [Beyond the Horizon], Meisho Doto, Tosen Jordan, Narita Brian | Pace runners (second shape) | guides: A / A / B / B (other outfits rated higher for Teio) |
| Mejiro Ryan, Vodka, Gold Ship | Late / End | B tier or F2P picks; not in the plan |

Not owned but named by every guide: Oguri Cap [Ashen Miracle] (Christmas, SS Pace), Kitasan Black [Crane's Ambition],
Ines Fujin, Silence Suzuka, Mr. C.B. [Clear Bliss] (End, new 2026-12-01). Their uniques can still be inherited from a
borrowed parent.

## Questions for the owner (O6; the five M9 questions)

From [M9 questions](../milestones/m9-questions.md) and master prompt O6. Recommended answers, for the main session to
ask; nothing is decided until the owner answers and it is in the [decision log](../notes/decisions.md).

1. **League: Open or Graded?** Recommend **Graded** again (as CM22, owner 2026-11-17). Open on Global takes only
   rank B or lower veterans (GameTora), which drops every finished bot career (S to S+). The plan says `graded`;
   the choice locks at Round 1 (2026-12-18 22:00 UTC).
2. **Veterans: bot careers only, or the in-game list too?** Recommend **bot careers only for CM23**, and the in-game
   Veteran list later (C3). The team picker already reads the run DB and the run DB has Kitasan careers; a list reader
   needs the live CM screens, which can't be captured before 12-14. The owner can still enter a hand-played veteran
   themself in the game.
3. **Record each career's legacy (parents, pink sparks)?** Recommend **yes, from the next career** (packets or the
   legacy screen; C3). It matters less for CM23 (every candidate is Turf A / Medium A, so no surface spark is needed)
   but it decides CM24 (Kyoto 3200: distance sparks) and every dirt cup.
4. **Open ace slot?** Recommend **yes**: the ace slot lists Kitasan Black, Mihono Bourbon and Maruzensky, and the
   picker takes the best-scoring finished career of the three, not Kitasan by name. Any further trainee is one line
   in `config/cm/cm23.yaml`.
5. **First trainee for a CM-mode career (C4)?** Recommend **Kitasan Black** (Front ace; her rank careers already
   finish S to S+). CM mode needs Stamina 750 / Guts 800 rather than the rating build; the plan's targets and skill
   list are ready for it. Then Nice Nature (her stamina debuffs are in her kit; no rating career of hers is S yet).

## Method (reproduce)

```
cd tools/sim/uma-skill-tools && npm ci --ignore-scripts    # once per checkout; node_modules is git-ignored
.venv\Scripts\python tools/cm_skill_check.py --plan config/cm/cm23.yaml --out data/cm/cm23_gains.json
# surface table: gain.ts -c 10504 -g good -s 200242 -N 20 --seed 1 -S <letter> <uma.json>  (Front, the sim stats)
# stamina floor: gain.ts -c 10504 -g good -s 200352 --nsamples 100 --seed 1 --hp <uma.json>, Stamina 400-520 step 20
```

## Not done

- No win rates (the cup hasn't run on Global; uma.moe needs hakuraku.moe or a key). Re-check after Round 1.
- Debuff value against other styles isn't simulated (see the gains note).
- The second team shape (Front + Pace + one debuffer) has no plan; one more YAML would be needed.
- `umabot cm-team` still defaults to the CM22 plan; pass `--plan config/cm/cm23.yaml`. Changing the default is in
  `umabot/cli/main.py`, which another session is editing.
