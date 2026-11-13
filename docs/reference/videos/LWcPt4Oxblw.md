# How To Make Good Umas in Grand Live (LWcPt4Oxblw)

| Field | Value |
|---|---|
| URL | https://youtu.be/LWcPt4Oxblw |
| Title | How To Make Good Umas in Grand Live |
| Channel | MrDrPancakes |
| Date | Uploaded 2026-07-30 (from YouTube metadata; no date is shown on screen) |
| Length | 33:57 |
| Scenario | Grand Concert (Grand Live), a full run with commentary |
| Server | **Global** (English UI, Steam PC layout with the side panel). Nothing in the video is JP-only. |
| Run shown | [Down the Line] Mejiro Ryan, Late strategy, Medium distance. Built for score, not for CM. Result: **UG4, rating 21,342**. |

Evidence used: the English auto-captions (en-orig), plus about 40 frames read at full resolution. Timestamps are mm:ss in the video. Chapters: 0:00 card selection, 2:49 Junior, 4:28 Classic prep, 7:50 stat gains, 10:34 tokens, 14:28 mid-run pacing, 17:34 Senior, 22:12 summer camp, 26:31 late game and score.

## Summary

1. Build friendships in Junior. Use Light Hello (the Pal / Scenario Link card) early, and buy 3+ songs so friendship-training effectiveness is at least +10% after the first concert.
2. In Classic, chase the skill-point-bonus and specialty-priority songs and keep the five token types balanced. Save tokens so Senior can buy about 5 friendship songs, aiming for +50% friendship-training effectiveness before Senior summer camp.
3. Speed pacing matters most: about 900 at the end of Classic and about 1,200 before Senior summer. At the end, spend all tokens on skill-hint and SP techniques, and buy only cheap skills that match the run style.

## Rules for the bot

Each rule is something the bot can check from the screen. The `[t]` timestamp shows where the video says or shows it.

### Training choice

- **T1.** Before Senior, a training's value includes friendship gain on the cards that are not yet orange/MAX. Prefer a training that lifts a card close to MAX ("online") over a slightly bigger raw stat gain. `[6:17–7:01, 9:30]`
- **T2.** Get the strongest SSR's friendship to MAX first. It is what snowballs the run. Cards that reach MAX quickly are worth extra early clicks. `[8:26–9:30]`
- **T3.** No card is close to MAX and nothing is good? Click Light Hello (the Pal) instead of a weak training. `[6:38, 13:37]`
- **T4.** In Senior, every turn should be a strong training (friendship/rainbow). Don't spend Senior turns on anything else unless it is an emergency. `[12:55–13:16]`
- **T5.** When a song is short by a few tokens, take a raw training whose token badge matches the missing type, even if its stats are weak, so the song can be bought. `[23:11–23:31]`
- **T6.** Speed comes first. Target **about 900 Speed by the end of Classic** and **about 1,200 before Senior summer camp**; past that, the higher the better. Not having enough Speed in Classic is the most common reason runs miss UG. `[15:21–15:41, 23:31, 26:41]`
- **T7.** With a Stamina card in the deck, let Wit end around 800–900. `[15:41–16:01]`
- **T8.** Speed facility at Lv5 early is a big boost. The bot should weight speed-facility level-ups. `[26:18]`
- **T9.** Late Senior, once 1,500 Speed is out of reach, switch the remaining clicks to Wit (the target here was about 1,100). `[29:06]`

### Energy, mood and rest

- **E1.** In Junior, have energy near full by about turn 8, when Light Hello becomes available. Rest just before turn 7 if needed. `[2:46–3:11]`
- **E2.** Running short of tokens for songs usually means energy management is poor: too few Wit clicks. Use Wit training to recover energy instead of extra rests. `[7:21]`
- **E3.** Spend most Light Hello outings in Junior and Classic. Keep 1 (at most 2) for Senior, as a reserve for a mood drop or an energy emergency. `[12:55–13:37, 19:07–19:30]`
- **E4.** Light Hello outings are used for mood (taken for Great mood at `[20:40]`) and to keep energy up in summer camp `[24:38]`.
- **E5.** Hold energy techniques (Facial-Slimming Massage +20, Relaxing Body Massage +30 in the shop) until energy is actually low. Don't buy them early. `[11:34, 19:07, 26:18]`

### Lessons and songs

- **L1.** Junior: buy at least 3 songs before the first concert so friendship-training effectiveness reaches at least +10% (Run n' Run! went from +5% to +10% at `[6:00]`). Falling short of this is one of the two ways a run gets ruined. `[3:11–3:54]`
- **L2.** Keep the five token types (Da/Pa/Vo/Vi/Co) balanced. When one type piles up, spend it first. Treat techniques as a way to balance tokens, not as stat purchases. `[5:57, 19:57, 28:05]`
- **L3.** Classic: friendship-training songs don't help much yet, because rainbows only matter in Senior. Priority: **skill-point-bonus songs**, then **specialty-priority songs**. `[4:54–5:15, 10:11–11:14]`
- **L4.** Start buying in Classic after the first "Inspiration" event (early Classic), unless energy is needed. `[10:33–10:53]`
- **L5.** Among techniques, prefer the cheaper 10-token ones over the 15-token ones. **Don't buy skill-hint techniques early**; they get better value later. `[11:34, 21:29]`
- **L6.** Between a song's immediate gain and specialty priority, take specialty priority. Take a Stamina-gain or Guts-gain song only when the deck has that card type. `[11:34–12:34]`
- **L7.** Before Classic summer camp, save tokens so a skill-point-bonus song can be bought early when it appears. `[14:19–14:39]`
- **L8.** Classic target: at least 3 songs per concert; 4 is better. `[13:58–14:19]`
- **L9.** From late Classic, save tokens for Senior. **Senior target: about 5 friendship songs.** In Senior, red (Passion) tokens are the most valuable because many friendship songs cost Pa. `[17:22–17:42, 20:40]`
- **L10.** Friendship-training effectiveness targets: **+50% before Senior summer camp** gives a strong ace, +40% still works, +30% gives a weaker ace. This run had +40% at `[22:00]`. `[21:01–22:09]`
- **L11.** Planning which tokens to keep is easier with a song/token calculator. The bot equivalent: compute how many tokens of each type the reserved song still needs. `[18:24]`
- **L12.** Early December of Senior: check the song count and buy enough to reach **18 songs** before the final concert. This run reached exactly 18 in early December. `[27:02–27:23]`

### Concerts

- **C1.** Concerts are automatic. The bot just advances through them. The concert-bonus changes take effect *after* the concert (shown on the confirm and Concert Info dialogs). `[6:00, 14:15]`
- **C2.** At 18 songs the final concert plays a special version. The presenter thinks it always grants +10% training effectiveness, but says he is unsure. `[27:44–28:05]`

### Races

- **R1.** Run only goal races. On a goal turn the race list locks the other races ("You can only compete in the goal race"). `[28:00 frame]`
- **R2.** Read the goal text. Mejiro Ryan's Senior goals are **Place 1st** (Takarazuka Kinen, Arima Kinen). The presenter notes that Ryan and possibly McQueen must win, while most others only need top N. The bot must check "1st" versus "top N" and prepare (stats, energy, mood) for must-win goals. `[22:09–22:29; goal banners at 23:30 and 25:45]`

### Skills

- **S1.** For a score-only build, don't buy very expensive golds (for example a 360-SP gold). Buy cheaper skills that match the run's style (here Late Surger) and the distance. `[31:54–32:14]`
- **S2.** Gold skills from Light Hello's event chain are worth getting. They are a reason to keep clicking her. `[13:58]`

### Events

- **V1.** Use Skip/Quick through events. The presenter clicks through quickly. Event choice effects are visible in the side panel's Choices view, as already noted in CLAUDE.md. `[2:45, 8:30, 9:15 frames]`
- **V2.** Light Hello events sometimes pay out a burst of tokens (he calls it a gamble and wins it twice). Clicking her when nothing else is good also gambles for tokens. `[5:15–5:36, 24:59]`

### Deck and parents

- **D1.** The easiest trainees have Speed or Power growth (examples given: Grass Wonder, Vodka, Mejiro Ryan). This Ryan has Power +20% and Wit +10% growth. `[0:00–0:42; 0:30 frame]`
- **D2.** Parents should supply the stats you lack. Borrowing a 9★ parent and pairing it with your own is the simplest route. `[0:42–1:22]`
- **D3.** **Light Hello (Pal, Scenario Link) is effectively mandatory** in this scenario; the presenter values her above a borrowed card. `[2:03–2:46]`
- **D4.** In this scenario, borrowing a strong Speed SSR is better than a Wit SSR because you need about 1,600 Speed. (He borrowed Wit anyway, as a test.) `[1:43–2:24]`
- **D5.** Deck in the run: 3 Speed (2 SR Lv45 + 1 SSR Scenario Link Lv50), 2 Wit (1 SR Lv45 + borrowed SSR Lv50), and Light Hello SSR Scenario Link Lv45. Deck name "2SpeedFTP". `[2:15 frame]`
- **D6.** Easy UF recipe: pick a trainee that doesn't run long races and ignore Stamina. Bring Power sparks. Use 3 Speed + 2 Wit (or 2 Speed + 3 Wit), max Speed, and reach about 1,100 Wit. It needs MLB SRs; without them expect UG6–UG7. `[29:06–29:48]`

### End of career

- **F1.** At the end, spend the remaining tokens on skill-hint techniques (cheaper skills) and SP techniques. Choose hints for skills the build will buy (here Medium, Up-Tempo, Late Surger hints). `[30:08–31:12]`
- **F2.** Keep tokens balanced at the end too. An unbalanced stock can leave you unable to buy any offer in the shop (the presenter's soft-lock warning). Spend the over-stocked colour first. `[30:30–30:52]`
- **F3.** The presenter blames the low UG4 on Wit being too low and Speed not reaching 1,500. Speed and Wit totals drive this build's score. `[32:34–32:55]`

## Numbers seen on screen

| Time | Screen | Numbers |
|---|---|---|
| 0:30 | Trainee Details | Mejiro Ryan [Down the Line], Potential Lv5. Base Spd 120 / Sta 91 / Pow 130 / Gut 98 / Wit 111. Growth Pow +20%, Wit +10%. Turf A, Medium A, Long B, Mile C; Pace A, Late A. |
| 1:15 | Legacy Select | After parents: 120 / 171 / 142 / 98 / 111. Caps 1600 / 1361 / 1309 / 1500 / 1300 (blue sparks raise Sta/Pow caps). Mile B, Long A. 1st legacy sparks: Power 3★, Mile 2★, Triumphant Pulse 1★. |
| 2:15 | Support Formation | Team rank SS 325,437. Deck "2SpeedFTP" (see D5). |
| 3:15 | Training, Junior Pre-Debut | 7 turns left; Concert in 19 turns. 188 / 154 / 186 / 144 / 157, SP 158. All tokens 10/200. |
| 6:00 | Song confirm (Run n' Run!) | SP +22, friendship-training effectiveness +5% → +10%. Stats 259 / 214 / 295 / 176 / 236, SP 285. Hype MAX. |
| 11:30 | Lesson shop | Tokens Da 83, Pa 52, Vo 84, Vi 64, Co 76. Offers cost 10 Co (SP+5), 15 Vi (hint +1), 10 Vo (Power +5). |
| 14:15 | Concert Info, 2nd Concert | Total songs learned 7. Great Hype MAX. Friendship +15%; Specialty +5 → +15; Support Chain Lv0 → Lv1. |
| 15:15 | Training, Classic late Jul | About 514 / 349 / 560 / 285 / 493, SP 978. Token caps /300. |
| 16:15 | Technique confirm, Classic (after summer) | 657 / 354 / 597 / 290 / 526, SP 1009. |
| 18:45 | Active Concert Bonuses, early Senior | Friendship +15%, Specialty +25, Support Chain Lv2; 10 active songs. |
| 22:00 | (speech) | Friendship-training effectiveness 40%. |
| 22:15 | Tenno Sho (Spring) pre-race | 1062 S+ / 498 C / 824 A / 397 D+ / 693 B. Finished 2nd (goal was top 3). |
| 23:30 | Training, Senior early Jun | 1130 SS / 500 / 864 / 411 / 740, SP 1587. Caps 1600 / 1366 / 1360 / 1500 / 1300. Tokens /350. |
| 25:45 | Career home, Senior early Sep | 1279 UG / 519 / 989 / 449 / 783. Hype "Mild Hype". Tokens /400. Goal: Place 1st in Arima Kinen. |
| 27:02 | (speech) | 18 songs reached in early Dec Senior. |
| 27:15 | Technique confirm | 1359 / 519 / 1072 / 455 / 917, SP 2043. |
| 28:00 | Arima Kinen race list | 151,598 fans. Goal: Place 1st. |
| 29:30 | Training, URA Finale | 1419 / 571 / 1155 / 510 / 1028, SP 2407. |
| 29:45 | URA Finale Finals pre-race | **Final: Spd 1445 (UE4) / Sta 571 (C+) / Pow 1188 (SS+) / Gut 513 (C+) / Wit 1028 (S).** Turf A, Medium A, Late A; Late strategy. |
| 31:30 | Learn skills | 2,030 SP to spend. |
| 32:45 | Career Rank | **UG4, rating 21,342** (progress bar toward UG5). |
| 33:00 | Rating Record | 1st 22,928 / **2nd 21,342 (new)** / 3rd 20,229. |

Event-bonus total on the Career Profile panel: EP 147% `[17:05]`.

## Disagreements and caveats

- **Borrow choice.** He says a borrowed Speed SSR is better (D4) but borrowed Wit for the demo, so this run is not his recommended deck. `[2:03]`
- **Resting in Junior (E1)** works against the usual "train Wit instead of resting" practice. He also says to click Wit more for energy (E2). Read E1 as top up energy before Light Hello arrives, not rest often.
- **Specialty-priority over speed-gain songs (L6)** fits the repo notes (`docs/reference/game-knowledge/02_scenarios.md`). The repo's priority list puts Run n' Run! / Full Speed Ahead! / Here Comes Our Time first in Junior, and this video agrees on Run n' Run!.
- **18 songs before the final concert (L12)** matches the repo notes. His claim that the special version always gives +10% training effectiveness is self-flagged as uncertain (C2). Don't encode it as fact.
- **The end-of-run token spend (F1)** agrees with the "spend everything on techniques" advice in `08_videos.md` (Video 2). This video adds skill-hint techniques as the main sink.
- **Stamina was largely ignored** (final 571) because this is a Medium score build. For CM or Long builds he says he would build differently `[0:42–1:02]`. Don't apply T7/D6 to Long runs.
- **The skill buying is a demo.** He limited himself to Late Surger skills so the purchases wouldn't look random `[32:14]`, and the rank came out lower than he expected (UG4 vs. hoped higher). Use the rating as a floor, not a target.
- **Unclear statements:** "don't forget hot spring" `[29:48]` is never explained or shown. The "51" at `[25:45]` is ambiguous (energy or friendship %). The bot should not act on either.

## What a screen-reading bot needs to recognise

**Career/training HUD (Grand Concert additions)** `[3:15, 23:30, 25:45]`
- Calendar box ("N turn(s) left") with a purple **"Concert in N turn(s)"** badge below it. On the goal turn it reads "Concert begins after this turn" `[28:00]`.
- Goal banner, e.g. "Place 1st in Arima Kinen" / "Place top 3 in Kikuka Sho", with a red "Entry criteria met!" line. Parse "1st" versus "top N".
- **Performance Points column** on the left: Da (blue), Pa (red), Vo (pink), Vi (yellow), Co (purple), each "value/cap". Caps seen: 200 (Junior), 300 (Classic), 350 (Senior mid), 400 (Senior late). On a training hover a "+N" preview appears beside one type, and a pink **"N more"** tag shows how many of that type a reserved song still needs.
- **Hype Level** badge ("Mild Hype"; "Great Hype" plus a rainbow MAX bar) and a **"Concert Bonuses (i)"** button that opens the Active Concert Bonuses dialog.
- Training buttons each carry a small **token-type badge** (Vo/Pa/Co/Vi) above the icon, plus a Failure % bubble.
- Stat bar with grade letters (up to UG/UE) and per-stat caps (/1600 Speed, etc.). There is a purple "+N ♪" row above the usual orange gain preview; this looks like the song training-gain bonus (inferred, not stated in the video).
- Career home buttons: Rest, Training, Skills, Infirmary, Recreation, **Lessons** (microphone icon), Races. A "Platinum (i)" label appears above the stats; its meaning isn't explained `[25:45]`.
- Support portraits on the right with friendship bars; "MAX" label when maxed; "HINT" / "!" markers.

**Lessons screen** `[11:30, 12:15, 19:00, 20:45]`
- Header "Performance Points" with five counts. Prompt "Select a technique or song to learn."
- Three offer cards. Each has a title, a **"Technique"** (green header) or **"Songs"** (purple header) tag, an immediate effect (orange chevron), a concert effect (purple mic: "None", "Friendship Training Effectiveness +5%", "Specialty Priority +5", "Support Chain Event Frequency Lvl +1"), and a "Performance Point Cost" row in Da/Pa/Vo/Vi/Co.
- Yellow **"Learnable!"** marks affordable offers. A pink **"Scheduled"** tag marks a reserved song.
- Buttons: Full Stats, Concert Info, Back, Skip, Quick.

**Learn confirmation dialog** `[6:00, 16:15, 17:30, 5:24]`
- Title "Confirmation", item name plus tag. The "Mastery Bonus" section shows a stats preview, with the line "Attribute gains over 1,200 will be halved."
- "Concert Bonus" X → Y ("Takes effect after the concert"), and a "HYPE Lvl UP!" bar.
- "Points Left Over" in five colours. Warning: "Your trainee won't be able to learn the other 2 options." Buttons Cancel / Learn.
- Costs here are tokens only, never carats, but the carat guard should still check every Confirmation.

**Concert dialogs and banners**
- "Concert Info" popup: "2nd Concert", Hype Level, Total Songs Learned, Concert Bonus Changes (three boxes), Set List; buttons Cancel / To Lessons `[14:15]`.
- "Active Concert Bonuses" popup with three bonus boxes, the Active Songs grid, and Close `[18:45]`.
- Full-screen result banners to click past: SONG LEARNED!, TECHNIQUE LEARNED!, HYPE Lvl UP!, Great Hype, HINT Lvl UP!, GREAT SUCCESS! (concert), Grand Concert!, GOAL COMPLETE!, FRIENDSHIP TRAINING!, New Supporters! `[5:45, 8:15, 9:00, 11:45, 14:30, 17:15, 28:15]`.

**Races and end screens**
- Race list on a goal turn: the goal card plus other races greyed out with a lock and "You can only compete in the goal race." `[28:00]`
- Pre-race paddock: race name with grade tag (G1/EX), stats panel with grades, Aptitude, Mood, Strategy plus Change, and View Results / Race buttons `[22:15, 29:45]`.
- "CAREER RANK" screen with rank badge, "Rating N", a progress bar to the next rank, and Next. Then "RATING RECORD UPDATED!" with a top-3 list `[32:45, 33:00]`.

**Side panel (PC)**
- The Log tab lists outcomes such as "Speed went up by 14", "Friendship with X is maxed out" and "Learned the song …", with Lessons entries highlighted in pink. A Career Profile tab shows parents, deck and event-bonus total. Both are useful backups for OCR.
- A "Connecting" overlay at the top right appears often. The bot should wait it out rather than treat it as an unknown screen.
