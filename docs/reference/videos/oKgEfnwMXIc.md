# Simple Fixes To Get Better Grand Live Runs (oKgEfnwMXIc)

- **URL:** https://youtu.be/oKgEfnwMXIc
- **Channel:** MrDrPancakes
- **Upload date:** 2026-07-23 (from YouTube metadata; no date is shown in the video)
- **Length:** 14:31
- **Scenario:** Grand Live, which is the Global "Grand Concert" scenario. The UI in the video is Global English ("Lessons", "Concert Info", "Performance Points", "Scheduled Races"), and the PC layout matches ours (game on the left, Jukebox/Sparks/Log/Career Profile/Agenda panel on the right).
- **Server:** Global. Nothing in it is flagged as JP-only. The presenter says "Grand Live" (the JP name) throughout.
- **How this was made:** English auto-captions (en-orig) plus about 60 frames at 1024 px, and extra contact sheets/crops at 0:08–0:18, 1:05–2:00, 7:45–8:50, 10:20–10:55, 11:35–11:58 and 13:05–13:25. A lot of the advice is only in on-screen text slides, not in the speech. Those slides are cited by timestamp below.

## Summary

1. Grand Live is a snowball scenario. Rainbow (friendship) trainings make tokens (Performance Points), tokens buy songs, and songs raise Friendship Training Effectiveness and Specialty Priority, which make more rainbows. A run that has no rainbow online by the end of Junior year is dead.
2. Junior year matters most. Before turn 8, build friendship. After turn 8, a 3-friend training beats Light Hello (LH), and LH beats a 2-friend training unless a card is about to go rainbow. Keep energy up so you don't have to rest. Get at least 3 songs, ideally 4, before every concert.
3. Spend tokens steadily. Don't hoard them. Buy the songs whose concert bonus (the bottom/purple line) is Friendship Bonus, Specialty Priority or Skill Pt gain. Aim for about 900+ Speed by the end of Classic. Stop balancing stats once Senior year's big rainbows arrive.

## Rules for the bot

Each rule has a check. Timestamps are mm:ss in the source video. "Slide" means on-screen text and "speech" means the captions.

### Training choice

- **T1. Turns 1–7 (pre-debut): maximise friendship gain.** Pick the training with the most support cards whose friendship gauge is not yet orange/MAX, and try to get at least one card to rainbow before debut. Check: the turn counter is below 8 and the score weights friendship-gauge gain above raw stats. (speech 5:24–5:40)
- **T2. Turn 8 onward, priority order:** a training with 3 or more friendship (rainbow) cards, then a training with **Light Hello** on it, then a training with only 2 friendship cards. Exception: if a card's gauge is one click from orange/rainbow, take that training over LH. Check: the decision log shows the tier used. (slide 5:50, speech 5:40–6:05)
- **T3. Pick rainbows by token colour.** When several rainbow trainings score about the same, prefer the one whose Performance-Point badge (Da/Pa/Vo/Vi/Co above the button) matches the colour the next technique or song needs. Check: the tie-break uses the PP badge and the current lesson costs. (slide 7:05)
- **T4. Later in the run (Classic onward), just take the rainbows.** Chasing LH versus rainbows is only a Junior-year question. (slide 8:15–8:33)
- **T5. Don't click Power** in the usual Speed/Wit decks. Power comes from rainbow side-gains and Power-bonus cards (Summer Maruzensky). Check: Power training is picked only when it is a rainbow or has a high-value event. (speech 4:24–4:30)
- **T6. 20% Speed-growth trainee with a budget 3-Speed deck: give Wit clicks extra weight,** because Wit falls behind. (slide 2:50)
- **T7. Senior year: stop balancing Speed, Power and Wit.** Take the biggest rainbow, whatever its stat. (slide 10:36)

### Energy, mood and rest

- **E1. Avoid Rest.** Don't drain energy on back-to-back Speed rainbows if that forces several rests later. Keep a buffer so that rainbow turns aren't lost to resting. Check: count the rests per run, and use a soft energy floor before high-failure trainings. (slide 1:05: energy management is key, and resting is what you want to avoid)
- **E2. Be at good energy when turn 8 starts,** because that is when LH and rainbow chasing begin. (slide 5:50)
- **E3.** Mood was GREAT in every training frame shown (5:50–12:45). The video gives no mood advice. Use our general rules.

### Lessons and songs (Performance Points)

- **L1. Song count gate per concert:** at least 3 songs bought before each concert is the floor, and 4 is the target. Check: before each concert, `songs_bought_this_section >= 3` (warn below 4). The career starts with one song already owned; that one doesn't count. (speech 6:09–6:29, 7:30–7:50)
- **L2. Spend tokens steadily, in batches each section, never hoard to the end.** If you save up, three techniques in a row can all ask for the same colour and lock you out of the song page. Check: the bot opens Lessons every time it can afford the cheapest option and buys. (slides 6:58–7:20)
- **L3. Buy songs early.** The instant (top/orange) bonus applies straight away, and the concert (bottom/purple) bonus starts after the next concert. Check: if a priority song is affordable, buy it now rather than later. (speech 11:57–12:38)
- **L4. The bottom/purple line (concert bonus) is the most important.** Rank by bottom line: Friendship Training Effectiveness = Specialty Priority = Training Skill Pt Gain, then Support Chain Event Frequency, then anything else. Use the top/orange (instant) line only as a tie-break: "+2 Training Speed Gain" beats "+22 Power". (slide 12:00 "The bottom comes after the concert. The top is instant.", slide 12:10)
- **L5. Must-buy songs:** any song whose bottom line is **Friendship Training Effectiveness** (+5% and especially +10%), **Specialty Priority** (+5), or whose top line is **Skill Pts / Training Skill Pt Gain**. The SP song comes first when there's a choice. (speech 8:53–9:34)
- **L6. Song priority table shown (year 1 pool),** to seed a priority list: Believe in Miracles (Wit Training +1 / Specialty Priority +5): High. RUN×RUN (Skill Pts +22 / Friendship +5%), Full Speed Ahead! Umadol Power (Speed +22 / Friendship +5%) and Here Comes Our Time (Power +22 / Friendship +5%): Great value. Zero is Where the Center Stands (Speed Training +1 / Chain +1) and Go This Way (Power Training +1 / Chain +1): Good value. Ring Ring Diary and Run Away! Fallin' Love (Stamina/Guts Training +1 / Chain +1): Low. (frame 0:42, again at 9:32) Note that the game showed "Getaway! Fallin' Love" at 12:10. Match on the in-game name.
- **L7. Keep the token balance even.** Track the Performance Points needed for the remaining priority songs before the next concert, then add a colour-shortage term to training choice (see T3). A simplified version: keep blue (Da) and yellow (Vi) high. (speech 6:49–7:09, 12:59)
- **L8. If you can't afford a song before a concert, end the turn with a song showing on the lesson page.** A song that was showing before the concert keeps its old (cheaper) price afterwards. Check: a pre-concert lesson step tries to reach a song page even when no purchase is possible. (speech 7:44–7:55, slide 7:50: the song keeps the previous section's price)
- **L9. Each lesson pick locks out the other two options.** The confirm dialog says so. Treat every pick as final and plan around it. (frames 6:15, 9:20)
- **L10. Optional:** a Grand Live song calculator (uma.guide) shows the PP needed per concert. It is good input for the token-balance model in L7. (12:45–13:00)

### Concerts

- **C1. Read the "Concert in N turns" counter** (under the turns-left box). Don't hard-code the schedule. Observed: 19 turns away at Junior pre-debut, 9 at Junior Early Aug, 4 at Classic Late Apr, 4 at Senior Late Apr, 11 at Senior Early Jul. (frames 5:50, 7:18, 12:45, 9:58, 11:26)
- **C2. Use Concert Info to check the run.** It shows Hype Level, Total Songs Learned, and Concert Bonus Changes (Friendship Training Effectiveness, Specialty Priority, Support Chain Event Frequency as current ▶ after-concert). (frames 7:44, 9:15, 10:55)
- **C3. Friendship-bonus target:** about 45% Friendship Training Effectiveness by the second summer (Classic summer). The presenter calls this his own high-roll target, not the meta. Use it as a "strong run" flag, not a gate. (speech 10:36–11:00, 11:37)

### Races

- **R1. Every race turn is a lost rainbow/token turn.** Trainees with many forced early races (Vodka, shown at 9:55) need more luck. Trainees with few interruptions (Taiki Shuttle) snowball better. Check: don't add optional races in Junior/Classic unless a goal needs them. This is our inference from the speech. (speech 9:34–10:16, slide 9:58)
- **R2.** The video doesn't cover race choice or race strategy beyond R1.

### Skills

- **S1. Value SP sources:** SP songs (L5), borrowing Tachyon (gold skill plus SP bonus) or Mr. C.B. (SP bonus). (speech 4:08–4:49, slide 4:51)
- **S2.** The video gives no skill-buying advice. SP seen: 1658 at Senior Late Apr, 2035 at Senior Early Aug, 2092 at Senior Late Sep.

### Events

- **V1. Use Skip/Quick.** Both buttons are on every career screen in the video.
- **V2. Support card events can give Performance Points.** "Another Day's Hard Work!" gave +20 Dance (Da), +3 Skill Pts and +3 Guts at 11:20. Count PP when scoring event choices.
- **V3.** Light Hello appears in story events as well as on trainings (11:38). The video gives no event-choice advice.

### Deck and parents

- **D1. Light Hello is always in the deck.** (speech 2:23)
- **D2. Deck by the trainee's Speed growth** (slides 2:25–3:30):
  - 20% Speed: 2 Speed + 3 Wit + LH (best), or 2 Speed + 2 Wit + flex. 3 Speed gives too much Speed, so only use it while learning or with a weak deck.
  - About 10% Speed: 3 Speed if the speed cards are weak, 2 Speed if they are strong. Use 3 Wit if that gets more rainbows.
  - 0% Speed: 3 Speed + 2 Wit is close to mandatory. The Wit cards must activate often (high Specialty Priority). Daiwa Scarlet SR is called the most reliable early snowball card.
- **D3. Check Specialty Priority before adding a card.** A strong card with low Specialty Priority shows up as a rainbow too rarely. (speech 3:04–3:30, frame 3:30)
- **D4. Borrow slot:** Tachyon (gold skill + SP) by default. Summer Maruzensky if you bring only 2 Speed cards or no Speed card with a Power bonus. Tachyon is fine if the trainee has 20% Power growth. For a Wit borrow, Mr. C.B. (SP, higher Specialty Priority) beats Fine Motion/NN (big clicks but rare). (speech 4:08–5:09, slide 4:51)
- **D5. Parents/sparks:** not covered.

### End of career and run triage

- **X1. Early abort checks** (the presenter restarts runs; for us these are flags, and aborting is an owner policy decision):
  - Only 2 songs bought by the first concert: the presenter restarts. (7:30)
  - No consistent rainbow by the end of Junior year: run is dead. (slide 8:41)
  - No Friendship +10% and no SP song before the second summer: weak run. (9:13)
- **X2. Stat pace check:** at least 900 Speed (900–1000 is good) at the end of Classic, and about 500 in each other stat you're trying to max. Low Power/Wit at the start of Senior is fine, because Senior rainbows catch up. (slide 10:28, speech 10:16–10:36)
- **X3. You don't need 1600 Speed** (the Grand Live Speed cap). (speech 11:37)
- **X4.** The video doesn't show a final-turn skill spend or the career-end screens, apart from the finished trainee at 0:12.

## Numbers seen on screen

| Time | Screen | Numbers |
|---|---|---|
| 0:12 | Umamusume Details, T.M. Opera O [New Year, Same Radiance!], nickname "1stGL", epithet Legendary Reprise | **Rating 24,611, rank UF1.** Speed 1575 (UD7), Stamina 705 (B+), Power 1058 (S+), Guts 600 (B), Wit 1302 (U-grade, sub-letter not readable). Aptitudes: Turf A, Dirt E, Sprint G, Mile D, Medium S, Long A, Front C, Pace A, Late A, End G. |
| 5:50 | Training, Junior pre-debut, 7 turns left, concert in 19 | Speed 192 / Stamina 139 / Power 173 / Guts 141 / Wit 159, SP 175. Stat caps: Speed 1600, Stamina 1348, Power 1325, Guts 1504, Wit 1300. Performance Points 10/200 each. |
| 6:15 | Lessons | PP Da 31, Pa 23, Vo 44, Vi 30, Co 56. Techniques cost 10 of one colour for +5 stat. |
| 7:44 | Concert Info, 1st Concert | Great Hype, 4 songs learned. Friendship Training Effectiveness +0% ▶ +10%, Specialty Priority +0 ▶ +10, Chain Event Lvl 0. |
| 8:05 | Training, Junior Late Oct | 394 / 207 / 304 / 210 / 231, SP 471. PP Da 48, Pa 67, Vo 3, Vi 1, Co 24 (cap 200). Failure 7% on Speed Lvl 2. |
| 9:15 | Concert Info, 4th Concert (a bad-run example) | Mild Hype, 13 songs. Friendship +15% ▶ +20%, Specialty Priority +30, Chain Lvl 3. |
| 9:20 | Song confirm preview | Speed 947 (A), Stamina 415 (C), Power 688 (B), Guts 392 (D, +26), Wit 537 (C), SP 1592. Text: "Attribute gains over 1,200 will be halved." |
| 9:58 | Career home, Senior Late Apr, concert in 4 | 1062 / 491 / 781 / 448 / 542, SP 1658. PP Da 39, Pa 11, Vo 16, Vi 63, Co 58 (cap 350). Hype "Mild Hype". Badge "Gold". |
| 10:55 | Concert Info, 4th Concert (good run) | Great Hype, 16 songs. Friendship +15% ▶ +35%, Specialty Priority +30, Chain Lvl 3 ▶ 4. |
| 11:26 | Career home, Senior Early Aug | 1178 (SS) / 530 / 875 / 521 / 609, SP 2035. PP cap 400. Badge "Platinum". |
| 11:51 | Training, Senior Late Sep, concert in 6 | 1225 / 535 / 912 / 524 / 654, SP 2092. Two support cards at MAX friendship. |
| 12:45 | Training, Classic Late Apr, concert in 4 | 537 / 310 / 364 / 288 / 251, SP 760. PP cap 250. |
| 12:54 | uma.guide calculator | Need by Live 1: Da 67, Pa 21, Vo 53, Vi 49, Me 68. Need by Live 2: 130, 42, 53, 133, 68. |
| 10:28 | Slide | Pace target: 900 Speed at the end of Classic, 500 in other maxed stats. |

## Disagreements and caveats

- **"Attribute gains over 1,200 will be halved"** is shown on the song-purchase confirmation (9:20). `docs/reference/game-knowledge/03_rating_and_rank.md` says the rating doesn't halve stats above 1200 and only races do. The in-game text is about stat *gains*, which is a different thing. Check this in game before the scorer values gains above 1200.
- **Light Hello on a training versus a 2-friend rainbow:** the video ranks LH higher after turn 8. Our `04_career_strategy.md` mentions LH only as a Pal date that replaces Rest. Both can be true, but the scorer needs a separate "LH present on this training" term.
- **The "45% by second summer" target** is the presenter's own high-roll number (he says he doesn't know the meta figure). His own good-run example only reached +35% Friendship at the 4th concert. Use it as a soft flag.
- **Run restarts:** the presenter restarts weak runs freely. Our bot's policy on abandoning careers isn't decided, and TP is spent per career. Treat X1 as flags until the owner decides.
- **2 Speed + 3 Wit for 20% Speed trainees** goes against the common "3 Speed" habit from Unity/URA. The video says 3 Speed is acceptable while learning.
- **The 07_bot_improvements.md note** ("≥ 3 songs per concert, spend everything at the end") partly conflicts with L2: the video says to spend steadily during each section, not only at the end.
- Song names differ between the calculator and the game ("Run Away! Fallin' Love" versus "Getaway! Fallin' Love"). Match on in-game OCR text or the cover image.

## What a screen-reading bot needs to recognise

- **Top-left status block** (Training and Career screens): a turns-left box, and **"Concert in N turn(s)"** in a purple box under it. Also Goal text with "Entry criteria met!", an energy bar, and the mood pill (GOOD/GREAT).
- **Performance Points panel** (left edge): five rows, **Da, Pa, Vo, Vi, Co**, each with value/cap. The cap grows during the career (200 in Junior, 250 in Classic, 350 and then 400 in Senior). Gains show as "+N" next to a row on hover. A "5 more" tag appeared next to one row (9:58); the video doesn't explain it.
- **Hype Level badge** above the PP panel ("Mild Hype", "Great Hype"), and a **"Concert Bonuses"** button with an info icon below it.
- **A "Gold"/"Platinum" pill** above the stat bar on the Career home (9:58, 11:26). The video doesn't explain it; it may be a concert or hype grade. Capture a fixture before using it.
- **Training buttons:** each has a small coloured PP badge (Da/Pa/Vo/Vi/Co) above it. Some show two badges, for example Da plus Co on Speed (12:45). The badge says which token colour the training gives.
- **Support icons** on the right of Training, with friendship gauges. "MAX" is the friendship-max label. Light Hello has her own icon.
- **Career home buttons in this scenario:** Rest, Training, Skills, Infirmary, Recreation, **Lessons** (can carry a "Scheduled" tag) and Races. In summer camp, Rest and Recreation merge into "Rest & Recreation" (11:26).
- **Lessons screen:** title "Performance Points" with a PP row, then "Select a technique or song to learn." and three cards. Each card has a green **Technique** or purple **Songs** label, an orange top effect (instant), a purple bottom effect (concert bonus; "None" on techniques), a **Performance Point Cost** row in five colours, and a "Learnable!" tag when affordable. At the bottom are "Full Stats", "Concert Info", Back, Skip and Quick.
- **Learn confirmation:** "Spend performance points to learn this song?" with a red warning "Your trainee won't be able to learn the other 2 options." and Cancel/Learn buttons. The song version also shows a stat preview, "Takes effect after the concert." and a "HYPE Lvl UP!" bar. There is no carat cost on this dialog, but the carat guard still applies.
- **"Scheduling Complete" popup:** song name, effects, "Song added to schedule.", Close.
- **Concert Info modal:** "Nth Concert" banner, Hype Level, Total Songs Learned, "Bonuses will update after the concert.", three boxes (Friendship Training Effectiveness, Specialty Priority, Support Chain Event Frequency) in current ▶ new form, Set List covers, Close.
- **Concert performance cutscene** with a "1st Concert" banner (7:50). It needs a skip/advance handler.
- **Event banners:** "Support Card Event", "Trainee Event" (for example "Summer Camp (Year 3) Ends", "Get Well Soon!", "Hot and Cool"), and Light Hello dialogue. The result text can include PP colours ("Dance went up by 20").
- **Side panel (PC):** Jukebox, Sparks, Log, Career Profile, Agenda, Item Request, Menu. The Log tab lists lesson results under a pink "Lessons" header, for example "Learned the song …", "Hype Level went up.", "Speed Bonus went up by 1." (11:55). This is useful for confirming a purchase.
- **Agenda → Scheduled Races** grid (Junior/Classic/Senior tabs, Early/Late month cells, "Goal" tags) is visible beside the game at all times on PC.
- **"Connecting"** text in the top-right during server waits (8:33, 11:38). Treat it as a wait state, not an unknown screen.
