# 02 · Scenario mechanics (Global: URA, Unity Cup, Trackblazer, Grand Concert, plus Grand Masters coming Dec 2026)

All scenarios have 78 turns: 72 calendar turns (24 per year), then 6 finale turns. Summer camp is early July → late August in Classic and Senior (4 turns each, all facilities Lv5).
Unique skill level-ups (URA, Grand Concert, Grand Masters): 60k fans by early Feb Senior, 70k fans plus a green Akikawa bond by early Apr Senior, 120k fans by late Dec Senior. Dirt/low-turf umas need 40k/60k/80k. Each level is worth +170 rating on a 3★ uma (see 03).

---
## URA Finale
- Uma-specific goals, then the URA Finale (3 races at turns 74, 76, 78; rewards ≈ +5 to 5 stats ×10 and +40/60/80 SP before race bonus, per umasim).
- No scenario gauge. Strategy is pure training plus goals: bond to orange, then rainbows, Wit as filler, race G1s on dead turns.
- Riko Kashimoto is not in URA. Pal cards (Aoi etc.) work as Rest replacements.
- Fan checkpoints (Erzzy): 50k by Classic November → Aoi +20 Wit, +20 SP and a gold skill. End of Classic 100k → +30 SP. End of Senior 240k → +30 SP.

---
## Unity Cup (Aoharu Hai), Global since 2025-11-06, rebalanced 2026-07-01
**Stat caps:** Spd/Sta/Pow/Gut 1300, Wit 1800. **Scenario spark:** Power and Wit.
**Team:** deck supports (not Pals), Urara, Rice, Fukukitaru, Taiki, plus random joiners after each team race. Members have their own 5 stats. Team rank comes from the average of member stats, and **facility level follows team rank per stat** (F/G 1, D/E 2, B/C 3, A 4, S 5).
**Unity (special) training:** a white flame on a member. It needs ≥ 2 flames to give the trainee anything, raises that member's Spirit gauge, and costs extra energy.
Gains (Primary/Secondary/SP): 2 flames 2/0/1 · 3 flames 4/1/3 · 4 flames 6/3/5 · 5 flames 10/5/7 (Guts adds Spd/Pow 0/1/2/3. Wit is 1/2/4/6 Wit, 0/0/1/2 Spd, 0/2/4/6 SP).
Scenario-linked cards add +1 to each stat and SP.
**Spirit Burst** (full gauge, then that member's next special training): normal Speed 15 Spd/7 Pow/5 SP · Stamina 15 Sta/7 Gut/5 · Power 7 Sta/15 Pow/5 · Guts 3/3/15 Gut/5 · Wit 2 Spd/15 Wit/5. Scenario-linked: 20/10/10 etc. Bursts can be *held* for a better facility.
It also gives a big boost to the member and a skill hint (card hint level +2). A Wit burst gives +5 energy.
**Extreme Spirit Burst** (once per member, the next special training after their normal burst): Speed 20/10/15 SP, Guts 5/5/20, Wit 5/15; scenario-linked +5. It also sets failure to 0 %, raises member caps, and hints the facility's "Ignited" skill.
**Team races:** every 6 months, 5 races, pick 1 of 3 opponents (top = strongest). Win ≥ 3 of 5 to raise league rank. A loss lowers rank, and an Alarm Clock can be used. Win: +50 all stats to teammates; loss: +10.
Erzzy: race the top team for the first three, then middle or top for the fourth.
Elite team (4th race): needs league rank ≥ 10, team rank A+ and ≥ 1 Extreme burst. Beating it unlocks the strengthened Zenith.
Finals vs Team Zenith (Riko): a win gives about +9 all stats and +70 SP at the end (video 4). **Manually rearrange your team before the Zenith race.** The AI auto-team puts bad picks in Sprint, for example.
**Zenith declares war (late Nov Senior):** 4–9 bursts → white hint Lv1, +10 stats, +10 SP · 7–9 → white Lv3, +20/+20 · 10–12 → gold Lv1, +30/+30 · 13+ → gold Lv3, +40/+40.
**Unity skill multiplier** (Erzzy): average stat < 400 ×0.8, < 600 ×0.9, < 867 ×1.0, < 1200 ×1.1, ≥ 1200 ×1.2. Energy cost increases by (explosions × 6) + (flames − 1).
**Rank targets (uma.guide):** C before Classic summer, B before Senior, A by Jan Senior, S by Senior summer. Facilities ≥ Lv4 by Senior.
**Turn values (uma.guide)** — score each option and pick the highest (Junior / Classic / Senior):
Friendship 1/1/2 · Unity training on a support 1/1/0.5 (pre-burst) · Unity on a non-support 0.5/0.5/0.5 · Hint 1/1/1 · Wit 1/1/1 · Spirit Burst 2/2/2.
In Junior, Recreation if no facility scores > 1 on turn 1 (> 3 from turn 2). Enter summer with ≥ 80 energy and Great mood.
**Restart rule (video 4):** if you lose the first Unity race, restart. The run snowballs downhill.
**Optional races:** 15–22 per career (9–13 are goals). Avoid non-graded races.
Deep JP notes: `reference/umasim/scenario_memos_JP/aoharu_memo.md`; code: `reference/umasim/scenario_aoharu/`.

---
## Trackblazer (Make a New Track / MANT / "climax"), Global since 2026-03-12
**No uma goals or secret events.** Objectives: debut by late June Junior, then 60 Grade Points (dirt 30) by the end of Junior, 300 (dirt 200) by the end of Classic, 300 by the end of Senior. Points don't carry over.
**Grade Points:** G1 100, G2 80, G3 60, OP 40, Pre-OP 20, × placement (1st 100 %, 2nd 60 %, 3rd 40 %, 4–5th 20 %, 6th+ 10 %).
**Shop coins:** 1st 100, 2nd–3rd 60, 4th–5th 30, 6th+ 0 (any grade). The shop unlocks after debut, refreshes every 6 turns and on the first summer turn, holds max 5 of each item, and sometimes has 10–20 % sales. Race-added items last 3 turns.
**Shop items (cost → effect → priority):**
| Item | Cost | Effect | Buy? |
|---|---|---|---|
| Scroll / Manual / Notepad | 30/15/10 | +15/+7/+3 to one stat | Scroll & Manual yes, Notepad leftovers |
| Vita 20/40/65 | 35/55/75 | +20/+40/+65 energy | yes |
| Royal Kale Juice | 70 | +100 energy, mood −1 | yes (pair with a cupcake) |
| Energy Drink MAX / MAX EX | 30/50 | +5 energy +4 max / +8 max energy | situational / skip |
| Plain / Berry cupcake | 30/55 | mood +1/+2 | yes. Hold until just before training |
| Grilled Carrots | 40 | all support bonds +5 | yes early, if bonds are missing |
| Yummy Cat Food | 10 | Akikawa bond +5 | skip |
| Coaching / Motivating / Empowering Megaphone | 40/55/70 | training +20 % ×4 turns / +40 % ×3 / +60 % ×2 | 60 % and 40 % yes. 20 % only on the first shop |
| Ankle Weights (Spd/Sta/Pow/Gut) | 50 | that training +50 %, energy cost +20 %, 1 turn | yes for your main stat |
| Good-Luck Charm | 40 | failure 0 % for 1 turn | yes |
| Reset Whistle | 20 | reshuffle cards | yes |
| Artisan / Master Cleat Hammer | 25/40 | race bonus +20 % / +35 % for 1 race | yes. **Save 3 Master hammers for the Twinkle Star Climax** |
| Glow Sticks | 15 | fans +50 % for 1 race | rarely |
| Miracle Cure / single cures | 40/15 | cure all / one condition | keep one Miracle Cure and one Skin Outbreak cream |
| Training Application | 150 | facility +1 level permanently | surplus only (Wit is best) |
| Scholar's Hat (Fast Learner) | 280 | −10 % skill cost | situational |
| Pretty Mirror (Charming), etc. | 150 | good conditions | only on the first shop |
Item rules: multi-turn items can't be stacked or used while active. A higher-tier item overwrites a lower one, so the lower one is wasted.
**Rival races:** VS icon from August Junior. Win → a skill hint (distance or strategy) or +5 to 2 stats, and better shop odds.
**Epithets:** winning a route (Triple Tiara, Classic triple, Dirt G1s, Mile G1s, etc.) gives +5 to +15 stats or hints. Plan with the uma.guide Agenda Planner or uma.pwnation.net.
**Twinkle Star Climax:** 3 training turns and 3 races. Victory points 10/8/6/4/3/3/2/2/2/1… The most total points wins. Climax races pay no coins, so **save ~150 coins for the final shop** and keep some training items for the last 3 training turns.
**Unique level checkpoints:** 5k fans and Akikawa bond 19 after Junior, 60k and 31 after Classic, 120k and 51 after Senior.
**Guaranteed events:** Classic early Feb mood +1, early Mar +20 energy, late Sep mood +1 · Senior late Jun +20 energy, late Oct (or early Oct) mood +1, late Dec +30 energy.
**Racing is the core loop:** 30–40 races. Race unless the training is ≥ ~80 stats including items (G1s: almost always race; skip only for a 70+ base rainbow). Keep race bonus ≥ 50 %. Need ≥ C (ideally B) in Mile and Medium.
Erzzy: race ≥ 25 times, ~40 ideal. Train instead of a G2/G3 if a rainbow gives ≥ 43 base stats plus important bonds.
Deep JP notes: `reference/umasim/scenario_memos_JP/mnt_memo.md`; code incl. shop items: `reference/umasim/scenario_climax/`.

---
## Grand Concert (Grand Live / "live"), Global since 2026-07-22
**Stat caps:** Spd 1600, Sta 1300, Pow 1300, Gut 1500, Wit 1300. Gains above 1200 are halved. **Scenario spark:** Speed and Guts.
Blue sparks also raise caps at start: 1★ +4, 2★ +9, 3★ +16 (up to +48).
**Performance tokens:** Dance, Passion, Vocal, Visual, Composure (Mental). Each caps at 200, and every concert raises the cap by 50.
Per training: 60 % primary, 30 % secondary, 10 % one of the others. Speed→Dance/Visual, Stamina→Passion/Vocal, Power→Vocal/Composure, Guts→Visual/Dance, Wit→Composure/Passion.
Friendship training gives 2 types (the second is usually your lowest).
Tokens per training = `floor((S + facility_level) × 1.15^(cards on facility) + 2 × scenario_link_cards)`, where S = 9 (Wit 5).
**Lessons:** a shop with 3 offers that refreshes after each purchase. You can *reserve* lessons you can't afford yet.
Techniques give an immediate bonus (energy +20/30/40 for 25/30/35 tokens; SP +5/8/12; stat +5/8/12; stat+SP; two stats; skill hint Lv+1/2/3).
Songs give an immediate bonus plus a Concert bonus that applies after the next concert (Friendship +5 %/+10 %, Specialty +5, or Support chain event frequency +1).
The techniques needed before each new song resets after each concert (1-2-3-4-4-2-3 before the 1st; 2-2-2-4-5-2-2 before the 2nd–4th; 2-2-2-4-3-2-2 before the Grand Concert).
**Concerts:** late Dec Junior, late Jun Classic, late Dec Classic, late Jun Senior, then the Grand Concert in late Dec Senior. 3 songs before a concert → Great Success (+10 all stats and higher caps). Fewer → +3.
SP at each concert: 25 per song and 5 per technique bought since the last one.
**Song priorities** (uma.guide): Run n' Run! (SP +22 / Friendship +5 %), Full Speed Ahead! (Spd +22 / Fr +5 %), Here Comes Our Time (Pow +22 / Fr +5 %), Believe in Miracles! (Wit Training +1 / Specialty +5).
After the 1st concert: Run for Our Dream! (SP bonus +2), Our Blue Bird Days. After the 2nd: Grow Up and Shine! (SP bonus +3), Seven Colors Scenery, Sunbeam Cheer. After the 3rd: Precious Treasure Box and Fanfare for the Future! (+26 stat / Fr +10 %).
Make Debut! is automatic (4 turns in). GIRLS' LEGEND U is automatic (after early Dec Senior). **Reach 18+ songs before it** for the special version and the gold skill.
**Token management (video 2):** keep the tokens the next priority song needs (e.g. 21 each of Spd/Pow/Wit for the SP-bonus song). Spend your most plentiful tokens to roll the shop. Carry tokens over at max hype instead of rolling early. Spend everything before the end of Senior, since each technique bought is +5 SP at the Grand Concert.
**Light Hello (link Pal):** her first click is a guaranteed mood up. Her training event has a 45 % chance of +20 tokens of your lowest type. Finish her chain for "See Ya Later!".
**Don't race extra** in Grand Concert (races give no tokens), except for secret events.
Deep JP notes (63 KB): `reference/umasim/scenario_memos_JP/grand_live_memo.md`; code: `reference/umasim/scenario_live/`.

---
## Grand Masters ("gm") — announced for Global in December 2026 (2nd anniversary)
**Stat caps:** Spd 1500, Sta 1400, Pow 1500, Gut 1300, Wit 1300. **Scenario spark:** Speed and Power.
**Knowledge fragments** from turn 3: one per action, in 3 colours (Red = Darley Arabian, Blue = Godolphin Barb, Yellow = Byerley Turk) × 6 types.
Friendship training and objective races give doubles. Normal training never does. Each fragment gives +1 to its stat when training.
2 fragments → crystal (+2 same colour / +3 mixed). 2 crystals → merged crystal. 2 merged → **Goddess' Wisdom** (manual "Obtain Wisdom", 8 fragments). The 1st and 5th fragments decide the colour.
**Wisdom levels (permanent, Lv1→5)**, each also giving Training +5/8/11/13/15 %:
Barb: hint rate +20–35 % and after-training event chance +20–35.
Darley: energy discount 10–23 %.
Turk: support event effect +10–25 % and chain chance +20–90.
**One-turn burst:** Barb gives every card on the facility a hint plus stats. Darley gives +50 energy, max mood, facilities above Lv5 and +35 % race stats. Turk makes every card rainbow regardless of bond.
About 9–11 levels per run.
**Year-end races** GUR / WBC / SWBC (late Dec): +10/+15/+20 all stats and +50/60/70 SP, plus goddess bonuses if her level ≥ the year. The Grand Masters final is +20 all and +80 SP.
**Pal/Group SSR cards become mandatory** from this scenario (Erzzy).
Prepare now: `reference/umasim/scenario_gm/` and `reference/umasim/scenario_memos_JP/grand_masters_memo.md`. The JP guide by celery6305 is in `09_sources_and_tools.md`.
