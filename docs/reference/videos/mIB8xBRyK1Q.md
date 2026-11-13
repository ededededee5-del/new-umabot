# BEST Grand Live Guide! (EVERYTHING Explained) (mIB8xBRyK1Q)

| Field | Value |
|---|---|
| URL | https://youtu.be/mIB8xBRyK1Q |
| Title | BEST Grand Live Guide! (EVERYTHING Explained) \| Umamusume: Pretty Derby |
| Channel | Static Nexus |
| Date | Uploaded 2026-07-27 (from YouTube metadata; no date is shown on screen) |
| Length | 27:01 |
| Scenario | Grand Concert (the presenter says "Grand Live"/"Grand Life"; the in-game name is Our Grand Concert). A guide with infographics, then a full run with commentary. |
| Server | **Global** (English UI, Steam PC layout with the side panel: Jukebox / Sparks / Log / Career Profile / Agenda). Nothing in the video is JP-only. |
| Run shown | [Starlight Beat] Oguri Cap, Mile/Medium goals (NHK Mile Cup, Mile Championship, Tenno Sho Autumn, Arima Kinen). Deck: Light Hello (SSR Pal, Scenario Link), 2 Speed, 1 Stamina, 2 Wit. Legacy: Rice Shower + a guest. Won the URA Finale. **No final rating or rank screen is shown.** |

Evidence used: English auto-captions, plus about 75 frames: 41 cue frames, 22 extra stills and 7 contact sheets (one frame every 4 s from 16:00 to 26:56). The English captions are YouTube auto-translations. Some passages came through untranslated (Ukrainian), and I translated them. Spoken numbers were often garbled, so every table value below comes from frames. Timestamps are mm:ss in the video.

## Summary

1. The scenario runs on Performance Points (PP), five types (Dance, Passion, Vocal, Visual, Composure). They come from training, not races, and buy techniques and songs. Songs raise hype and give a mastery bonus now and a concert bonus after the next concert.
2. Deck: Light Hello + 2 Speed + 2 Wit, with the free slot as Wit (sprint/mile) or Stamina (medium/long), and no Power cards. Bank PP all of Junior. Buy techniques with the PP types you have most of, and protect Dance and Visual.
3. Main trick, "song saving": unlock the last song list before a concert but buy it after the concert. It then counts toward the next lesson cadence. Exceptions: friendship-bonus songs before Senior summer, and nothing gets saved after the 4th concert, because songs can't be bought after the Grand Concert.

## Rules for the bot

Each rule is something the bot can check from the screen. `[t]` is where the video says or shows it.

### Training choice

- **T1.** Friendship training is the main PP engine. A normal training pays one PP type: per the presenter, about 60 % primary, 30 % secondary, 10 % other. A friendship training pays the primary type plus a second one, usually the type you are shortest on. Prefer friendship trainings. `[02:20–03:00]`
- **T2.** Each facility's PP types (primary / secondary): Speed Da/Vi, Stamina Pa/Vo, Power Vo/Co, Guts Vi/Da, Wit Co/Pa. The badge above each training button shows the token(s) this turn will pay (one or two letters). Read the badge, not the table. `[02:25, frames 10:05, 19:45, 24:55]`
- **T3.** PP per training goes up with facility level and with the number of cards on it. See the table under Numbers. Wit pays about half (Lv1: 6–10), but it is energy-positive. Score PP as part of each training's value. `[01:40–02:00]`
- **T4.** Junior, from turn 1 until the first concert: build bond fast. Train where the most cards are and level supports toward the 80 bond (orange) threshold. `[09:40–10:20]`
- **T5.** From Light Hello's first post-training event onward, check every turn which facility she is on. With her on a training, each such training has a 45 % chance of +20 PP in your lowest type. With her on a friendship training, that training costs 30 % less energy, on top of her card's own discount. Add a bonus to any training that has Light Hello. `[05:40–06:20, 10:20–10:40]`
- **T6.** No friendship training this turn (for example the first summer-camp turn)? Pick the facility with Light Hello. `[19:40]`
- **T7.** Wit is the energy-positive PP source. Friendship Wit with a friendship-recovery card restores extra energy. Use it to fund more training turns instead of resting. `[02:00, 07:00–07:40, 09:00, 16:20]`
- **T8.** Speed is the main stat; take it toward its 1600 cap. Power needs no cards because Speed training also raises Power. `[06:40–07:00]`
- **T9.** When a scheduled song is short on one PP type, a training whose badge pays that type may beat a bigger stat gain, if the song pays off right away. Example: in Senior summer he took Stamina (Pa) over Speed to buy Hoppity Sunny Days at once. `[24:15–24:40]`

### Energy, mood and rest

- **E1.** Before turn 8 (when Light Hello arrives and the scenario starts), resting is fine. Arrive at turn 8 with high energy. `[10:00–10:20]`
- **E2.** After the first concert, energy is the main constraint. Sources, in order: Wit friendship trainings, energy events, the five Light Hello recreation outings, and the "Relaxing Body Massage" technique. `[16:00–16:40]`
- **E3.** Before each summer camp (Classic and Senior, early July), make sure energy is almost full on the last June turn. Use a Light Hello outing, Wit friendship, or buy Relaxing Body Massage (Energy +30 for 30 PP of one type). `[18:00–18:40, 22:40–23:00]`
- **E4.** In camp, if energy is low, no training is good and Light Hello is absent, rest rather than waste the turn on a bad training. `[24:40–25:00]`
- **E5.** "Rest with Light Hello" means the Recreation menu → Light Hello (5-step Event Progress). Save outings for energy emergencies and pre-camp top-ups. His first plain Rest came in Senior June. `[20:22 frame, 22:56–23:00, 25:00]`

### Lessons and songs

- **L1.** Junior: **do not open the Lessons screen at all** before the first concert turn (Junior Late Dec). Bank PP up to the cap; the cap starts at 200 per type. `[10:40–11:00]`
- **L2.** Choose techniques by cost, not by effect, and ignore the bonus. Pay with the PP types you hold most of, usually Pa / Vo / Co, and **protect Dance and Visual**. Across all songs, Da (252) and Vi (275) are the most demanded. `[11:20–11:50, 12:40–13:00]`
- **L3.** Each technique row offers 3 options. Learning one locks the other two; the confirm dialog says so. `[13:30, 16:45 frames]`
- **L4.** Lesson cadence: the number of techniques needed to unlock the next song list. The counter resets after each concert.
  - Before 1st concert: **1-2-3-4-4-2-3**
  - Before 2nd–4th concerts: **2-2-2-4-5-2-2**
  - Before Grand Concert: **2-2-2-4-3-2-2**

  The current cadence is not shown by the game. The banner in the video is an edit overlay, so the bot must track it itself. `[04:12 table; 11:25, 15:05, 23:20 frames]`
- **L5.** Before the 1st concert, the goal is song count, not song quality: fill the hype bar. Pick the cheapest songs given your PP. Exception: always take "Zero Is Where the Center Stands!" (Speed training +1); it maxed his hype. `[12:20–13:20, 16:45 table]`
- **L6.** **Song saving.** Once hype is full, keep buying techniques until the next song list unlocks, then leave it unbought and run the concert. Right after the concert, buy that song, or Schedule it if PP is short. It counts as one technique toward the new period's cadence (needs 1 instead of 2). It also costs fewer points than a post-concert technique, because technique tiers get pricier after each concert. `[13:40–15:40]`
- **L7.** Exception to L6: a friendship-training-effectiveness song before summer camp, or any 4th-period friendship song. Buy it before the concert, because concert bonuses only start after the next concert. Save a song only when no friendship song is on the list. `[18:40–19:00, 21:40–22:20]`
- **L8.** Don't push for one more song list if the next unlock (for example 4 or 5 techniques) can't be reached before the concert. Save what you have instead. `[19:00, 20:40–21:20, 23:00]`
- **L9.** Can't afford a wanted song? Use Schedule (dialog: "Not enough performance points. Schedule this song?"). Later the game shows a "Schedule Notification" with **To Lessons**; follow it and buy. `[14:40, 19:52, 20:49 frames]`
- **L10.** Song priority per period, from the on-screen tables:
  - 1st period: Zero Is Where the Center Stands!, then every friendship-bonus song, ignore the rest.
  - 3rd period: Grow Up, Shine! (skill-point gain +3, chain +1) first, then the two cheapest to fill hype; save the rest for Year 3.
  - After the 4th concert: all six friendship-bonus songs, two of them +10 %, before Senior summer camp. Start buying right after the 4th concert.
  - Before each summer camp: also take songs whose mastery bonus raises training gains.

  `[16:45, 17:28, 21:53, 19:20, 24:00]`
- **L11.** **After the 4th concert, stop saving songs.** After the Grand Concert (Senior Late Dec) only techniques can be bought, never songs. Senior July to December is the last window. `[23:40–24:00]`
- **L12.** From Senior November on, open the song list each turn and add up the PP types the remaining songs need. Don't spend those types on techniques. He lost 2 songs because he spent Visual on a technique and then ran out of it (Vi 1 left, both missing songs needed 21 Vi). `[25:40–26:10]`
- **L13.** On the Grand Concert turn, buy every song you can afford before starting the concert. `[26:10–26:20]`
- **L14.** Gold scenario skill "I Wanna Win with You" requires 18 songs learned by Senior Early December plus Great Success at the Grand Concert. Without both you get "On the Way to Our Dream". Track the song count against 18. `[21:53 table]`
- **L15.** The song count is shown via the info (i) button next to the hype level, as "Learned x/23". `[17:20–17:25]`

### Concerts

- **C1.** Five concerts on fixed turns: Junior Late Dec, Classic Late Jun, Classic Late Dec, Senior Late Jun, and the Grand Concert in Senior Late Dec. The turn box reads "Concert begins after this turn". `[01:20, 11:10, 18:15, 21:05, 22:56 frames]`
- **C2.** On a concert turn the screen has two buttons, **Lessons** and **Concert** (Goal). Do lessons first (L6/L7/L13), then Concert → "Ready to start the concert?" → Start. `[19:09 frame, 26:16]`
- **C3.** Each concert gives: stats (+10 seen), new supporters, +50 to every PP cap, +10 PP of each type (+5 more per type if the trainee is scenario-linked), and switches on the concert bonuses of songs bought before it. `[14:20, 19:00–19:20, 01:45 table]`

### Races

- **R1.** Races give no PP, so race far less than in Trackblazer. Run the career goals and G1 goals and spend the rest of the turns training. `[00:40, 07:20, 21:00]`
- **R2.** After the Grand Concert: three training turns, then the three URA Finale races. `[26:20]`

### Skills

- **S1.** Skill points and techniques can still be spent on the career-complete screen. Leftover PP should go to techniques there. `[26:40]`
- **S2.** "Closer Together" (Senior Early Nov) has 5 choices, each giving hint +1 to one skill: Full Tilt, Focus, Rosy Outlook, the Agnes Tachyon option, and a bottom option. The presenter calls the bottom one useless and says front-runners can take Focus. For medium distance he took the Tachyon option. Pick by the hinted skill, which the side panel lists exactly. `[25:20–25:30]`

### Events

- **Ev1.** "Proposal! A New Single": top Passion +20 / bottom Composure (Mental) +20, both with Akikawa bond +10. Pick the PP type you need. `[01:45 table]`
- **Ev2.** "Tracen Idol": top Energy +15 / bottom Passion +20. Take Energy unless energy is already high. `[01:45 table]`
- **Ev3.** Inspiration in Classic April and Senior April: a green spark (a parent's unique skill) also raises stat caps, based on that parent's growth stats (Rice Shower: Stamina and Guts). Informational; nothing to click. `[17:40–18:00, 22:20–22:40]`

### Deck and parents

- **D1.** Base deck, always: Light Hello (SSR Pal, Scenario Link) + 2 Speed + 2 Wit. Free slot: Wit for sprint/mile, Stamina for medium/long. Never Power. 3 Speed + 2 Wit is fine if the trainee's growth bonus suits it. `[05:20–08:20]`
- **D2.** Legacy (3-star blue sparks): sprint/mile → Power + Power; mile/medium → Power + Stamina; medium/long → Stamina + Stamina. `[07:50 table]`
- **D3.** Card picks: favour high Specialty Priority and high starting friendship gauge. Wit cards with a friendship-recovery bonus are better. `[08:20–09:00]`
- **D4.** Each Scenario Link card on a facility adds +2 PP to that training. `[01:45 table]`

### End of career

- **End1.** Check the remaining songs before Senior Early December (L12), buy everything before the Grand Concert (L13), then 3 training turns and the URA Finale. `[26:00–26:30]`
- **End2.** On the career-complete screen, spend the remaining PP on techniques and the skill points on skills before finishing. `[26:36–26:45]`

## Numbers seen on screen

**PP per training, before bonuses** `[01:45]`

| Facility Lv | 1 card | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Lv1 (non-Wit) | 10 | 11 | 13 | 15 | 17 |
| Lv2 | 11 | 12 | 14 | 16 | 18 |
| Lv3 | 12 | 13 | 15 | 18 | 20 |
| Lv4 | 13 | 14 | 16 | 19 | 22 |
| Lv5 | 14 | 15 | 18 | 21 | 23 |
| Lv1 Wit | 6 | 6 | 7 | 9 | 10 |

PP caps by period: 200 at the start, then 250, 300, 350 and 400 after the 1st–4th concerts. Seen at 10:05, 17:35, 19:45, 22:56 and 24:55.

**Total PP needed for every song** `[11:50]`: Da 252, Pa 201, Vo 150, Vi 275, Co 196.

**Technique costs**: basic 10 of one type; intermediate 16 (or split, e.g. 10+6, 14+10, 12+12); advanced 24 of one type. Relaxing Body Massage costs 30 of one type for +30 energy (Da at 11:25, Pa at 25:35). Group Lesson (skill hint) costs 15 → 25 → 30 by tier. `[11:25, 15:30, 23:05, 25:50]`

**Song tables**

First concert period `[16:45]`:

| Song | Mastery | Concert bonus | Cost |
|---|---|---|---|
| Here Comes Our Time | Power +22 | Friendship +5 % | 32 Vo 12 Co |
| Run n' Run! | SP +22 | Friendship +5 % | 14 Da 16 Vi 14 Co |
| Umadol Power☆ | Speed +22 | Friendship +5 % | 32 Da 12 Vi |
| Zero Is Where the Center Stands! | Spd training +1 | Chain rate +1 | 21 Da 21 Vi |
| Believe in Miracles! | Wit training +1 | Specialty +5 | 21 Pa 21 Co |
| Go This Way | Pwr training +1 | Chain rate +1 | 21 Vo 21 Co |
| Ring Ring Diary | Sta training +1 | Chain rate +1 | 21 Pa 21 Vi |
| Getaway! Fallin' Love | Guts training +1 | Chain rate +1 | 21 Da 21 Vi |

Third concert period (Classic summer to end of Year 2) `[17:28]`:

| Song | Mastery | Concert bonus | Cost |
|---|---|---|---|
| Grow Up, Shine! | SP bonus +3 | Chain rate +1 | 21 Da 21 Vo 21 Co |
| Seven Colors Scenery | Pwr training +2 | Specialty +5 | 21 Vo 42 Co |
| Sunbeam Cheer | Wit training +2 | Chain rate +1 | 42 Pa 21 Co |
| Hoppity Sunny Days♪ | Sta training +2 | Specialty +5 | 42 Pa 21 Vo |

Fourth concert and beyond (Senior) `[21:53]`:

| Song | Mastery | Concert bonus | Cost |
|---|---|---|---|
| My Favourite Treasure Box (in game: "Precious Treasure Box") | Speed +26 | Friendship +10 % | 42 Da 26 Vi |
| Fanfare For The Future | Guts +26 | Friendship +10 % | 26 Da 42 Vi |
| Present March♪ | Power +22 | Friendship +5 % | 22 Vo 22 Co |
| Dream Sky | Wit +22 | Friendship +5 % | 22 Pa 22 Co |
| The World's at Our Whim | Stamina +22 | Friendship +5 % | 32 Pa 12 Vo |
| Sky-blue Spring | Guts +22 | Friendship +5 % | 12 Da 32 Vi |

No table was shown for the 2nd concert period (Classic Jan–Jun). Other songs seen in game: "Hey, Guess What!" (Training Guts Gain +2, Specialty +5, 42 Da 21 Vi). `[24:20]`

**Active concert bonuses**
- After the 1st concert: friendship training +5 %, Specialty Priority +10, Support Chain Lvl 2. `[04:30]`
- 2nd concert preview: friendship +5 % → +10 %, Specialty +10 → +15. `[17:22]`
- After the 4th concert: friendship training **+40 %**, Specialty Priority **+25**, Support Chain **Lvl 5**. `[22:30, 23:25]`

**Song count**: 7/23 at Classic Late Jan `[17:25]`. 16 songs (not counting the debut song) by Senior summer `[23:20]`. He appears to have finished 2 songs short, both needing Visual. `[26:00–26:10]`

**Trainee stats (Speed / Stamina / Power / Guts / Wit, skill points)**

| When | Spd | Sta | Pow | Guts | Wit | SP | Seen at |
|---|---|---|---|---|---|---|---|
| Junior Pre-Debut, 5 turns left | 198 | 185 | 180 | 138 | 155 | 193 | 10:05 |
| Classic Late Jan | 347 | 318 | 330 | 256 | 289 | 691 | 17:19 |
| Classic Late Jun | 494 | 402 | 428 | 264 | 375 | 881 | 17:35 |
| Classic Early Jul (camp) | 518 | 420 | 442 | 287 | 385 | 994 | 19:45 |
| Classic Early Dec | 678 | 514 | 525 | 364 | 429 | 1158 | 06:10 |
| Senior Late Jun | 1126 | 700 | 791 | 456 | 552 | 1742 | 22:56 |
| Senior Late Aug | 1189 | 760 | 834 | 511 | 571 | 1981 | 24:55 |
| Senior Late Sep | 1203 | 808 | 839 | 550 | 576 | 2001 | 25:05 |
| Senior Early Nov | 1258 | 817 | 887 | 582 | 652 | 2148 | 25:20 |

Stat caps on screen: 1600 / 1375–1385 / 1338–1342 / 1500–1504 / 1300. The caps rose slightly after inspirations.

**End of run**: "Grand Concert FINISHED" `[26:30]` and "URA Finale Champion!", Goal "Challenge Complete" `[26:36]`. **No final stats, rating or rank screen is shown.**

## Disagreements and caveats

- **Junior lessons.** This video says don't open Lessons until the first concert turn and buy everything then. The MrDrPancakes video (`LWcPt4Oxblw.md`) also aims for 3+ songs before the 1st concert. The two are compatible; this one is stricter about not spending early.
- **Cadence for the Grand Concert period.** The speaker says the cadence stays the same from the 2nd to the 4th concert. That matches the table, but the table and the in-game frames show the Grand Concert period is 2-2-2-4-**3**-2-2, not 5.
- **PP cap increase.** The caption says the 2nd concert raises caps by 15 (a translation garble). The table and frames show +50 per concert.
- **Song name.** The table says "My Favourite Treasure Box"; the Global UI says "Precious Treasure Box". Use the in-game name for OCR.
- **Unverified claims.** The 45 % / +20 PP Light Hello event, the 30 % energy cut, and the 60/30/10 token odds come from the presenter. Frames don't verify them. Treat them as priors to check against logged runs.
- **Garbled passage.** The caption about Light Hello's first event (+10 mood/speed/stamina/power instead of the permanent effect) is a garbled translation. Low confidence.
- **Aggressive strategy.** Song saving trades safety for efficiency, and the presenter's own run still missed 2 songs. The bot needs the PP-type accounting in L12 to avoid the same mistake.

## What a screen-reading bot must recognise

- **Training screen extras.** Turn box with "Concert in N turn(s)", "Concert begins after this turn", or "?" (before turn 8). A left-side Performance Points panel: five bars Da/Pa/Vo/Vi/Co with "value /cap", a "+N" preview gain, and orange "**N more**" tags (PP still needed for a scheduled song). A "Concert Bonuses (i)" button. A PP-type badge (1–2 letters) above each training icon. `[10:05, 17:35, 19:45]`
- **Main career screen.** A Hype Level badge (Mild Hype → Great Hype MAX → Special Hype) with an (i) button. Buttons: Rest, Training, Skills, Infirmary, **Recreation**, **Lessons**, Races. `[17:19, 22:56]`
- **Lessons screen.** PP bank row; "Select a technique or song to learn."; three cards. Technique cards have green headers, song cards purple. Cards carry "Learnable!" and "Scheduled" tags and a cost row with five type icons. Buttons: Full Stats, Concert Info, Back. `[11:25, 12:15, 15:05]`
- **Learn confirm dialog.** Mastery Bonus, stat preview, "Points Left Over", "Spend performance points to learn this technique?", a red warning that the other 2 options will be locked. Buttons: Cancel / Learn. `[13:30, 16:45]`
- **Schedule dialog.** "Not enough performance points. Schedule this song?" Buttons: Cancel / Schedule. Then a "Scheduling Complete" popup (Close). `[20:49, 20:48]`
- **Schedule Notification popup.** "The song you scheduled can now be learned." Buttons: Close / To Lessons. `[19:55]`
- **Banners.** "SONG LEARNED!", "TECHNIQUE LEARNED!", "HYPE Lvl UP!", "Training Bonus UP!", "New Supporters!", "Bonuses Updated!" (Close / Confirm), "2nd/3rd Concert Begins!", "Grand Concert FINISHED". `[13:30, 14:25, 18:15, 19:20, 26:30]`
- **Concert Info dialog.** Concert name, Hype Level, Total Songs Learned, "Bonuses will update after the concert", Set List. Buttons: Cancel / To Lessons. `[17:22]`
- **Songs Learned dialog.** Album grid with "Learned x/23" (Close). `[17:25]`
- **Active Concert Bonuses dialog.** Three boxes (Friendship Training Effectiveness, Specialty Priority, Support Chain Event Frequency Lvl) and the Active Songs grid. `[04:30, 23:25]`
- **Concert turn screen.** Concert title with hype level, buttons **Lessons** and **Concert** (red Goal tag). Confirmation: "Ready to start the concert?" with Cancel / Start. `[26:16, 19:09]`
- **Recreation dialog.** Light Hello row with Friendship Gauge and a 5-step Event Progress; trainee row; Cancel. `[20:22]`
- **Main scenario events** (green "Our Grand Concert" label): "Bring Back the Grand Concert!" (turn 8, scenario unlock), "The First Concert Begins!", "After the First Concert", "Closer Together" (Senior Early Nov, 5 choices), "After the URA Finale Finals". `[09:35, 11:10, 14:25, 25:20, 26:36]`
- **Video overlays to ignore.** The cadence banner across the top ("1 (0/1) - 2 - 3 …"), "SONG SAVING" / "PROGRESS INFO" cards, and circles drawn on the frames are the presenter's editing, not game UI. Don't cut templates from them.
