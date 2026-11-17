# Community sites, read 2026-11-16 (uma.moe, uma.guide, umamusume.run, GameTora)

Read in the owner's Brave (Claude in Chrome) and the app's built-in browser. uma.moe's parent search sits behind a
Cloudflare check that passes in the owner's own browser only. Everything here is what the sites showed that day.

## Parents worth borrowing (uma.moe Parent Finder)

The owner's 60 veterans are mostly bot-made Maruzenskys with at most 2★ blue sparks, all from the same Kitasan
grandparent. uma.moe lists other trainers' shared legacies; a followed trainer's legacy can be picked at Legacy
Select. Its search API is `GET https://uma.moe/search/query?search_type=inheritance&blue_sparks=<codes>&...` where a
spark code is `factor*100 + stars` summed over the parent and both grandparents (blue: 1 Speed, 2 Stamina, 3 Power,
4 Guts, 5 Wit; pink: 11 Turf, 12 Dirt, 21-24 Front/Pace/Late/End, 31-34 Sprint/Mile/Medium/Long).

Top by parent rank with a full 9★ in one stat, dirt-free (followers = how many already follow; the trainer ID is what
the game's friend search takes):

### Stamina 9★ (the Long trainees' need: Kikuka Sho, Tenno Sho Spring)
| Trainer | Trainer ID | Followers | Rank | Pink |
|---|---|---|---|---|
| Cartesie | 981840399432 | 102 | 25139 | Long 2★, Medium 2★, Turf 3★ |
| BATTLE NO．1 | 465754334938 | 31 | 24969 | Medium 3★, Pace 2★, Long 3★ |
| Pizzamanboy | 156842507574 | 227 | 25113 | Medium 5★, Long 2★ |
| Xlol | 189653094560 | 94 | 25265 | Mile 5★, Long 2★ |
| koyu | 675860675678 | 194 | 24780 | Medium 7★ |
| Robert | 318031652452 | 26 | 24765 | Medium 4★, Turf 3★ |
| MomoyDesu | 316617636874 | 87 | 24889 | Turf 6★ |

### Speed 9★ (every trainee)
| Trainer | Trainer ID | Followers | Rank | Pink |
|---|---|---|---|---|
| D G T | 821018828080 | 276 | 26526 | Long 2★, Medium 2★, Turf 2★ |
| Sheol 9 | 116164827792 | 561 | 26516 | Pace 1★, Turf 3★, Long 3★ |
| KPJ | 650878626760 | 14 | 25411 | Late 2★, Turf 3★, Long 3★ |
| Mnna | 776554363773 | 184 | 25910 | Sprint 3★, Medium 1★, Mile 2★ |
| ValleyOfLillies | 292136988412 | 40 | 25950 | Turf 2★, Late 4★ |

Blue sparks also raise stat caps at the start (uma.guide): 1★ +4, 2★ +9, 3★ +16, 6★ +32, 9★ +48. Affinity
(GameTora's Affinity page, uma.moe's "target" filter) raises how often sparks trigger; it depends on the trainee.

## Champions Meeting 22 "Aquarius Cup" (M9)

Tokyo Dirt 1600 m, soft, snow, winter (February Stakes). uma.moe CM data (Hakuraku, 10 million simulated races,
12,457 players, snapshot 2026-11-16):

| Uma (original outfit) | Style | Field share | Win % | Team win % |
|---|---|---|---|---|
| Agnes Digital | End Closer | 8.4 | 16.3 | 36.9 |
| Copano Rickey | Front Runner | 8.3 | 25.9 | 41.2 |
| **Grass Wonder** (owned) | Debuffer | 7.7 | 0.0 | 43.9 |
| Taiki Shuttle | Pace Chaser | 7.4 | 15.3 | 33.1 |
| Smart Falcon | Front Runner | 5.8 | 11.0 | 31.7 |
| **El Condor Pasa** (owned) | Pace Chaser | 3.9 | 9.0 | 22.9 |
| Oguri Cap | End Closer | 3.2 | 16.8 | 35.0 |
| **Nice Nature** (owned) | Debuffer | 3.0 | 0.0 | 35.9 |
| **Agnes Tachyon** (owned) | Debuffer | 2.9 | 0.0 | 42.8 |

Team shapes: Front Runner + two Debuffers wins 51%; Pace Chaser + two Debuffers 43%. The owner has three of the
meta Debuffers (Grass Wonder, Agnes Tachyon, Nice Nature) in their original outfits. Accel skills that matter
(uma.guide CM22 guide): Angling and Scheming, Victoria por plancha ☆, Budding Blossom, Louder! Tracen Cheer!;
"Forward, March!" and "Got the Spirit!" come from the Grand Concert shop's Dirt hints.

## Grand Concert facts (uma.guide guide, updated 2026-07-20)

- Deck: at least 2 Speed + 2 Wit cards, Light Hello, a flex card; a Stamina card for long races. In our simulator
  the owner's own deck (1 Speed, 2 Wit, Riko, Mayano, Light Hello) still beat that shape with the owner's cards.
- Scenario-link characters: Light Hello, Agnes Tachyon, Silence Suzuka, Mihono Bourbon, Smart Falcon (+2 Performance
  Points each on a facility; gold skill hints at 16 songs by Senior Early November).
- Races give no Performance Points: avoid extra races.
- 18 songs before Girls' Legend U (after Senior Early December) unlock the gold skill "I Wanna Win with You".
- Performance Points: floor((S + F) × 1.15^C + 2L); S = 9 (Wit 5), F facility level, C cards, L link cards.
- Concerts at Junior Late Dec, Classic Late Jun, Classic Late Dec, Senior Late Jun, Senior Late Dec; three songs before
  each for Great Success (+10 all stats, else +3).
- Unique skill levels need fans (turf): 60,000 by Senior Early Feb, 70,000 by Early Apr (and Akikawa bond 60),
  120,000 by Early Dec.

## Other tools seen

- uma.moe: Race Simulator, HP Calculator, Build Optimizer (same race engine as our vendored uma-skill-tools),
  Lineage Planner, Master Data, Team Stadium statistics, CM data per meeting.
- uma.guide: Pull Planner, Deck Builder, Grand Concert song calculator, Team Trials guide (M7), CM guides.
- umamusume.run: collection-aware deck builder, training simulator, 9-star legacy calculator.
- GameTora: Affinity calculator, Race Scheduler, Team Trials scoring, Secret Events, training event helper.
