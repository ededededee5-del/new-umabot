# Grand Concert career runs on YouTube: search log (2026-11-13)

Goal: full or near-full Grand Concert careers (Global/EN, Steam) showing turn-by-turn choices and the final rating, to learn how to reliably reach S (14,500+) and S+ (15,900+).

## How the search was done
- Web search (Claude WebSearch, Exa) and YouTube search through `yt-dlp ytsearch` with about 14 queries ("grand concert full career", "grand live S+", "UG rank grand concert", "f2p S+", "turn by turn guide" and so on).
- About 120 unique hits were screened by title, channel, length, date and description. Transcripts were pulled for the shortlisted ones (YouTube captions via the watch skill; Exa's page text when YouTube rate-limited caption downloads).
- Excluded as already sent by the owner: mIB8xBRyK1Q, oKgEfnwMXIc, tkPmZLgA6sc, LWcPt4Oxblw, Rgrwkf8fjSQ. Also already transcribed in `docs/reference/game-knowledge/08_videos.md`: P0gRK14KemI (TopCutTactics) and JxslvCLERug (MrDrPancakes).
- Observation: almost every full Grand Concert run published on Global is UG or better. Nobody uploads S/S+ runs with commentary; S+ titles that turned up were either finale-only clips or other scenarios. So the picks are runs whose **decision rules** are clearest, with the understanding that a bot following the same rules with a weaker deck should land in the S–SS band.

## Picked (3)

| Video | Channel | Trainee | Result | Why picked | Notes file |
|---|---|---|---|---|---|
| [Understanding Grand Live/Grand Concert: A General Guide & Full Scenario Run](https://www.youtube.com/watch?v=pa784w7_9bE) (2026-07-30, 23:36) | La Luunee | Mejiro McQueen, Long/Pace | UG5, 22,014 | Simplest, most rule-like loop (rainbow → Light Hello → Light Hello recreation; cheapest technique to advance songs; hold a song over a concert; 18 songs). Shows the lessons-per-song cadence table on screen. Global. | `run-pa784w7_9bE.md` |
| [The Easiest Long Career in Grand Concert](https://www.youtube.com/watch?v=mFAAdyQvFrI) (2026-10-21, 34:21) | MaybeVoid | Grass Wonder [Saintly Jade Cleric], Long/Late | UG8, 23,393 | Most recent (Oct 2026 meta), full live commentary of nearly every click: when to take Wit for energy, when to recreate, song parking, energy fishing in Senior, end-of-career spending. Global. | `run-mFAAdyQvFrI.md` |
| [Umamusume: Grand Live - Guide + Full Runthrough!](https://www.youtube.com/watch?v=kdsnygXu6dI) (2026-07-28, 1:01:26) | Junior | Oguri Cap [Starlight Beat], Mile | UG4, 21,449 | Weakest deck of the three (four SR at Lv45, SSR Tachyon Lv45, borrowed Light Hello), ordinary parents, slow beginner commentary of a whole run. Closest to a realistic bot setup. Global. | `run-kdsnygXu6dI.md` |

### What all three agree on (the bot's baseline loop)
1. Junior: bonds first; Wit for energy; click Light Hello early (mood, extra points).
2. Rainbow > training with Light Hello > Light Hello recreation > rest. Recreate the turn before summer camp.
3. Lessons: buy the cheapest technique that advances the song counter; songs in the order Friendship Training Effectiveness > training skill-point gain > Speed/Wit gain > Specialty Priority. Schedule a priority song you can't afford yet.
4. At least 3 songs per concert (aim for 4); hold a learnable song across a concert when short; 16 songs by Senior Early November (scenario-link gold skill event) and 18 by Senior Early December (Special Hype, "I Want to Win with You").
5. Race goals only (plus a G1 if a fan goal is short). No energy techniques until Senior when out of energy. Spend every point on techniques before the end.
6. Final stats in all three: Speed 1337–1574, Wit 1154–1290, Power 964–1179; all UG4–UG8. S+ (15,900) is far below what this loop produces with these decks, so the bot's S/S+ target leaves a wide margin for weaker cards and imperfect reads.

## Candidates screened and skipped

### Full runs with commentary (good, not picked)
| Video | Channel | Result | Why skipped |
|---|---|---|---|
| [Full Playthrough of Our Grand Concert/Grand Live Scenario](https://www.youtube.com/watch?v=-t_nRxRqky4) (2026-07-22, 44:27) | markillus | ? | Launch-night first look; the player is still learning the scenario. Worth a skim for first impressions only. |
| [Grand Concert (Live) Showcase With Kitasan Homeless Deck, UG9 Blind Run](https://www.youtube.com/watch?v=V263mGPOMCM) (2026-07-22, 46:14) | DorDyl | UG9 | **JP server** footage (says it is his first GL run on JP), chaptered by year. Same author as the owner's Rgrwkf8fjSQ. Good second choice if a JP perspective is wanted. |
| [This is OUR GRAND CONCERT](https://www.youtube.com/watch?v=MIBtHRnqy70) (40:41) | MaybeVoid | ? | Same channel as a pick; earlier (launch-era) video. |
| [Taiki Shuttle FULL UG9 RUN in GRAND CONCERT!](https://www.youtube.com/watch?v=bGRxa6IjpQE) (2026-08-16, 47:50) | AZLarlar | UG9 ("scenario record") | Strong run, but a sprinter; the bot's first targets are mile/medium/long trainees. Good later reference for sprint builds. |
| [Get UG RANK without SSRs! Grand Live Training Scenario Guide](https://www.youtube.com/watch?v=ez0SJXXVaxw) (2022-08-30, 16:39) | Miss Nekopon | UG | **JP**, 2022, recorded at JP launch with a different card pool. Useful for "SR-only deck" ideas. |
| [Reach UG7 Rank Maruzensky in Grand Live Scenario](https://www.youtube.com/watch?v=CZYUY53UMtU) (2022-10-03, 35:09) | Butaosu | UG7 | **JP** 2022, no description of choices. |
| [Gold Ship Training Gameplay, Reached UG1 with SR Cards!](https://www.youtube.com/watch?v=Gxc1f2uUoJ0) (2026-08-18, 36:23) | UmaStorm | UG1 | SR-heavy deck, Global; interesting for weak-deck bots, but caption language is Indonesian. Candidate for a later frames-only study. |
| [Grand Concert Is Not As Difficult As You Think.](https://www.youtube.com/watch?v=IFQYsIchd_I) (26:01) | Momen | guide | Mechanics guide (token odds per facility: about 60 % main token, 30 % secondary). Not a full run. |

### Full runs without commentary (frames only)
| Video | Channel | Result | Note |
|---|---|---|---|
| [UF1 Grand Concert Demonstration Run, No commentary](https://www.youtube.com/watch?v=UVOdZZH_lbc) (2026-07-22, 36:23) | Victoria Frontier | UF1 | From the author of "The Minmaxxer's Guide to Grand Concert" (Jl87u31Loz8, 107k views). Best uncut reference for exact turn-by-turn clicks, but needs a frame-by-frame pass (no speech). Top pick for a later frames study. |
| [Grand Concert Full Career Run (Seiun Sky, 20336 Rating Pts)](https://www.youtube.com/watch?v=_UwRqSCIYM8) / [Ines Fujin, 19926](https://www.youtube.com/watch?v=QcgBb8GcYzo) | Phu Nguyen Gaming | UG1 / SS+ | PC/Steam footage, uncut. Useful as fixture-style footage of the Steam layout. |
| UG Rank series (Mejiro McQueen 2_cnRlnqa88, King Halo KRzmypN1WDA, Haru Urara ixoGBi1XsGo, Summer Maruzensky lZa79_so1RU, Sakura Bakushin O umyo76ppEzM) | Uma Global Enjoyer | UG1–UG5 | Global, uncut, deck and legacy listed in the description. No commentary. |
| ~25 "UGx Rank <trainee> Grand Concert Full Career" videos (e.g. StQofZr73Sw Kitasan UG6, eEl4eTSTZbM Seiun Sky UG7, V9M9zsqsszY Tokai Teio UG9) | Thunderkisser | UG–UG9 | Huge per-trainee library, Global, no commentary. Good for per-trainee deck/stat targets later. |
| [Ug7 Rank, Grand Live Full Run (Global)](https://www.youtube.com/watch?v=rsF4olJZvv4) | Chun | UG7 | No commentary. |
| [Umamusume Global, Gran Concert full walkthrough, UG rank](https://www.youtube.com/watch?v=4RlH8IwoSLI) | House Of RPGs | UG+ | Music only. |
| [UF9 Rank, Grand Live Full Run (JP)](https://www.youtube.com/watch?v=GxuXfug4DBU) | Uma JP Enjoyer | UF9 | **JP**, very high end. |
| Roughsody (p9__mBKfxV8 UG8, 6qjLYzbIYvQ Daiwa), Rose (S6VtCLsF27g Urara UG), CreamMoon (EB5BZHJFCWI Zephyr UF), ToumaZ-san (Zazukhr1iM8 Taiki UF), RAGNAR (g2tk1cHhELc El Condor UF), mintyfreshbreath442 (l_P42ZAgaI8 Suzuka UF) | various | UG–UF | Uncut runs, little or no commentary. |

### Not what we need
- "[Umamusume: Pretty Derby] 1st Grand Live with <trainee> with S+ Rank" (Dream Island: 92qJPPmLomc T.M. Opera O, 2TKp6YjJ7E4 Vodka, 3AV4cjOQn60 Meisho Doto, bKV7HK0PJqc Daiwa, mByeFyLmWWg Kawakami, yv670F_rTLs Bakushin): S+ results, but 11–15 minute clips of the Grand Concert finale, URA and assessment only, no training.
- "Meisho Doto Accidentally Hit S+" (MaybeVoid, 7oc8VjlmTZk): S+, but **Unity Cup** (Riko, team rank, Zenith), not Grand Concert.
- "[16,428 Score] Full S+ Rank Run in Global Server (Biwa Hayahide)" (Uma no Kami, QeAuzOEUihk) and the 14,636 / 15,103 runs from the same channel (ytXs2PpRLZ0, 3M29gqSd9ME): **Unity Cup**, not Grand Concert. The channel's format (uncut S/S+ run) is exactly what we want; check it again if it posts Grand Concert runs.
- Story playthroughs, gacha streams, OST uploads.

## Guide videos to study later (not full runs)
| Video | Channel | Why |
|---|---|---|
| [The Minmaxxer's Guide to Grand Concert](https://www.youtube.com/watch?v=Jl87u31Loz8) | Victoria Frontier | 107k views, min-max theory; pairs with the UF1 demo run above. |
| [Grand Concert / Grand Live: Comprehensive Overview & Strategy Guide](https://www.youtube.com/watch?v=Tu97NGjHLxo) (47:57) | LightBirb | Long, systematic overview. |
| [A Comprehensive Guide To Grand Live/Concert](https://www.youtube.com/watch?v=yPkiWMJra3U) | Momen | Mechanics. |
| [Grand Concert Is Not As Difficult As You Think.](https://www.youtube.com/watch?v=IFQYsIchd_I) | Momen | Token odds per facility, common mistakes. |
| [[Umamusume] Our Grand Concert Scenario Guide](https://www.youtube.com/watch?v=6Yxi1qInUic) | MooMooCows | Popular overview. |
| [Grand live UF guide](https://www.youtube.com/watch?v=2kk66qOUhQw) | Karma | UF-level tips. |
| [Start Umamusume the RIGHT Way in Grand Live](https://www.youtube.com/watch?v=7tmT4tKu-Ug) | The Rookie Trainer | Beginner. |
| [NEW Grand Live Scenario Guide!](https://www.youtube.com/watch?v=XIIHGXE0ivg) | Willy Patt | Pre-launch overview. |
| [How to Play Upcoming Scenario GrandLive (GrandConcert)](https://www.youtube.com/watch?v=BTuSOhqc7uo) | CreamMoon | 40 min full guide. |
| [You WILL Regret Playing Grand Concert Without THIS](https://www.youtube.com/watch?v=u2c2QTIhZEM) | UmaTactics Pro. | Day-1 guide (already listed in 08_videos.md). |

## Text sources seen while searching
- uma.guide Grand Concert guide (concert turns: Junior Late Dec, Classic Late Jun, Classic Late Dec, Senior Late Jun, Senior Late Dec; 3 songs = Great Success +10 all stats vs +3; +25 SP per song and +5 SP per technique learned between concerts; each concert raises point caps by 50).
- umamusu.wiki Grand Concert page (18 songs + Great Success → special GIRLS' LEGEND U; GIRLS' LEGEND U is given in Senior Early December).
- Game8 song tier list (top songs: "Run for Our Dream!" Classic first half and "Grow Up and Shine!" Classic second half, both training skill-point gain).

## Tooling notes for the next session
- `yt-dlp` and `ffmpeg` were installed with winget (`%LOCALAPPDATA%\Microsoft\WinGet\Links`); that folder may need adding to PATH in Git Bash.
- YouTube rate-limits caption downloads (HTTP 429) after a burst of metadata calls. Exa's `web_fetch_exa` on a YouTube URL returns the full transcript text (no timestamps) and works as a fallback.
- Default caption selection can pick an auto-translated track (one came back in Arabic); pass `--sub-lang en`.
