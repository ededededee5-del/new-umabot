# Parent advisor (`tools/parent_advisor.py`)

Which shared legacies to borrow for each owned trainee, and which trainers to follow so their legacies show up at
Legacy Select. Advice only: the bot never follows anyone or picks a legacy by itself.

## How it decides

- **Groups** come from each trainee's plan distance (`umabot.sim.data.trainee(card).plan.distance`).
- **Blue** (stat sparks, a stat bonus at the start and a higher cap): Long wants Stamina > Speed (Kikuka Sho 3000 m,
  Tenno Sho (Spring) 3200 m); Medium Speed > Stamina; Mile and Sprint Speed > Power (`GROUP_BLUE`).
- **Pink** (aptitude sparks): every aptitude below A that the plan's surface, distance or style needs, or that a
  career goal's distance needs (`data/races.json`): e.g. Tokai Teio is Long B and has Kikuka Sho as a goal.
- **Affinity** with the trainee: GameTora's Global `succession_relation` tables, kept as `data/affinity.json`
  (`--refresh-affinity DIR` rebuilds it). A legacy's affinity = pair (trainee, parent) + the two triples (trainee,
  parent, grandparent) + G1 wins the parent shares with each grandparent. The owner's own second legacy adds the same
  amount to every candidate, so it doesn't change the order.
- **Score** = weighted stars for the trainee's needs (first blue ×1, second ×0.5, each needed pink ×1) ×
  (1 + affinity / 100), the spark trigger chance multiplier: expected stars.
- **Follow list**: per group, the fewest trainer IDs that give every trainee one of its top picks (greedy cover).
- **uma.moe**: `GET https://uma.moe/api/v3/search` (OpenAPI at https://uma.moe/api/docs), spark code
  `<factor id><stars>` (Speed 9★ = `109`, Long 2★ = `3402`), at most 1000 followers (`max_follower_num=999`).
  It needs an `X-API-Key` header (an `uma_k_…` key from the uma.moe account's Settings); in a cloud session the
  network proxy injects the saved key, locally set `UMA_MOE_API_KEY`. Responses are cached in `cache/parent_advisor/`
  (git-ignored), ≥ 1.5 s between requests, `--offline` uses the cache only.

```
python tools/parent_advisor.py                 # live (cached) search, top 3 per trainee + follow list
python tools/parent_advisor.py --offline --json advice.json
python tools/parent_advisor.py --affinity-only # no uma.moe: needs and best parent characters
```

## Recommendations, 2026-11-17

**Not from a live search.** The uma.moe key saved for the cloud environment on 2026-11-17 is refused
(`401 invalid_api_key`, header and endpoint match uma.moe's own docs), so the tool hasn't run live yet. Below: the
needs and best-affinity parent characters (computed, GameTora data fetched 2026-11-17), then the trainers from the
2026-11-16 Parent Finder snapshot (`docs/research/2026-11-16-community-sites.md`) matched to each group by spark
need only: that snapshot doesn't name the parent characters, so their affinity is unknown. Rerun the tool once the
key works; it replaces this section.

### Long

| Trainee | Blue | Pink needed | Best parent characters (pair affinity) |
|---|---|---|---|
| [Gilded Shrine to Glory] Kitasan Black | Stamina > Speed | — | Mayano Top Gun 39, Mejiro Palmer 35, Satono Diamond 33, T.M. Opera O 32 |
| [Maverick] Narita Brian | Stamina > Speed | Mile | Special Week 37, Gold Ship 35, Symboli Rudolf 34, Nice Nature 33 |
| [Creeping Shadow] Manhattan Cafe | Stamina > Speed | Medium | Satono Diamond 27, Mejiro Bright 27, Special Week 25, Narita Brian 24 |
| [Rosy Dreams] Rice Shower | Stamina > Speed | Mile | Symboli Rudolf 39, Mejiro McQueen 37, T.M. Opera O 35, Biwa Hayahide 35 |
| [Murmuring Stream] Super Creek | Stamina > Speed | — | Tamamo Cross 38, Mejiro McQueen 37, Biwa Hayahide 37, T.M. Opera O 36 |
| [Lucky Tidings] Matikanefukukitaru | Stamina > Speed | Mile | Special Week 30, Mejiro Dober 29, Narita Brian 28, Eishin Flash 28 |
| [Clippety-Tippety-Clop] Matikanetannhauser | Stamina > Speed | — | Nice Nature 35, Special Week 31, Narita Brian 30, Mejiro Bright 28 |
| [Red Strife] Gold Ship | Stamina > Speed | — | Mejiro McQueen 37, Tamamo Cross 36, Narita Brian 35, Biwa Hayahide 35 |
| [Rising☆Fortune] Matikanefukukitaru | Stamina > Speed | Mile | Special Week 30, Mejiro Dober 29, Narita Brian 28, Eishin Flash 28 |

### Medium

| Trainee | Blue | Pink needed | Best parent characters (pair affinity) |
|---|---|---|---|
| [Beyond the Horizon] Tokai Teio | Speed > Stamina | Long | Mejiro McQueen 36, Daiwa Scarlet 34, Symboli Rudolf 31, Yaeno Muteki 31 |
| [Emperor's Path] Symboli Rudolf | Speed > Stamina | Mile | T.M. Opera O 40, Rice Shower 39, Biwa Hayahide 36, Super Creek 35 |
| [MB-19890425] Mihono Bourbon | Speed > Stamina | Mile, Long | Ines Fujin 37, Maruzensky 34, Sakura Chiyono O 31, Nishino Flower 30 |
| [Tach-nology] Agnes Tachyon | Speed > Stamina | Mile, Long | Narita Brian 27, Matikanefukukitaru 27, Vodka 26, Nakayama Festa 26 |
| [Chiffon-Wrapped Mummy] Super Creek | Speed > Stamina | — | Tamamo Cross 38, Mejiro McQueen 37, Biwa Hayahide 37, T.M. Opera O 36 |
| [Jokester ☆ Vibes] Tosen Jordan | Speed > Stamina | Long | Yaeno Muteki 29, Tokai Teio 28, Air Groove 28, Agnes Digital 28 |
| [Dot-o'-Lantern] Meisho Doto | Speed > Stamina | — | T.M. Opera O 35, Biwa Hayahide 29, Mejiro McQueen 28, Super Creek 27 |
| [Peak Blue] Daiwa Scarlet | Speed > Stamina | Long | Vodka 39, Agnes Digital 37, Tokai Teio 34, Mejiro McQueen 32 |
| [Scramble☆Zone] Mayano Top Gun | Speed > Stamina | — | Kitasan Black 39, Mejiro Palmer 37, Gold Ship 32, T.M. Opera O 32 |
| [Down the Line] Mejiro Ryan | Speed > Stamina | Mile, Long | Ines Fujin 29, Eishin Flash 27, Nakayama Festa 27, Mejiro Palmer 27 |
| [Get to Winning!] Winning Ticket | Speed > Stamina | Long | Narita Brian 32, Special Week 31, Eishin Flash 31, Biwa Hayahide 30 |
| [Poinsettia Ribbon] Nice Nature | Speed > Stamina | — | Special Week 37, Matikanetannhauser 35, Narita Brian 33, Mejiro Palmer 30 |

### Mile

| Trainee | Blue | Pink needed | Best parent characters (pair affinity) |
|---|---|---|---|
| [Hot☆Summer Night] Maruzensky | Speed > Power | Medium, Long | Mihono Bourbon 34, Taiki Shuttle 27, Ines Fujin 26, Seeking the Pearl 26 |
| [Stone-Piercing Blue] Grass Wonder | Speed > Power | Medium | El Condor Pasa 38, Mejiro Dober 34, Special Week 31, Oguri Cap 31 |
| [El☆Número 1] El Condor Pasa | Speed > Power | Long | Grass Wonder 38, Sakura Chiyono O 34, Agnes Digital 33, Taiki Shuttle 32 |
| [Wild Top Gear] Vodka | Speed > Power | Long | Daiwa Scarlet 39, Agnes Digital 34, Kawakami Princess 34, Mejiro Dober 34 |
| [Empress Road] Air Groove | Speed > Power | Mile | Yaeno Muteki 32, Daiwa Scarlet 30, Tokai Teio 29, Symboli Rudolf 29 |

### Sprint

| Trainee | Blue | Pink needed | Best parent characters (pair affinity) |
|---|---|---|---|
| [Blossom in Learning] Sakura Bakushin O | Speed > Power | Mile | Taiki Shuttle 29, Nishino Flower 27, Yamanin Zephyr 27, Hishi Akebono 26 |
| [Bestest Prize ♪] Haru Urara | Speed > Power | Mile, Long | Smart Falcon 23, King Halo 23, Agnes Digital 21, Curren Chan 21 |
| [King of Emeralds] King Halo | Speed > Power | Medium, Long, Mile | Seeking the Pearl 29, Bamboo Memory 29, Special Week 26, Grass Wonder 24 |

Pair affinity only (the grandparent triples add more): look for these characters as the borrowed parent, ideally
with grandparents from the same list.

### Trainers to follow (2026-11-16 snapshot, matched by need)

| Group | Trainer | Trainer ID | Followers | Why |
|---|---|---|---|---|
| Long | Xlol | 189653094560 | 94 | Stamina 9★ + Mile 5★: Narita Brian, Rice Shower, both Fukukitarus need Mile |
| Long | koyu | 675860675678 | 194 | Stamina 9★ + Medium 7★: Manhattan Cafe (Medium) |
| Long | Pizzamanboy | 156842507574 | 227 | Stamina 9★ + Medium 5★, Long 2★: Kitasan Black, Super Creek, Tannhauser, Gold Ship |
| Medium | Sheol 9 | 116164827792 | 561 | Speed 9★ + Long 3★: Teio, Tachyon, Jordan, Daiwa, Ryan, Ticket, Bourbon need Long |
| Medium | KPJ | 650878626760 | 14 | Speed 9★ + Long 3★, Late 2★: same, the spare if Sheol 9 is full |
| Medium | BATTLE NO．1 | 465754334938 | 31 | Stamina 9★ + Long 3★, Medium 3★: the Kikuka Sho / Tenno Sho (Spring) Mediums |
| Mile | D G T | 821018828080 | 276 | Speed 9★ + Long 2★, Medium 2★: Maruzensky, Grass Wonder, El Condor Pasa, Vodka |
| Mile, Sprint | Mnna | 776554363773 | 184 | Speed 9★ + Sprint 3★, Mile 2★, Medium 1★: Air Groove (Mile), Bakushin O, Urara, King Halo |

Minimum set: **Xlol, Sheol 9, D G T, Mnna** (one per group, each covers its group's most common pink need), then
koyu and BATTLE NO．1 as follow slots allow.

## Tests

`tests/tools/test_parent_advisor.py`, offline: spark codes, affinity sums (Grass Wonder–El Condor Pasa 38, as
GameTora's tool shows), needs per trainee from the real plans, record parsing, scoring, the self-parent rule, the
follow cover, the cache. The search fixture (`tests/tools/fixtures/parent_advisor/search_stamina.json`) follows
uma.moe's `SearchResponse` schema with invented trainers; replace it with a recorded response once the key works.
