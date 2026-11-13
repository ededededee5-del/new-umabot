# Grand Concert Career Guide - How to Optimize and get Higher Ratings (tkPmZLgA6sc)

- **URL:** https://youtu.be/tkPmZLgA6sc
- **Channel:** JackieX (JackieUma)
- **Upload date:** 2026-07-23, the day after Grand Concert launched on Global. This comes from YouTube metadata; the video itself shows no date.
- **Length:** 34:45
- **Scenario:** Grand Concert (Grand Live). The presenter uses the Global name; the description jokes about the JP name.
- **Server:** Global. Every game screen is in Global English ("Lessons", "Performance Points", "Concert Info", "Songs Learned", "Concert Bonuses"), and the PC layout has the game on the left and Jukebox/Sparks/Log/Career Profile/Agenda on the right. No advice is JP-only. One caveat on Light Hello versions is under Disagreements.
- **Run shown:** Oguri Cap [Starlight Beat]. Deck is 2 Speed (Maruzensky, Kitasan Black), 3 Wit (Daiwa Scarlet SR, Fine Motion, Mr. C.B.) and the SSR Light Hello (Lvl 30, 0LB, scenario link). The trainee and deck are confirmed by the 15:58 log ("supporters joined") and the 33:45 Career Profile.
- **Chapters (from the description):** 00:00 Intro, 00:35 Sparks, 01:14 Support Cards, 03:04 Deck Ratio, 05:22 Mechanics, 12:21 First 5 Turns, 13:34 Early Career, 14:11 Light Hello, 16:45 Recreation, 18:10 Agnes Tachyon, 18:43 Technique priorities, 21:12 Songs (Junior), 23:26 Token awareness, 23:42 Song saving and energy events, 26:17 Songs (Classic), 28:56 Songs (Senior), 29:23 Unique skill milestones, 30:01 Racing, 31:14 GIRLS' LEGEND U.
- **How this was made:** English captions could not be downloaded. YouTube returned HTTP 429 on six tries. So the speech evidence is **YouTube's Arabic auto-translation of the English auto-captions**, read and paraphrased back into English. Card, song and skill names in the speech are therefore uncertain. Wherever possible, names and numbers are taken from frames instead. I looked at about 75 frames: 40 cue frames at 1024 px, about 30 extra frames, and two contact sheets of 30:30–34:45. Most of the hard data is on-screen slides, cited as "slide" with a timestamp. "Speech" means the translated captions.

## Summary

1. Grand Concert runs on **tokens** (Performance Points: Dance, Passion, Vocal, Visual, Composure). You earn them mostly by training, and rainbow trainings and scenario-link cards (Light Hello above all) give extra. Tokens buy **techniques**, which give instant stats, SP, energy or hints, and buying techniques unlocks **songs**. Songs give a permanent mastery bonus straight away and a **concert bonus** that starts after the next concert.
2. The core loop: unlock Light Hello early and train with her often, rush one or two cards to rainbow, and buy the Friendship-Bonus songs before the 1st concert. Then get 3 (ideally 4) songs before every concert for Great Success (+10 all stats), and 18+ songs by early December Senior for GIRLS' LEGEND U.
3. Don't race except for unique-skill fan milestones or secret events. Energy is worth more than in Trackblazer, so take energy event options, limit Rest and Recreation, and lean on Light Hello's dates for energy and mood. The run shown ended at **UG9, rating 23,655**.

## Rules for the bot

Each rule should be checkable from the screen or the run log. Timestamps are mm:ss.

### Training choice

- **T1. Turns 1–4 (no tokens, Lessons locked): maximise friendship gain. Prefer Wit,** because it costs no energy and saves energy for turn 5. Check: on turns 1–4, the score weights friendship-gauge gain above stats, with Wit as the tie-break. (slide 12:45; speech 12:20–13:20)
- **T2. From turn 5, raise bonds on the facilities with the most cards, normally Speed or Wit,** so those facilities reach rainbow and gain levels. Guts is also good early, because it gives Visual (60 %) and Dance (30 %), the token types songs need most. Check: in Junior, the score adds weight for cards with gauge below orange. (slide 13:45; speech 13:30–14:00)
- **T3. Unlock Light Hello (LH) as soon as possible.** Her repeatable token event only starts after the first training with her. After that, train with her as often as you reasonably can. Check: if LH is not yet unlocked and appears on any non-terrible training, pick it. (slide 15:05; speech 14:00–14:30, 15:30–16:00)
- **T4. Value LH presence at roughly two bond-ups.** A training that raises **3 or more** bonds beats an LH click; an LH click beats 1–2 bond-ups. Check: when scoring, LH on a facility counts as about 2 friendship gains. (speech 15:00–15:30)
- **T5. Getting one or two cards to rainbow fast is better than raising all cards evenly,** because a rainbow gives two token types and doubles token income. This applies most to the best Speed card. Example at 16:40: Speed with a single bond-up on Kitasan Black, who was nearly rainbow, was picked over Wit with 3 cards. Check: if a card can reach orange/rainbow this turn, add a bonus. (slide 16:20; speech 16:00–16:40)
- **T6. Levelling a facility takes 4 trainings, and a higher level also raises its base token yield.** In ties, the more-trained facility wins. (speech 13:30–14:00)
- **T7. Use stronger cards as a secondary tie-break,** for example Kitasan, Tachyon or Asaru. Use this only when two trainings otherwise look equal. (speech 13:50–14:00)
- **T8. Predict token income per training** with the presenter's formula: `(9 + facility_level, or 5 + facility_level for Wit) × 1.15^(cards on the facility) + 2 × (scenario-link cards on it)`. Primary token 60 %, secondary 30 %, one other type 10 %. Speed gives Da/Vi, Stamina Pa/Vo, Power Vo/Co, Guts Vi/Da, Wit Co/Pa. A rainbow adds a second token roll using the same odds. Check: the score's token term uses this; compare it against the "+N" preview on the training screen. (slides 06:15, 07:45; speech 07:30–08:00)

### Energy, mood and rest

- **E1. On turn 4, Rest if energy is at or below about 50 %,** so turn 5 (tokens unlock) starts near full. Check: on turn 4, energy ≤ 55 % means Rest. (slide 12:45; speech 12:30–13:30)
- **E2. Don't Rest by reflex.** Rest only when nothing else works or energy is needed for the next few turns. Prefer other energy sources: LH dates, the Energy technique and energy event choices. Check: the share of Rest turns per run, logged and kept low. (slide 13:05; speech 12:55–13:05)
- **E3. Recreation is low priority.** Use it only if something drops mood early. LH gives mood repeatedly: +1 on the first training with her, a chance of +1 from her repeat event, +1 on the date unlock, every date gives +1, and the end-of-Junior date choice can give +2. Check: Recreation is chosen only when mood is below Normal and no LH date is available. (slides 17:20, 17:45; speech 16:45–17:45)
- **E4. End-of-Junior LH date: take the bottom option (Energy +21, Guts +12)** unless you need the Front Runner or Pace Chaser Savvy hints, or mood is not yet Great. Check: the choice is logged with its reason. (slide 17:20; speech 17:15–17:30)
- **E5. Spend energy before the big-energy LH date.** One date choice gives Energy +70. Use it when energy is low so nothing is wasted. Saving one or two dates for late-Senior mood drops is optional. Check: if energy is above 60 %, hold the date and train instead. (slide 17:45; speech 17:30–18:00)
- **E6. Event options that give energy are worth more here than in Trackblazer,** because energy turns into tokens, bonds and facility levels. Check: the event-choice scorer gives this scenario a higher energy weight than the default. (speech 25:30–26:00)

### Lessons and songs

- **L1. Technique priority: Energy is the strongest but most expensive.** Avoid it early, because it slows song cycling. It gets better later, when more rainbows can stack, and for Summer Camp. Check: before Classic, Energy techniques are bought only when energy is the bottleneck. (slide 18:45; speech 18:30–19:30)
- **L2. The default buys are the cheap stat, SP, two-stat and stat+SP techniques,** used to cycle quickly toward the next song. Never spend the token types the next wanted song needs. Dance and Visual are the scarcest. Check: before buying a technique, `tokens_after >= reserved[next_target_song]`. (slide 18:45; speech 19:00–19:30)
- **L3. Buy a skill-hint technique only when it costs a token type you have plenty of and don't need.** These are expensive and the hint is random. (slide 18:45; speech 19:30)
- **L4. Know the techniques-to-song chain, and that it resets after every concert.** Junior: 1-2-3-4-4-2-3. Classic: 2-2-2-4-5-2-2. Senior: 2-2-2-4-3-2-2. After that the last four repeat. (slide 10:15. A later slide at 10:45 shows the Junior chain as 1-2-3-4-4-2-2-3; see Disagreements.) Check: the bot keeps a `techniques_since_last_song` counter that resets at each concert.
- **L5. Don't buy techniques that can't reach the next song before the concert.** Save the tokens for after the reset instead. Example: in Junior you need 4 more techniques for song 5; if you can only afford 2 before the concert, the counter goes back to 0. Check: if `techniques_needed > affordable_before_concert`, skip techniques. (speech 20:00–20:30)
- **L6. In Classic, stop at 4 songs per concert period.** The 5th song needs 5 techniques, which isn't worth it, so save the tokens for the reset. Check: in Classic, when `songs_this_period == 4`, stop buying techniques except Energy or excess-token ones. (slide 27:20; speech 25:00–25:30, 27:00–27:20)
- **L7. Chain carry-over trick.** If a song is on offer just before a concert, don't buy it yet. After the concert, buying it counts as one technique toward the new chain's first song, which gets you to the next song faster. Downside: its concert bonus slips by one concert, so use the trick only on songs with weak concert bonuses, or when you can't afford a song you missed. Check: optional; it needs an "offered songs persist across a concert" read. (slide 24:10; speech 20:30–21:00, 23:45–24:30)
- **L8. Junior song priority (before the 1st concert).** The three Friendship-Bonus songs (Run n' Run!, Full Speed Ahead! Umadol Power, Here Comes Our Time; each +5 % friendship as a concert bonus) are the safest and most valuable, so make them the 3 songs if you only get 3. The two "Extra Stat Gain +1" songs have mastery bonuses that grow over time, so buy them early if you aim for 4–5 songs. The Smart Falcon song (Speed +1) helps only if the trainee needs Speed help. Check: the song scorer ranks concert-bonus Friendship above the rest in Junior. (slides 21:40, 10:48; speech 21:00–22:30)
- **L9. Before Classic starts, hold Pa 21 and Vi 21** for **Run for Our Dream!** (Skill Pt gain +2, Specialty Priority +5). **Buy it on sight.** Check: in late Junior, reserve `{Pa:21, Vi:21}`. (slides 22:40, 26:30; speech 22:30–22:45, 26:00–26:30)
- **L10. Early Classic: buy any Friendship-Bonus song you missed.** **Our Blue Bird Days** (Speed +2, Specialty +5; Da 21, Vi 42) is also good. (slide 26:45; frame 28:30 shows it learned) Missing Friendship-Bonus songs until the 3rd concert hurts the run badly. (speech 22:00)
- **L11. Before late Classic, hold Da 21, Vo 21 and Co 21** for the **Skill Pt +3** song (Support Event Chance +1). **Buy it immediately when offered.** The Silence Suzuka song **Seven Colors Scenery** (Power +2, Specialty +5) and the Wit+2/support-chain song (Sunbeam Cheer) are next. The Stamina+2 song depends on the build. (slides 26:45, 28:05; speech 28:00)
- **L12. Senior (after the 3rd concert): buy all six last songs as early as possible.** Do the two +10 % Friendship-Bonus songs first, then the four +5 % ones. Check: song scorer, Senior tier. (slide 29:10; speech 28:56–29:20)
- **L13. Song bonus timing:** mastery (orange chevron line) applies at once; concert bonus (purple microphone line) applies **after the next concert**. A concert bonus bought after the 4th concert only affects the last 3 turns. (slide 11:45; speech 30:30–30:45)
- **L14. Spend surplus tokens after the 2nd concert** to cycle techniques, hoping for an Energy technique or a song with an immediate boost before Summer Camp. (speech 28:20–28:40)

### Concerts

- **C1. Schedule:** Junior late December; Classic late June (before summer); Classic late December; Senior late June (before summer); Grand Concert in Senior late December. Check: the turn-counter badge "Concert in N turn(s)" agrees with this. (slide 08:45)
- **C2. At least 3 songs bought since the last concert is the minimum for Great Success (+10 all stats). Fewer gives +3.** Check: before a concert, if the period's songs are below 3 and a song is affordable, buy it. (slide 25:10; speech 08:30–09:00, 24:30–25:00)
- **C3. Target 4 songs per concert and 18+ in total.** Min-maxers get 4–6 before the 1st concert, 4 per Classic concert, and 4–5 in Senior depending on the run. (slide 25:10; speech 24:45–25:30)
- **C4. Every concert raises each token cap by 50 and pays 25 SP per song and 5 SP per technique bought since the previous concert.** Caps seen: /200 in Junior, /350 in Senior January, /400 from the 4th concert on. (speech 08:50–09:10; frames 13:20, 29:20, 30:45)
- **C5. Restart signal:** many min-maxers restart before the 1st concert if the Friendship-Bonus songs don't show up with enough tokens. This is optional for the bot; it is a candidate "abort run" heuristic. (speech 22:00–22:30)
- **C6. Grand Concert confirmation:** the dialog has a "Skip the Grand Concert cutscene" checkbox and Cancel/Start buttons, and no carat cost. Tick skip, then press Start. (frame 31:12)

### Races

- **R1. Don't race optional races.** Grand Concert gives no tokens for racing. Race only (a) for unique-skill fan milestones, (b) for a secret event you need, or (c) in the rare case that every training is very bad and mood is good. Check: in this scenario, optional races are off unless a milestone or secret flag is set. (speech 30:00–30:30)
- **R2. Unique-skill milestones (Senior):** early February 60,000 fans (dirt 40,000); early April 70,000 fans (dirt 60,000) plus Director Akikawa's bond at 3 bars or more (green); early December 120,000 fans (dirt 80,000). Short-distance trainees (Silence Suzuka, Taiki Shuttle, Sakura Bakushin O) usually need extra races; Oguri Cap met them through her goal races. Check: the fan count on the race list screen is compared against the next milestone. (slide 29:30; speech 29:20–30:00)
- **R3. If a milestone race falls on a turn with an excellent training, skipping the milestone can be right.** It depends on the build. (speech 29:45–30:00)

### Skills

- **S1. Scenario-linked skills come from the "Closer Together" main event in early November Senior, which only fires with 16 or more songs.** Each choice hints one skill. You get the gold version only if you have that scenario link (as trainee or card); otherwise you get the white one. Choices, in order: Smart Falcon (Full Speed!/Full Tilt), Mihono Bourbon (Concentration/Focus), Silence Suzuka (Trackblazer/Rosy Outlook), Agnes Tachyon (Come What May/All I've Got), and a fifth choice (Lane Legerdemain). Which character goes with which line is inferred from the speech order and the chibi icons. (slides 11:52; frame 30:45; speech 11:30–12:00, 30:30–31:00)
- **S2. In that event:** with Tachyon you can upgrade All I've Got to Come What May. Focus/Concentration via Bourbon and Lane Legerdemain are good for Team Trials; Lane Legerdemain is also cheap and easy to trigger. Check: pick the choice whose linked character is in the deck or is the trainee, and fall back to the build's skill wishlist. (speech 30:45–31:10)
- **S3. SP is scarcer than in Trackblazer.** That is why the SP songs are buy-on-sight (L9, L11), as is Agnes Tachyon's SP bonus at 3LB/MLB. (speech 26:30)

### Events

- **V1. Opening tutorial event (Tazuna):** pick "No, I think I'm okay." (frame 13:20 log)
- **V2. Light Hello repeat event, after training with her once:** Guts +3, SP +3, **+20 of your lowest token type**, LH bond +7, and sometimes Mood +1. Treat her as the token engine for whichever type is short, Vocal especially. (slide 15:05; speech 07:00–07:30)
- **V3. LH date choices are listed at 17:20 and 17:45** for 0LB. The last date's choices give "See Ya Later!" hint +1 or +3.
- **V4. Energy options are worth more in this scenario** (see E6).

### Deck and parents

- **D1. Deck templates (not fixed; slide 03:10):**
  - 2 Speed + 3 Wit + LH: for a Speed-bonus trainee (15–20 %) with top Speed cards. It relies more on luck.
  - 3 Speed + 2 Wit + LH: for a trainee with 0–10 % Speed bonus or a weaker account. It is the most consistent.
  - 2 Speed + 1 Stamina + 2 Wit + LH: for Medium/Long. The Stamina card is usually Super Creek, for her gold recovery skill. Some Medium builds can rely on Stamina sparks instead.
  - Variants: a Power card (Daiwa Ruby?) or a Guts card (KS Miracle?), or only 1 Wit card in special cases. Card names come from translated speech and are uncertain.
- **D2. At least one Wit card is close to mandatory,** for SP and energy (Wit training restores energy). (speech 03:30)
- **D3. Light Hello is close to mandatory.** Her unique effect is a 30-point energy cost reduction during friendship (rainbow) training. She is a scenario link, so training with her adds bonus tokens. (slides 06:15, 15:05; speech 02:00, 07:00–07:30)
- **D4. Card stat priorities rise in this scenario:** Initial Friendship (faster rainbow), Specialty Priority (more rainbows and facility levels, so more tokens) and Friendship Bonus. Race Bonus matters much less than in Trackblazer. (slide 01:40; speech 01:30–02:00, 07:45–08:30)
- **D5. Scenario-link characters for the gold skills:** Smart Falcon, Mihono Bourbon, Silence Suzuka, Agnes Tachyon, as the trainee or as cards. (speech 11:45–12:00)
- **D6. Parents and sparks:** use pink sparks to reach the aptitudes the target needs, e.g. S distance and S turf/dirt for CM, or A in a running style you want to switch to (e.g. Closer). Stamina sparks can cover Stamina targets for Mile builds. Caps at trainee select are Spd 1600, Sta 1300, Pow 1300, Gut 1500, Wit 1300, and blue sparks raise them (Oguri's started at /1600 /1309 /1364 /1500 /1309). (frames 00:40, 13:20; speech 00:30–01:15, 04:00–04:30)

### End of career

- **F1. GIRLS' LEGEND U plays after early December Senior if you have 18 or more songs.** It gives All Stats +10 and Friendship Bonus +10 % plus the scenario title and skill. Reaching 18 songs is a hard goal. (slide 11:15; speech 11:00–11:15, 24:45–25:00)
- **F2. With 21 songs before the Grand Concert, Lessons shows a technique next to the last 2 songs.** With few turns left, skipping those songs and buying techniques for stats and SP can be better. Check: in the last ~3 turns, songs whose concert bonus can no longer apply are scored only on mastery and immediate value. (speech 32:30)
- **F3. After the Grand Concert there are 3 finale turns,** with goal "Place 1st in URA Finale Qualifier" (EX badge) and the turn badge showing FINISHED. Keep training and spend the tokens left; the presenter was still buying techniques at 32:40. (frames 32:35, 32:40)

## Numbers seen on screen

| Time | What | Values |
|---|---|---|
| 00:40 | Trainee select caps (Kitasan Black shown) | Spd /1600, Sta /1300, Pow /1300, Gut /1500, Wit /1300 |
| 05:45 | Tokens needed for **all** songs (excludes techniques) | Da 252, Pa 201, Vo 150, Vi 275, Co 196 |
| 05:45 | Sample costs | Vocal Training Advanced Class: Power +12 for Vo 24. Sunbeam Cheer: Wit gain +2 / Support Chain +1 for Pa 42, Co 21 |
| 10:48 | Junior songs (before 1st concert) | Power +1/Support Event +1 (Vo21 Co21); Wit +1/Specialty +5 (Pa21 Co21) = Believe in Miracles!; Speed +1/Support Event +1 (Da21 Vi21) = Zero Is Where the Center Stands!; Guts +1/Support Event +1 (Da21 Vi21) = Getaway! Fallin' Love; SP +22/FB +5 % (Da14 Vi16 Co14) = Run n' Run!; Stamina +1/Support Event +1 (Pa21 Vi21) = Ring Ring Diary; Speed +22/FB +5 % (Da32 Vi12) = Full Speed Ahead! Umadol Power; Power +22/FB +5 % (Vo32 Co12) = Here Comes Our Time |
| 11:02 | After 1st concert | Skill Pts +2/Specialty +5 (Pa21 Vi21) = Run for Our Dream!; Speed +2/Specialty +5 (Da21 Vi42) = Our Blue Bird Days; Guts +2/Specialty +5 (Da42 Vi21) |
| 11:03 | After 2nd concert | Stamina +2/Specialty +5 (Pa42 Vo21); Wit +2/Support Event +1 (Pa42 Co21); Skill Pts +3/Support Event +1 (Da21 Vo21 Co21); Power +2/Specialty +5 (Vo21 Co42) = Seven Colors Scenery |
| 11:05 | After 3rd concert | Guts +26/FB +10 % (Da26 Vi42); Speed +26/FB +10 % (Da42 Vi26); Guts +22/FB +5 % (Da12 Vi32); Power +22/FB +5 % (Vo22 Co22); Wit +22/FB +5 % (Pa22 Co22); Stamina +22/FB +5 % (Pa32 Vo12) |
| 11:15 | Special songs | Make debut!: All Tokens +10 / Specialty +5, after turn 4. GIRLS' LEGEND U: All Stats +10 / FB +10 %, Senior early December with 18+ songs |
| 13:20 | Junior pre-debut, 7 turns left, Concert in 19 | Spd 162, Sta 86, Pow 221, Gut 129, Wit 163, SP 147. Tokens 10/200 each. Wit Lvl1 preview Co +9 |
| 15:58 | Log after a Wit Lvl1 training | Speed +4, Wit +7, SP +6, Composure +9; Maruzensky +7, LH +4 |
| 16:40 | 6 turns left | Spd 178, Sta 86, Pow 226, Gut 141, Wit 170, SP 158. Speed Lvl1 preview Da +18 |
| 21:40 | Lessons, tokens | Da 52, Pa 30, Vo 44, Vi 30, Co 42 |
| 23:10 | Lessons, tokens | Da 62, Pa 32, Vo 44, Vi 30, Co 21 |
| 28:30 | Lessons, Classic | Da 54, Pa 84, Vo 48, Vi 16, Co 48. Vocal Training Intermediate Power +8 (Vo16); Group Lesson Intermediate Pace Chaser hint +2 (Pa25); Dancing and Singing Basics Spd +4 Pow +4 (Da8 Vi8) |
| 29:20 | Senior late January, Concert in 10 | Spd 1060/1604, Sta 262/1310, Pow 835/1377, Gut 263/1500, Wit 635/1311, SP 1303. Tokens Da 101, Pa 94, Vo 38, Vi 62, Co 40 (/350). Two cards MAX |
| 30:20 | Fans | 79,959 (Senior late January) |
| 30:45 | Senior early July (summer camp), Mild Hype | Spd 1309/1607, Sta 300/1313, Pow 1128/1391, Gut 380/1500, Wit 745/1312, SP 1748. Tokens 79/23/30/39/44 (/400) |
| 31:10 | Senior early November ("Closer Together") | Spd 1466, Sta 354, Pow 1232, Gut 424, Wit 856, SP 1951 |
| 31:12 | Grand Concert hype level | Special Hype! |
| 32:30 | Active Concert Bonuses (end) | Friendship Training Effectiveness +65 %, Specialty Priority +30, Support Chain Event Frequency Lvl 5 |
| 32:35 | Finale turn 1 (URA Finale Qualifier) | Spd 1511/1607, Sta 382/1313, Pow 1245/1391, Gut 458/1500, Wit 1026/1312, SP 2227. Grand Concert log: Spd +7, Sta +15, Pow +7, Gut +15, Wit +15, SP +150, fans +9000 |
| 32:40 | Last lessons | Tokens Da 35, Pa 32, Vo 46, Vi 34, Co 25. Advanced techniques +12 stat for 24 tokens |
| 33:45 | **Final** | **Spd 1607 (UG), Sta 446 (C), Pow 1304 (UF), Gut 544 (C), Wit 1122 (SS)**. Turf A, Dirt B; Sprint E, Mile A, Medium A, Long B; Front F, Pace A, Late A, End D |
| 34:25 | **Final rank** | **UG9, rating 23,655.** Races 12, wins 10. G1 wins: Arima Kinen, Tenno Sho (Autumn), Osaka Hai. Epithet "Legendary Reprise" |

The presenter called this run far from ideal. Examples: only 35 % Friendship Bonus by Senior summer, and three Wit cards all on one facility late on.

## Disagreements and caveats

- **Junior chain length.** The 10:15 slide says 1-2-3-4-4-2-3. The 10:45 slide says 1-2-3-4-4-2-2-3. Our `02_scenarios.md` has 1-2-3-4-4-2-3. Check this in game before hard-coding it.
- **Last fan milestone date.** The slide (29:30) says **early** December Senior, 120k/80k. `02_scenarios.md` says late December. Use the earlier date to be safe.
- **"Gains halved above 1200".** The presenter says stat gains halve above 1200, so a near-1600 Speed needs about 2000 raw, and 1600 shown acts like about 1400. This mixes two things: the in-race halving above 1200 and training gains. Our doc repeats "gains above 1200 are halved". Check with umasim or master.mdb before using it in scoring. His practical advice (don't chase 1600 on a weak account) still holds.
- **LH vs bonds.** He rates LH as about 2 bond-ups and says a 3+ bond training beats her. MrDrPancakes (oKgEfnwMXIc) says LH beats a 2-friend training after turn 8. The two broadly agree. Here, "LH unlock" comes first.
- **Rainbow distribution.** He says rushing 1–2 cards to rainbow beats raising all cards evenly. That is the opposite of the usual "balance bonds" advice from other scenarios.
- **Energy technique.** He avoids it early because it slows song cycling. Other guides call energy king. He agrees energy is the strongest effect but values cycle speed more in Junior.
- **Light Hello version.** He says "our current version" is usable but a big step down from the SSR, yet his deck uses the SSR at 0LB (Lvl 30). The translated caption is ambiguous. He may mean the free R version, or Global's SSR compared with JP's. This is not resolved.
- **Names from speech.** Card and character names that come only from the translated speech may be wrong: Daiwa Ruby, KS Miracle, Asaru, "Summer Maru". Song names in the tables come from game screens or from our existing doc where they match by effect and cost. The unnamed songs (Power +1, Guts +2, Stamina +2 and the Senior six) are named only by effect.
- **Watching GIRLS' LEGEND U.** He insists jokingly on watching it. The bot should skip cutscenes.

## What a screen-reading bot must recognise

- **Training screen extras** (frames 13:20, 16:40, 29:20):
  - A **"Concert in N turn(s)"** badge under the turn counter. After the Grand Concert it shows **FINISHED**.
  - A left-side **Performance Points** column: Da/Pa/Vo/Vi/Co, each `value/cap`. Caps go 200 → 250 → … → 400.
  - A **"+N" token preview** next to a type when a training is selected.
  - **Token-type badges** above each training button. One badge normally; two on a rainbow, e.g. "Co Pa" above Wit at 29:20.
  - A **"Concert Bonuses (i)"** button.
  - A **Hype Level** badge, e.g. "Mild Hype" (30:45) and "Special Hype!" (31:12).
- **Career home** (30:45): a **Lessons** button (with a red "!" when something is affordable) next to Infirmary and Races. A **"Platinum (i)"** label above the stats; its meaning is unclear, possibly the hype or concert tier.
- **Lessons screen** (21:40, 23:10, 28:30, 32:40):
  - A "Performance Points" header with 5 counts and the text "Select a technique or song to learn."
  - **3 offer cards.** Each has a title, a "Technique" or "Songs" tag, a "Learnable!" banner, effect rows and a "Performance Point Cost" row with 5 costs. On effect rows, an orange chevron marks mastery/immediate and a purple microphone marks the concert bonus. Song cards are purple; technique cards are green.
  - **Buttons:** Full Stats, Concert Info / Songs Learned, Back, Skip, Quick.
- **Log tab lines:** "Learned <name>. Speed went up by 5." Token gains appear as "Composure went up by 9". Concert results show stat, SP and fan totals. This gives a reliable, OCR-friendly check that a purchase or gain happened.
- **Active Concert Bonuses popup** (32:30): Friendship Training Effectiveness %, Specialty Priority, Support Chain Event Frequency Lvl, an Active Songs grid, and Close.
- **Main Scenario Event "Closer Together"** (30:45): 5 coloured choices with character chibis, an "Effects" button, and a Choices side panel listing the hint skills. The panel shows the full trainee stat bar.
- **Grand Concert Confirmation dialog** (31:12): a "Skip the Grand Concert cutscene" checkbox, "Ready to start the concert?" and Cancel/Start. There is no carat cost, so the carat guard must not fire on it.
- **Concert result:** a "GREAT SUCCESS!" banner with Next. The concert music video can play when the skip box is not ticked; you can see this at 31:15–32:20.
- **Finale:** "Finale Underway", an "EX" goal badge, and "Place 1st in URA Finale Qualifier".
- **Career end:** a "CAREER RANK" animation (UG9 and rating), then Umamusume Details (epithet, final stats, aptitudes, support cards, legacy, races and wins), then Career Profile.
- **Start of career:** a Tazuna tutorial event with a "No, I think I'm okay." choice. The Lessons tab and tokens stay hidden for the first 4 turns.

## Frames used

Cue frames are in the scratchpad (`tkPm_frames/watch-4tkp2867/frames/cue_0000–0039.jpg`, at 01:40, 03:10, 03:45, 04:35, 05:45, 06:15, 07:45, 08:45, 09:40, 10:15, 10:45, 11:05, 11:15, 11:45, 12:45, 13:20, 15:50, 16:40, 17:20, 17:45, 18:45, 19:45, 21:10, 21:40, 22:40, 23:10, 23:50, 24:10, 26:30, 27:10, 27:20, 28:05, 29:10, 29:20, 30:20, 30:45, 31:10, 32:10, 32:40, 32:55). Extra frames are at 00:40, 10:48–11:04, 11:52, 13:05, 13:45, 15:05, 15:58, 16:20, 25:10, 26:45, 28:30, 29:30–30:05, 31:12, 32:05–32:35, 33:45 and 34:25. The scratchpad copies are temporary; nothing else was kept.
