# Trainee guides vs. plans: Medium/Long goal-race risks (2026-11-17)

**Measured and reverted (2026-11-17).** The 13 proposals below were run in the corrected simulator (see
[Simulator measurement](#simulator-measurement)); none won at more than 2 SE, so `data/trainee_plans.json` and
`data/trainee_guide.xlsx` are back to the owner's plans. The analysis stays as a record; the proposals are not in use.

Scope: every Medium/Long trainee in `data/owned_trainees.json` (group from `umabot.sim.data.trainee(card).plan.distance`)
except Kitasan Black and Maruzensky: 20 cards. Goal races come from each plan's `game.career_goals` matched against
`data/sim/races.json` (the sim's `career._goals`), cross-checked with GameTora's and uma.guide's objective lists.

## What the sites give, and what they don't

- **GameTora character pages** (`__NEXT_DATA__` → `pageProps`): `itemData.aptitude`, `itemData.stat_bonus` (growth),
  `objectiveData` (each goal's turn, placing, race, distance and course), `objectiveNotes` (empty for all 20). No
  recommended stats, style or distance.
- **uma.guide character pages**: these are a client-side app. The data is in the site's `uma-data` chunk: per-card
  aptitudes and growth (`talent*`), and per-character objectives (the same goals). No per-character build advice either.
- So the **recommended style/distance** below comes from the aptitudes (A grades) and the Game8 tips already in each
  plan's `notes`. The **stat targets** are derived from mechanics on uma.guide's guides and the project's reference
  notes, not copied from any per-character guide (there isn't one on either site).
- Aptitudes and growth on both sites match `data/trainee_plans.json` for all 20 cards.

## Facts the proposals rest on

| Fact | Source |
|---|---|
| Distance aptitude multiplies last-spurt target speed: A 1.0, **B 0.9**, C 0.8. A B-Long trainee is slower in every 3000 m+ goal whatever her stats. | uma.guide Stats guide |
| Max HP = distance + 0.8 × style coefficient × Stamina; coefficient Front 0.95, **Pace 0.89**, Late 1.0, End 0.995. A Pace Chaser needs ~12% more Stamina than a Late Surger for the same HP. | uma.guide Race HP guide; `docs/reference/game-knowledge/05_race_mechanics.md` |
| Guts has a strong diminishing return on HP at long distances; Stamina is the efficient way to survive. | uma.guide Race HP and Stats guides |
| Grand Concert caps: Speed 1600, Stamina 1300, Power 1300, Guts 1500, Wit 1300; gains above 1200 are halved. A Stamina card is advised for longer races. | uma.guide Grand Concert guide |
| End-game required Stamina (Erzzy chart, heals only): Long 3200 m + 2 golds 1080 / 1060 / 990 / 1020 (Front/Pace/Late/End); career races carry a hidden +400. Kyoto 3000 m (Kikuka Sho) needs ~150 more than Hanshin 3000 m (no long downhill). | `05_race_mechanics.md`, Erzzy reference doc |
| Owner's guide rule: Medium stamina floor 800, Long 900; "Stamina at least the goal-race and distance requirement"; Stamina moves up the priority when its target is 900+. | `grand_concert_reference` in `data/trainee_plans.json` |
| The sim's stamina need on race day (`career_stamina_need`): Derby/Oaks 2400 m (turn 34) 376 · Kikuka Sho 3000 m (turn 44) 569 · Hanshin Daishoten 3000 m (turn 54) 600 · Diamond Stakes 3400 m (turn 52) 653 · Tenno Sho Spring 3200 m (turn 56) 667. | `umabot/policy/value/goal_ready.py` |

## Rules used for the proposals

| Group | Who | Change |
|---|---|---|
| A. Medium plan with both Kikuka Sho and Tenno Sho (Spring) as top-3 goals | Tokai Teio, Symboli Rudolf, Mihono Bourbon, Super Creek (Chiffon), Mejiro Ryan | The owner's own Long template: Speed 1600 → 1500, Stamina 800 → 1000, priority Speed > Stamina > Wit > Power > Guts. Wit, Power, Guts unchanged. |
| B. Medium plan with one 3000 m+ goal | Agnes Tachyon, Winning Ticket, Nice Nature (Kikuka Sho); Tosen Jordan (Tenno Sho Spring) | Stamina 800 → 900, Stamina moved ahead of Power (Winning Ticket already has that order). |
| C. Long plan, Pace Chaser with a 3000 m+ goal, or a 3400 m goal | Narita Brian, Rice Shower, Super Creek (Murmuring), Matikanetannhauser | Stamina 1000 → 1100 (under the 1200 halving line). |
| No change | Manhattan Cafe, Matikanefukukitaru ×2, Gold Ship (Long, Late/End, 1000 already); Mayano Top Gun (already the Long template); Meisho Doto, Daiwa Scarlet (no goal over 2500 m) | — |

No distance or style is changed. Every plan's style already has an A aptitude. Mayano Top Gun (Long A, and five
goals of 2500 m or more) is the one case for Medium → Long, but her `skills_buy` list is Medium-specific, so changing
only `distance` would leave the plan inconsistent. That is left for the owner to decide.

The Japanese Derby (2400 m, Classic Late May, top 5) is an **early** goal: the sim asks for ~376 Stamina and ~370 Speed
/ ~285 Power by turn 34. End-of-career targets and the tie-break priority barely act that early; the goal-ready floors
(`goal_ready.py`) do. The priority changes above put Stamina earlier in ties, which is the only plan lever on it.

## Per trainee

Targets are Speed/Stamina/Power/Guts/Wit. Priority letters: Sp St Po G W. "Risk" lists the goal races with the most
Stamina or aptitude pressure (course from GameTora).

### [Beyond the Horizon] Tokai Teio (3★, Medium, Pace) — changed (A)
| | Current | Proposed |
|---|---|---|
| Distance / style | Medium / Pace | same |
| Targets | 1600/800/1000/500/1000 | **1500/1000**/1000/500/1000 |
| Priority | Sp>W>Po>St>G | **Sp>St>W>Po>G** |

Risk: Kikuka Sho (Kyoto 3000, top 3), Tenno Sho Spring (Kyoto 3200, top 3), Japanese Derby (Tokyo 2400, top 5), Japan
Cup top 2, Arima Kinen win. Why: Long **B** (0.9 spurt speed) and Pace (0.89 HP per Stamina); 800 is the owner's Medium
floor, under the Long floor of 900, with two 3000 m+ goals.
Sources: https://gametora.com/umamusume/characters/100302-tokai-teio · https://uma.guide/characters/100302 (2026-11-17)

### [Maverick] Narita Brian (3★, Long, Pace) — changed (C)
| | Current | Proposed |
|---|---|---|
| Targets | 1500/1000/1000/500/1000 | 1500/**1100**/1000/500/1000 |
| Priority | Sp>St>W>Po>G | same |

Risk: Hanshin Daishoten (Hanshin 3000, **win**), Tenno Sho Spring (Kyoto 3200, **win**), Kikuka Sho top 3, Derby top 5.
Why: the hardest goal set of the group (five Senior wins) on a Pace Chaser. Long A.
Note: the plan lists Tenno Sho Spring, Tenno Sho Autumn, Japan Cup and Arima Kinen (Senior) twice each; GameTora and
uma.guide list them once.
Sources: https://gametora.com/umamusume/characters/101601-narita-brian · https://uma.guide/characters/101601

### [Emperor's Path] Symboli Rudolf (3★, Medium, Late) — changed (A)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1000 | **1500/1000**/1000/500/1000 |
| Priority | Sp>W>Po>St>G | **Sp>St>W>Po>G** |

Risk: Kikuka Sho (Kyoto 3000, top 3), Tenno Sho Spring (Kyoto 3200, top 3), Derby top 5, Japan Cup top 2. Long A; Stamina
growth +20% makes the extra Stamina cheap.
Sources: https://gametora.com/umamusume/characters/101701-symboli-rudolf · https://uma.guide/characters/101701

### [Creeping Shadow] Manhattan Cafe (3★, Long, Late) — unchanged
Targets 1500/1000/1000/500/1000, Sp>St>W>Po>G. Risk: Kikuka Sho, Tenno Sho Spring (top 3 each). Late (HP coefficient
1.0), Long A, Stamina growth +30%: already at the Long template.
Sources: https://gametora.com/umamusume/characters/102501-manhattan-cafe · https://uma.guide/characters/102501

### [MB-19890425] Mihono Bourbon (3★, Medium, Front) — changed (A)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1100 | **1500/1000**/1000/500/1100 |
| Priority | Sp>W>Po>St>G | **Sp>St>W>Po>G** |

Risk: Kikuka Sho (Kyoto 3000, top 3), Tenno Sho Spring (Kyoto 3200, top 3), Derby top 5, Japan Cup top 2. Long **B**.
Sources: https://gametora.com/umamusume/characters/102601-mihono-bourbon · https://uma.guide/characters/102601

### [Rosy Dreams] Rice Shower (3★, Long, Pace) — changed (C)
| | Current | Proposed |
|---|---|---|
| Targets | 1500/1000/1000/500/1000 | 1500/**1100**/1000/500/1000 |
| Priority | Sp>St>W>Po>G | same |

Risk: Tenno Sho Spring (Kyoto 3200, **win**), Kikuka Sho top 3, Derby top 5, Arima Kinen win. Pace Chaser, Long A.
Sources: https://gametora.com/umamusume/characters/103001-rice-shower · https://uma.guide/characters/103001

### [Tach-nology] Agnes Tachyon (1★, Medium, Pace) — changed (B)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1100 | 1600/**900**/1000/500/1100 |
| Priority | Sp>W>Po>St>G | **Sp>W>St>Po>G** |

Risk: Kikuka Sho (Kyoto 3000, top 3), Derby top 5. Long **B**, Pace, 1★ (lowest base stats here).
Note: the plan has both the NHK Mile Cup and the Japanese Derby as goals; uma.guide marks that slot "Conditional" and
GameTora lists the Derby, so it is one race or the other, not both (the sim runs both).
Sources: https://gametora.com/umamusume/characters/103201-agnes-tachyon · https://uma.guide/characters/103201

### [Murmuring Stream] Super Creek (2★, Long, Pace) — changed (C)
| | Current | Proposed |
|---|---|---|
| Targets | 1500/1000/1000/500/1000 | 1500/**1100**/1000/500/1000 |
| Priority | Sp>St>W>Po>G | same |

Risk: Kikuka Sho (Kyoto 3000, top 3), Tenno Sho Spring (Kyoto 3200, top 3). Pace Chaser, Long A.
Sources: https://gametora.com/umamusume/characters/104501-super-creek · https://uma.guide/characters/104501

### [Chiffon-Wrapped Mummy] Super Creek (3★, Medium, Pace) — changed (A)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1000 | **1500/1000**/1000/500/1000 |
| Priority | Sp>W>Po>St>G | **Sp>St>W>Po>G** |

Risk: the same goals as the Long Super Creek above (Kikuka Sho, Tenno Sho Spring) on a Medium plan, Pace Chaser. Long A.
Sources: https://gametora.com/umamusume/characters/104502-super-creek · https://uma.guide/characters/104502

### [Jokester ☆ Vibes] Tosen Jordan (3★, Medium, Pace) — changed (B)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1100 | 1600/**900**/1000/500/1100 |
| Priority | Sp>W>Po>St>G | **Sp>W>St>Po>G** |

Risk: Tenno Sho Spring (Kyoto 3200, top 3), Copa Republica Argentina (Tokyo 2500, top 3, Classic). No Kikuka Sho.
Long **B**, Pace.
Sources: https://gametora.com/umamusume/characters/104801-tosen-jordan · https://uma.guide/characters/104801

### [Lucky Tidings] Matikanefukukitaru (3★, Long, Late) — unchanged
Targets 1500/1000/1000/500/1000. Risk: Kikuka Sho top 3; Derby top 5. Late, Long A.
Note: the plan lists Yayoi Sho, Spring Stakes and Mainichi Hai, and Hakodate, Kokura and Sapporo Kinen, as goals.
uma.guide marks both slots "Branch" and GameTora shows one race for each (Yayoi Sho; Hakodate Kinen), so each is a
one-of-three choice, not three races.
Sources: https://gametora.com/umamusume/characters/105602-matikanefukukitaru · https://uma.guide/characters/105602

### [Dot-o'-Lantern] Meisho Doto (3★, Medium, Pace) — unchanged
Targets 1600/800/1000/500/1000. Goals stop at 2500 m (Arima Kinen win); the 2400 m Nikkei Shinshun Hai and Japan Cup
are top 3 / top 2. Long A. 800 is within the Medium rule.
Sources: https://gametora.com/umamusume/characters/105802-meisho-doto · https://uma.guide/characters/105802

### [Clippety-Tippety-Clop] Matikanetannhauser (2★, Long, Late) — changed (C)
| | Current | Proposed |
|---|---|---|
| Targets | 1500/1000/1000/500/1000 | 1500/**1100**/1000/500/1000 |
| Priority | Sp>St>W>Po>G | same |

Risk: Diamond Stakes (Tokyo **3400**, top 3, Senior Late Feb: the longest goal race in the group), Kikuka Sho, Tenno Sho
Spring, Derby. Long A.
Sources: https://gametora.com/umamusume/characters/106201-matikanetannhauser · https://uma.guide/characters/106201

### [Red Strife] Gold Ship (2★, Long, End) — unchanged
Targets 1600/1000/1000/500/1000. Risk: Kikuka Sho, Tenno Sho Spring (top 3). End Closer (0.995), Long A, Stamina growth
+20%.
Sources: https://gametora.com/umamusume/characters/100701-gold-ship · https://uma.guide/characters/100701

### [Peak Blue] Daiwa Scarlet (2★, Medium, Front) — unchanged
Targets 1600/800/1000/500/1100. No goal over 2500 m.
Note: the plan has both the Japanese Oaks and the Japanese Derby on Classic Late May. GameTora lists the Oaks and
uma.guide marks the slot "Branch": one race, not both.
Sources: https://gametora.com/umamusume/characters/100901-daiwa-scarlet · https://uma.guide/characters/100901

### [Scramble☆Zone] Mayano Top Gun (2★, Medium, Front) — unchanged
Targets 1500/1000/1000/500/1000, Sp>St>W>Po>G: already the Long template. Risk: Kikuka Sho top 3, Hanshin Daishoten
(Hanshin 3000, top 2), Tenno Sho Spring top 3. Long A. See the distance remark above.
Sources: https://gametora.com/umamusume/characters/102401-mayano-top-gun · https://uma.guide/characters/102401

### [Down the Line] Mejiro Ryan (1★, Medium, Late) — changed (A)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1100 | **1500/1000**/1000/500/1100 |
| Priority | Sp>W>Po>St>G | **Sp>St>W>Po>G** |

Risk: Kikuka Sho (Kyoto 3000, top 3), Tenno Sho Spring (Kyoto 3200, top 3), Derby top 5. Long **B**, 1★.
Sources: https://gametora.com/umamusume/characters/102701-mejiro-ryan · https://uma.guide/characters/102701

### [Get to Winning!] Winning Ticket (1★, Medium, Late) — changed (B)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1000 | 1600/**900**/1000/500/1000 |
| Priority | Sp>W>St>Po>G | same |

Risk: Kikuka Sho (Kyoto 3000, top 3), Derby top 5. Long **B**, 1★.
Sources: https://gametora.com/umamusume/characters/103501-winning-ticket · https://uma.guide/characters/103501

### [Rising☆Fortune] Matikanefukukitaru (1★, Long, Late) — unchanged
Same goals and note as Lucky Tidings above. Targets 1500/1000/1000/500/1000.
Sources: https://gametora.com/umamusume/characters/105601-matikanefukukitaru · https://uma.guide/characters/105601

### [Poinsettia Ribbon] Nice Nature (1★, Medium, Late) — changed (B)
| | Current | Proposed |
|---|---|---|
| Targets | 1600/800/1000/500/1100 | 1600/**900**/1000/500/1100 |
| Priority | Sp>W>Po>St>G | **Sp>W>St>Po>G** |

Risk: Kikuka Sho (Kyoto 3000, top 3), Arima Kinen (Classic top 3, Senior win). Long A, 1★.
Sources: https://gametora.com/umamusume/characters/106001-nice-nature · https://uma.guide/characters/106001

## Common sources (read 2026-11-17)

- https://uma.guide/guides/stats (distance and style aptitude multipliers, stat priority)
- https://uma.guide/guides/race-hp (HP formula, style coefficients, Guts vs Stamina)
- https://uma.guide/guides/grand-concert (Grand Concert caps, Stamina card for long races)
- uma.guide data chunk `https://uma.guide/assets/chunks/uma-data.B5YXls5o.js` (aptitudes, growth, objectives)
- Repo: `docs/reference/game-knowledge/05_race_mechanics.md`, `docs/reference/umamusume-global-reference-document.txt`
  (Required Stamina Chart), `grand_concert_reference` in `data/trainee_plans.json`, `umabot/policy/value/goal_ready.py`.

## Simulator measurement

Setup: the branch rebased on `new-umabot/restart` (eccaed5) plus the sim Power fix (`claude/sim-power`, 67d4339 and
20cec6a, cherry-picked for the measurement only), against the same tip plus the same fix with the owner's plans. Per
trainee: `umabot.sim.runner.run_many` with `build_config("A")` (the scenario defaults), the live deck
(`_sim_deck("live", 4, card)`, config/sim_live_deck.txt: none of its characters is one of the 13), paired seeds
9001-9100 (100 careers per arm). Rating is mean ± SE over all careers, goal failures included; the paired difference
is guide − base per seed, ± its SE. Goal failures: careers that failed a goal race (of 100). Rule, fixed before the
run: keep a trainee's change only if it wins by more than 2 SE without more goal failures.

| Trainee | Change | Base rating | Guide rating | Paired diff | Goal failures base → guide | Same result (seeds) | Verdict |
|---|---|---|---|---|---|---|---|
| [Beyond the Horizon] Tokai Teio | A | 7316 ± 429 | 7308 ± 428 | −8 ± 9 | 75 → 75 | 98 | revert |
| [Emperor's Path] Symboli Rudolf | A | 6965 ± 340 | 6965 ± 340 | 0 ± 0 | 90 → 90 | 100 | revert |
| [MB-19890425] Mihono Bourbon | A | 13377 ± 157 | 13382 ± 157 | +6 ± 4 | 2 → 2 | 94 | revert |
| [Chiffon-Wrapped Mummy] Super Creek | A | 8126 ± 389 | 8126 ± 389 | 0 ± 0 | 73 → 73 | 100 | revert |
| [Down the Line] Mejiro Ryan | A | 5975 ± 346 | 5894 ± 335 | −80 ± 86 | 91 → 92 | 96 | revert |
| [Tach-nology] Agnes Tachyon | B | 3736 ± 117 | 3736 ± 117 | 0 ± 0 | 99 → 99 | 100 | revert |
| [Get to Winning!] Winning Ticket | B | 5962 ± 365 | 5962 ± 365 | 0 ± 0 | 86 → 86 | 100 | revert |
| [Poinsettia Ribbon] Nice Nature | B | 6996 ± 382 | 6996 ± 382 | 0 ± 0 | 81 → 81 | 100 | revert |
| [Jokester ☆ Vibes] Tosen Jordan | B | 11717 ± 330 | 11717 ± 330 | 0 ± 0 | 30 → 30 | 100 | revert |
| [Maverick] Narita Brian | C | 11002 ± 461 | 11002 ± 461 | 0 ± 0 | 47 → 47 | 100 | revert |
| [Rosy Dreams] Rice Shower | C | 7814 ± 459 | 7814 ± 459 | 0 ± 0 | 72 → 72 | 100 | revert |
| [Murmuring Stream] Super Creek | C | 7515 ± 412 | 7515 ± 412 | 0 ± 0 | 76 → 76 | 100 | revert |
| [Clippety-Tippety-Clop] Matikanetannhauser | C | 6492 ± 380 | 6492 ± 380 | 0 ± 0 | 87 → 87 | 100 | revert |

Kept: none. Reverted: all 13.

Why the targets barely act: the plan's targets enter the training score only through the old-bot stat term
(`stat_points`: need weight below the target, overflow weight above it) and the priority only breaks ties
(`planner/turn.py`). Stamina rarely gets near the old targets before a goal race ends the career: base-arm final
Stamina was a median of 423 (p90 762) for Symboli Rudolf, 352 (p90 691) for Rice Shower and 280 for Agnes Tachyon,
so a target of 800 or 1000 changes nothing until 800. The failures come earlier: Symboli Rudolf failed Kikuka Sho
in 67 of 100 and the Derby in 12; Rice Shower the Derby in 36 and Kikuka Sho in 26; Agnes Tachyon the NHK Mile Cup
in 94 (one of the branch goals noted above, run as a separate race). The levers for those failures are the
goal-ready floors and the goal lists, not end-of-career targets.

## What this branch changed

- First commit: the 26 cells above (Speed/Stamina target, Training priority) for 13 cards in `data/trainee_guide.xlsx`
  (openpyxl), and `data/trainee_plans.json` regenerated with `tools/trainee_guide_to_json.py`.
- Review commit: both files restored to `new-umabot/restart` after the measurement, so the plans in use are unchanged.
- Not changed: distance, style, skills, decks, parents, notes, and the goal lists. The goal-list issues noted above
  (Narita Brian duplicates; branch goals for Agnes Tachyon, Daiwa Scarlet and both Matikanefukukitaru) affect what the
  sim makes these trainees run and should be checked separately.
- Parents are another lever for the B-Long trainees (Teio, Bourbon, Tachyon, Tosen Jordan, Ryan, Winning Ticket): a
  Long pink spark can raise Long B to A, which no stat target can do. Not changed here.
