---
date: 2026-12-09
type: research
cm: 24
related: [../../config/cm/cm24.yaml, cm23-advice.md, cm22-advice.md, ../runbooks/new-cm.md, ../milestones/m9-questions.md]
---
# Champions Meeting 24 (Aries Cup, 2nd run): team advice, 2026-12-09

Advice for the owner and the plan's source (`config/cm/cm24.yaml`), made with the
[new-CM runbook](../runbooks/new-cm.md). Nothing here enters CM: the bot has no live CM flow yet. Back to
[Home](../../Home.md); the cup before: [CM23 advice](cm23-advice.md).

**Race:** the Tenno Sho (Spring). Kyoto Turf 3200 m, Long, right-handed, outer course, Spring, Sunny, Firm (mihono's
header). uma-skill-tools course id **10811** (`tools/sim/uma-skill-tools/data/course_data.json`: raceTrackId 10008,
surface 1 = turf, distance 3200, course 3 = outer, turn 1 = right).

**Dates:** not announced. Mihono projects a Global window of **2-8 January 2027** (estimate; its own header also says
"up next 12-18 Dec", which is CM23). uma.guide lists CM24 after CM23 with no dates; GameTora has no CM24 data yet
(site updated 2026-12-04). Re-check when the in-game notice is out: League Selection opens three days before Round 1.

## Recommendation

**Kitasan Black [Gilded Shrine to Glory] (Front, the ace) + Super Creek [Murmuring Stream] (Late runner) + Nice Nature
(stamina Debuffer).**

- Kitasan's own unique **Victory Cheer!** is one of the two fastest back-straight accelerations on this course (mihono,
  tier A-B); the late race starts at ~2133 m on that straight. She is Long A and the bot's most-played trainee, but
  her rank careers end with ~650-700 Stamina: a CM24 ace needs ~1050 at least, with a gold heal.
- The guides' most common long trio is Pace + Late + End, and "a lone Front Runner struggles". So this plan races two:
  a Late runner behind the ace. Super Creek [Murmuring Stream] owns **Pure Heart** (a gold-heal unique) and has Corner
  Recovery ○ / Swinging Maestro in her kit; Rice Shower (Hydrate, Cooldown) and Manhattan Cafe (A-C Late) are the
  alternatives.
- A stamina debuff is worth more on 3200 m than anywhere: Nice Nature is the guides' primary stamina debuffer and her
  kit has Sharp Gaze, Mystifying Murmur and All-Seeing Eyes. Super Creek [Chiffon-Wrapped Mummy] (the guides' option)
  and the Dominator carriers Grass Wonder and Symboli Rudolf are the alternatives in that slot.
- Mayano Top Gun [Scramble☆Zone] (Front A, Long A, Breath of Fresh Air in her kit) is the ace alternative.
- Not owned, named by the guides as the top picks: Narita Brian [Ravenous Wolf] and Mejiro McQueen [Fair Lady of the
  Waves] (Pace), Satono Diamond [Jade's Prosperity] and Mejiro Bright (Late, Claw Forward), Narita Taishin and Mr. C.B.
  (End, Encroaching Shadow), Seiun Sky [Soirée des Chatons] (Front, Break It Down!).

## Sources and dates

| Source | What | Date |
|---|---|---|
| Mihono Studios CM24 page (`mihonostudios.com/champions-meeting/24`) | conditions, course points, stat lines per style with heals, recovery value, tiers, skills, decks | undated, written from JP April 2023 data; read 2026-12-09 (first ~40k characters verbatim, the rest through a summary: the skill and tier details below are less certain) |
| uma.guide CM schedule (`uma.guide/cm-schedule/`) | CM24 = Aries Cup, Kyoto 3200 Long Turf | undated, read 2026-12-09 |
| GameTora Champions Meeting page (`?cm=24`) | league and round rules only; no CM24 data | site updated 2026-12-04 |
| MooMooCows / neouniver.se guide index | CM24 "coming soon" (Tenno Sho Spring, Kyoto 3200 outer) | undated, read 2026-12-09 |
| Repo data: `data/roster.json`, `data/owned_trainees.json`, `data/sim/trainee_skills.json`, catalog `2026-11-15-c9fb54b3` | aptitudes, kits, skill names | 2026-11-15/16 |
| uma-skill-tools `gain.ts --hp` via `tools/cm_skill_check.py` | gains, surface table, stamina floors below | run 2026-12-09 |

Every tier and number from the guides is JP data (2023), not Global win rates. No Global guide for CM24 exists yet.

## The course (mihono)

- 3200 m, outer loop, clockwise. Straights 0-458, 958-1450, 1850-2300 and 2797-3200 m (final straight ~400 m);
  corners 458-958, 1450-1850, 2300-2797 m. Uphills 208-533 and 2050-2375 m (the second at the back straight in the
  late race), downhills after each.
- Late race from ~2133 m, during the climb on the back straight: back-straight accelerations (Victory Cheer!, Break It
  Down!) fire well; final-corner accelerations (Red Shift, Budding Blossom, Shooting for Victory!, Unrestrained) fire
  too late.
- Kyoto has fewer downhills than Hanshin 3200, so downhill mode saves less Stamina.

## Stats and stamina

| Style | Speed | Stamina | Power | Guts | Wit | mihono note |
|---|---|---|---|---|---|---|
| Front | 1500+ | 1000 (2 golds) / ~1150 (1 gold + 2 whites) | 1200+ | 700-750 | 1200 | JP average 1433 / 1140 / 1152 / 863 / 1077 |
| Pace | 1500+ | 1100+ (2 golds); 1110 with one gold is the bare floor | 1200+ | 750 | 1200 | |
| Late | 1500+ | 1000 (2 golds) / 1190 (1 gold + 1 white) | 1200+ | 750 | 1200 | Claw Forward costs HP |
| End | 1500 | 1000 (2 golds) / ~1200 (1 gold) | 1200 | 600-700 | 1200 | |
| Stamina debuffer | 800 | 800 | 600 | 400 | 1200+ | |

Recovery value at 3200 m (mihono): a gold heal is worth about 200-280 Stamina, a white about 50-80. 1000 Stamina with
800 Guts and one gold finished clean runs; 1200 with two golds and a white covers a missed heal.

**HP model check (gain.ts --hp, this repo, 2026-12-09).** Speed 1500, Power 1200, Guts 800, Wit 1100, aptitudes A, 100
samples. The stamina where a white heal (Corner Recovery ○) stops gaining, so the runner reaches the line with HP:

| | Front | Pace | Late | End |
|---|---|---|---|---|
| no heal | ~1400 | ~1650 | ~1350 | ~1350 |
| one gold owned (Swinging Maestro) | ~1050 | ~1150 | ~1000 | ~1050 |

(Stamina over 1200 counts half, as in the game.) With one gold the model agrees with the guides (Pace 1110 bare
floor). Without a heal no trainee can reach the line at full speed, so **every racing slot needs a gold recovery**:
the plan lists one at priority 1 and puts the floors at the one-gold line (Front 1050, Late 1000). gain.ts races one
runner alone, so these are lower bounds.

**Surface aptitude** (gain.ts -S, Front, firm, 20 samples, vs Turf A): S +0.78, B -1.75, C -3.90, D -6.54, E -14.48,
F -31.56, G -92.45 lengths. Every planned trainee is Turf A and Long A.

## Skills

gain.ts means, 300 samples, seed 1, HP model on, sim line Speed 1500 / Stamina 1100 / Power 1200 / Guts 750 / Wit 1200, aptitudes A, no heal of its own (`data/cm/cm24_gains.json`).

| Slot | Skill | Gain (L) | Priority | Group |
|---|---|---|---|---|
| Ace (Front) | Swinging Maestro | 13.87 | 1 | corner_heal |
| Ace (Front) | Breath of Fresh Air | 13.87 | 1 | straight_heal |
| Ace (Front) | Corner Recovery ○ | 5.77 | 1 | corner_heal |
| Ace (Front) | Straightaway Recovery | 5.77 | 1 | straight_heal |
| Ace (Front) | Victory Cheer! (own unique) | 4.95 | 1 | own_unique |
| Ace (Front) | Flashy☆Landing (own unique) | 1.54 | 1 | own_unique |
| Ace (Front) | Cooldown | 13.87 | 2 | cooldown |
| Ace (Front) | Pure Heart | 12.30 | 2 |  |
| Ace (Front) | Deep Breaths | 5.77 | 2 | cooldown |
| Ace (Front) | Break It Down! | 1.51 | 2 |  |
| Ace (Front) | Taking the Lead | 1.11 | 2 | early_lead |
| Ace (Front) | Highlander | 0.88 | 2 |  |
| Ace (Front) | Early Lead | 0.82 | 2 | early_lead |
| Ace (Front) | No Stopping Me! | 0.38 | 2 | navigator |
| Ace (Front) | Nimble Navigator | 0.27 | 2 | navigator |
| Ace (Front) | Groundwork | 0.00 | 2 |  |
| Ace (Front) | Concentration | 0.00 | 2 | gate |
| Ace (Front) | Focus | 0.00 | 2 | gate |
| Ace (Front) | Professor of Curvature | 1.06 | 3 | corner |
| Ace (Front) | Long Corners ◎ | 1.01 | 3 | long_corner |
| Ace (Front) | Front Runner Corners ◎ | 1.01 | 3 | front_corner |
| Ace (Front) | Long Straightaways ◎ | 0.69 | 3 | long_straight |
| Ace (Front) | Front Runner Straightaways ◎ | 0.69 | 3 | front_straight |
| Ace (Front) | Long Corners ○ | 0.64 | 3 | long_corner |
| Ace (Front) | Front Runner Corners ○ | 0.64 | 3 | front_corner |
| Ace (Front) | Inside Scoop | 0.57 | 3 |  |
| Ace (Front) | Long Straightaways ○ | 0.56 | 3 | long_straight |
| Ace (Front) | Front Runner Straightaways ○ | 0.56 | 3 | front_straight |
| Ace (Front) | Corner Adept ○ | 0.51 | 3 | corner |
| Ace (Front) | Homestretch Haste | 0.46 | 3 |  |
| Ace (Front) | Escape Artist | 0.44 | 3 |  |
| Ace (Front) | Top Runner | 0.41 | 3 |  |
| Runner (Late) | Pure Heart (own unique) | 10.37 | 1 | own_unique |
| Runner (Late) | Swinging Maestro | 10.37 | 1 | corner_heal |
| Runner (Late) | Cooldown | 10.37 | 1 | cooldown |
| Runner (Late) | Corner Recovery ○ | 5.20 | 1 | corner_heal |
| Runner (Late) | Deep Breaths | 5.20 | 1 | cooldown |
| Runner (Late) | Blue Rose Closer (own unique) | 2.21 | 1 | own_unique |
| Runner (Late) | Chasing After You (own unique) | 1.82 | 1 | own_unique |
| Runner (Late) | Breath of Fresh Air | 10.37 | 2 | straight_heal |
| Runner (Late) | Straightaway Recovery | 5.20 | 2 | straight_heal |
| Runner (Late) | On Your Left! | 2.03 | 2 | on_your_left |
| Runner (Late) | Slick Surge | 1.39 | 2 | on_your_left |
| Runner (Late) | Highlander | 1.29 | 2 |  |
| Runner (Late) | No Stopping Me! | 0.66 | 2 | navigator |
| Runner (Late) | Position Pilfer | 0.57 | 2 | fast_furious |
| Runner (Late) | Nimble Navigator | 0.46 | 2 | navigator |
| Runner (Late) | Fast & Furious | 0.24 | 2 | fast_furious |
| Runner (Late) | Hydrate | 0.00 | 2 |  |
| Runner (Late) | Behold Thine Emperor's Divine Might | 0.91 | 3 |  |
| Runner (Late) | Long Corners ◎ | 0.90 | 3 | long_corner |
| Runner (Late) | Late Surger Corners ◎ | 0.90 | 3 | late_corner |
| Runner (Late) | Long Straightaways ◎ | 0.73 | 3 | long_straight |
| Runner (Late) | Late Surger Straightaways ◎ | 0.73 | 3 | late_straight |
| Runner (Late) | Long Corners ○ | 0.60 | 3 | long_corner |
| Runner (Late) | Late Surger Corners ○ | 0.60 | 3 | late_corner |
| Runner (Late) | Long Straightaways ○ | 0.55 | 3 | long_straight |
| Runner (Late) | Late Surger Straightaways ○ | 0.55 | 3 | late_straight |
| Runner (Late) | Corner Adept ○ | 0.49 | 3 | corner |
| Runner (Late) | Homestretch Haste | 0.46 | 3 |  |
| Runner (Late) | Professor of Curvature | 0.31 | 3 | corner |
| Runner (Late) | ∴win Q.E.D. | 0.00 | 3 |  |
| Runner (Late) | Barcarole of Blessings | 0.00 | 3 |  |
| Debuffer (Late) | Stamina Siphon | 14.47 | 1 | stamina_eater |
| Debuffer (Late) | Stamina Eater | 6.76 | 1 | stamina_eater |
| Debuffer (Late) | All-Seeing Eyes | 0.66 | 1 | stamina_eye |
| Debuffer (Late) | Sharp Gaze | 0.19 | 1 | stamina_eye |
| Debuffer (Late) | Mystifying Murmur | 0.00 | 1 |  |
| Debuffer (Late) | Dominator | 0.00 | 1 | dominator |
| Debuffer (Late) | Tether | 0.00 | 1 | dominator |
| Debuffer (Late) | Subdued Late Surgers | 4.24 | 2 |  |
| Debuffer (Late) | 564 Escapades | 0.13 | 2 |  |
| Debuffer (Late) | Subdued Front Runners | 0.00 | 2 |  |
| Debuffer (Late) | Subdued Pace Chasers | 0.00 | 2 |  |
| Debuffer (Late) | Subdued End Closers | 0.00 | 2 |  |
| Debuffer (Late) | Hesitant Late Surgers | 0.97 | 3 |  |
| Debuffer (Late) | Keen Eye | 0.00 | 3 | eye |
| Debuffer (Late) | Watchful Eye | 0.00 | 3 | eye |
| Debuffer (Late) | Hesitant Front Runners | 0.00 | 3 |  |
| Debuffer (Late) | Hesitant Pace Chasers | 0.00 | 3 |  |
| Debuffer (Late) | Hesitant End Closers | 0.00 | 3 |  |

Reading the table:
- **A gold heal is worth more than any speed skill here:** 10-14 lengths for a runner at 1100 Stamina without one,
  against 5 for Victory Cheer! (the best acceleration). A white heal is worth about 5-6. The ace's priority-1 list is
  therefore one gold heal plus her own unique; Super Creek's own Pure Heart is a gold heal on its own (10.4 L).
- Golds of different kinds read the same (13.87 L for the ace): one heal is enough to reach the line in the sim, so a
  second adds nothing alone. The guides still want two (positioning and stamina debuffs cost HP the sim doesn't see).
- **Stamina Siphon (14.5 L) and Stamina Eater (6.8 L)** read high because gain.ts counts their heal for the user as
  well as the debuff: like Speed Eater, they are worth buying for the debuffer's own survival too.
- Dominator and Tether read 0 on this course in gain.ts (they read 0.88 / 0.52 at CM23's 2000 m); Mystifying Murmur,
  Hydrate, Groundwork, Concentration / Focus, ∴win Q.E.D. and Barcarole of Blessings also read 0 (conditions the lone
  runner doesn't meet). Their priority comes from the guides.

Notes from the guides (mihono, partly through a summary):
- **Recoveries first:** Swinging Maestro / Corner Recovery ○, Cooldown / Deep Breaths, Breath of Fresh Air /
  Straightaway Recovery, VIP Pass; uniques Pure Heart (Super Creek) and Superior Heal (Grass Wonder's other outfit).
- **Accelerations:** Highlander, No Stopping Me! / Nimble Navigator; inherited Victory Cheer! (Kitasan) or Break It
  Down! (Seiun Sky) for any Front.
- **Front openers:** Groundwork, Taking the Lead / Early Lead, Concentration; speed: Top Runner, Escape Artist.
- **Late:** On Your Left!, Fast & Furious, Claw Forward (HP cost, rank-sensitive); **End:** Encroaching Shadow (three
  umas only, none owned).
- **Velocity:** Long Straightaways, Long Corners, Professor of Curvature / Corner Adept ○, Homestretch Haste, Inside
  Scoop.
- **Debuffs:** stamina (All-Seeing Eyes, Mystifying Murmur, Stamina Siphon / Stamina Eater, 564 Escapades inherited
  from Gold Ship) and Dominator.

What the gains mean: the sim runner has 1100 Stamina and no recovery of its own, so it runs short on 3200 m; a heal's
gain is what it is worth to a runner at the plan's target, and speed skills are valued for a tiring runner. Position
conditions are assumed met; weather, season and ground conditions aren't evaluated; wit checks are off. A debuff hits a
copy of the debuffer's own style (Late), so debuffs aimed at other styles read 0; score them by the guides.

## Decks (mihono, summary)

- Front / Pace / End: 2 Speed, 1 Stamina, 2 Wit, 1 Group; Late: 2 Speed, 2 Stamina, 1 Wit, 1 Group. The Three
  Goddesses card (Progenitors and Guides) is listed as a must.
- Stamina debuffer: 1 Speed, 1 Stamina, 3 Wit, 1 Pal.
- Owner's decks ([trainee runs](../reference/trainee-runs.md)): **Long-K** for Kitasan Black, **Long** for the others.
  Neither has a Stamina card in the guides' sense; a CM24 career needs Stamina sparks (the guides: 5-6 stars).

## The owner's trainees that fit (Turf A, Long A)

| Trainee | Fit | Why |
|---|---|---|
| Kitasan Black [Gilded Shrine to Glory] | **Ace (Front A)** | Victory Cheer!; tier A-B |
| Mayano Top Gun [Scramble☆Zone] | Front alternate | Front A; Breath of Fresh Air in kit |
| Super Creek [Murmuring Stream] | **Late runner** (Late A, Pace A) | Pure Heart unique; Corner Recovery / Swinging Maestro in kit |
| Rice Shower [Rosy Dreams] | Late runner alternate (Pace A) | Hydrate, Cooldown in kit |
| Manhattan Cafe [Creeping Shadow] | Late runner alternate | tier A-C; Stamina Eater / Siphon in kit |
| Nice Nature [Poinsettia Ribbon] | **Stamina debuffer** | the guides' primary |
| Super Creek [Chiffon-Wrapped Mummy] | stamina debuffer alternate | Mystifying Murmur, Hydrate in kit |
| Grass Wonder, Symboli Rudolf | Dominator debuffers | speed debuff; Rudolf's unique is a good inherit for Late |
| Narita Brian [Maverick], Meisho Doto, Gold Ship, Matikanefukukitaru, Matikanetannhauser | Long A, not in the plan | other outfits are the meta ones (Brian), or no fit |

## Owner's answers (2026-12-09, [decision log](../notes/decisions.md))

1. **Team shape:** the plan's: Front ace + Late runner + one stamina debuffer (the guides say a lone Front struggles
   on 3200 m), not the CM22/CM23 shape of one ace and two debuffers.
2. **CM-mode careers (C4):** Kitasan Black first (the CM23 ruling), **Super Creek [Murmuring Stream] second**. No
   finished career is near the CM24 line yet (Kitasan's best: Stamina 675): each needs Stamina sparks and a gold heal.
3. **League and veterans** (O6, CM23): **Graded**; veterans from **bot careers only**; each career's legacy recorded
   from the next career on. The plan says `league: graded`.

## Method (reproduce)

```
cd tools/sim/uma-skill-tools && npm ci --ignore-scripts    # once per checkout
.venv\Scripts\python tools/cm_skill_check.py --plan config/cm/cm24.yaml --out data/cm/cm24_gains.json
# surface table: gain.ts -c 10811 -g good -s 200242 -N 20 --seed 1 -S <letter> <uma.json>   (Front, the sim stats)
# stamina floor: gain.ts -c 10811 -g good -s 200352 --nsamples 100 --seed 1 --hp <uma.json>, Stamina 600-1800,
#   uma "skills": [] (no heal) and ["200351"] (Swinging Maestro owned)
```

## Not done

- No CM24 dates or Global data yet; re-check mihono, GameTora and neouniver when the notice is out, and Game8 by hand
  (it refuses automated reads).
- Debuff value against other styles isn't simulated (see the gains note).
- `umabot cm-team --plan config/cm/cm24.yaml` reads the plan as is; the picker doesn't check that a slot's skills
  include a gold heal or Stamina sparks.
