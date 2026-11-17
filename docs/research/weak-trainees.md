# Weak trainees: why 17 of 29 failed their goal races in the simulator, and what changed (2026-11-17)

Simulator on `claude/weak-trainees` (on top of `claude/sim-power`, the Power fix), the owner's live deck
(`config/sim_live_deck.txt`), 100 careers per owned trainee on seeds 9001-9100 unless said otherwise. Daiwa Scarlet
and Mayano Top Gun are not simulated: the live deck holds a card of their character, which the game refuses.

## 1. Goal lists (commit 12fa2e3)

**Agnes Tachyon failed the NHK Mile Cup in 94 of 100 careers** because her plan had two goals where the game has one.
The guide (`data/trainee_guide.xlsx` -> `data/trainee_plans.json`) flattens a goal the game picks from several races
into one line per race. Tachyon's objective 4 is the Japanese Derby, or the NHK Mile Cup when her mood after the
Satsuki Sho is Normal or worse (GameTora: "decided in Report: A Clear Gaze"; Erzzy's reference document, Uma-Specific
Tips). The simulator made her place top 5 in both, on consecutive turns, and she has Mile D.

Every owned trainee's goal list was checked against GameTora's career timeline. The check (also a test,
`tests/policy/test_goal_lists.py`): one goal a turn, in date order, each race on the simulator's calendar on its turn,
and a placing goal only on a surface and distance she has at C or better. Fixes, in `data/goal_corrections.json`
(applied by `umabot/policy/trainees/plan.py` when the plans load, so the live bot's goal-ready floors and entry fans
use them too):

| Trainee | Guide said | Game | Simulator now |
|---|---|---|---|
| Agnes Tachyon | Derby and NHK Mile Cup | one of them, by mood after the Satsuki Sho | Derby; NHK Mile when mood <= Normal after the Satsuki Sho |
| Daiwa Scarlet (both cards) | Oaks and Derby, same turn | one of them (event "Her", condition unknown) | Oaks |
| Matikanefukukitaru (both cards) | Yayoi Sho, Spring Stakes and Mainichi Hai; Hakodate, Kokura and Sapporo Kinen (all top 2) | one random race each time | one drawn per career (own random stream) |
| Narita Brian (both cards), Mejiro Ardan | four Senior goals listed twice | once | once (the stale copy used to hide the next goal) |
| Matikanetannhauser | Japan Cup top 3 | "always cancelled" | not a goal |
| Haru Urara (2), Copano Rickey, Hokko Tarumae, Wonder Acute | "race program 20002 / 20003" | JBC Sprint / JBC Classic | named, simulated |

Tachyon after the fix: 1 % -> 19 % complete; the NHK Mile Cup now ends 3 careers in 100 (her mood was Normal after the
Satsuki Sho). Her remaining failures were the Derby and Kikuka Sho, like everyone else's (section 2).

## 2. The real cause for the rest: running style and GC-TRAIN-09 (commit 715c206)

Before this change the trainees that completed were exactly the Front runners (Kitasan Black, Maruzensky, Mihono
Bourbon, Sakura Bakushin O); Haru Urara (Sprint, dirt) was the only exception. The rest lost the Derby or Kikuka Sho
with Stamina far under the floor *and* Power ~200-280. Two things in the simulator meet there:

- the race model (auto-derby `running_style_score`, `umabot/sim/mechanics.py`) blocks Pace, Late and End runners
  short of Power far harder (block factor 0.8 / 1.0 / 1.1 against Front's 0.5). Symboli Rudolf's median stats at
  Kikuka score 9628 as a Front runner and 4962 as a Late one (8th of 18); +100 Power lifts the Late score to 7628,
  +100 Stamina to 6079, +100 Speed to 5400;
- GC-TRAIN-09 ("don't click Power unless it is a rainbow", a rank rule from the playbook) removed Power training from
  every one of those careers: the live deck has no Power card, so Power facilities are never rainbows.

So the stamina push the earlier tuning raised could not help, and a bigger push made things worse (it traded Speed
for Stamina). Tuning, seeds 10001-10040 x 27 trainees, paired with the then-current config:

| Candidate | Rating diff | Incomplete (of 1080) |
|---|---|---|
| Power floor x1.5 / x2 / x2.5 for Pace/Late/End (rule kept) | -227 / -524 / -647 | 587 -> 568 / 587 / 589 |
| Stamina floor x1.3 / x1.6 for Pace/Late/End | -193 / -490 | 587 -> 637 / 688 |
| stamina_weight 2.0 / 0.7; stamina_turns 30; escalate 3 | -370 / +67; -274; +196 | 643 / 571; 628; 559 |
| Power under its floor lifts GC-TRAIN-09 (all styles) | +2608 (Kitasan -271, Maruzensky -659) | 275 |
| ... Pace/Late/End only | +2658 ± 150 (Front +0) | 276 |
| ... and their Power floor x1.3 | **+3521 ± 147** | 83 |
| ... x1.5 / x1.75 | +3361 / +3073 | 65 / 64 |
| x1.3, lifting the rule only from turn 13 / 25 | -284 / -1123 against x1.3 | 112 / 218 |

Shipped in `config.yaml` (`scorer.goal_ready.power_beats_rainbow_rule: [pace, late, end]`,
`style_scale: {power: {pace: 1.3, late: 1.3, end: 1.3}}`). Pass rule written before the holdout: rating diff > 2 SE,
incomplete careers not up, Kitasan and Maruzensky not worse. **Holdout, seeds 12001-12200 x 27 trainees (5400
careers): +3691 ± 66, incomplete 3054 -> 421; Kitasan, Maruzensky, Bourbon and Bakushin +0 (identical careers).**
No per-group override was needed; the Long group keeps its stamina weights.

## 3. Per trainee, before and after (seeds 9001-9100)

"Before" is the branch tip with the goal-list fix (Tachyon, both Fukukitarus, Narita Brian, Tannhauser and Haru
Urara differ from the raw tip; the raw tip had Tachyon at 1 % / 3736). Bold: 90 % or more complete.

| Trainee | Group | Before: complete / rating | Main failures (of 100) | After: complete / rating | Paired diff | Main failures after |
|---|---|---|---|---|---|---|
| [Gilded Shrine to Glory] Kitasan Black | Long Front | 98% / 13825 | Kikuka Sho 2 | **98%** / 13825 | +0 ± 0 | Kikuka Sho 2 |
| [Beyond the Horizon] Tokai Teio | Medium Pace | 25% / 7316 | Kikuka Sho 43, Derby 29 | 84% / 11369 | +4053 ± 512 | Kikuka Sho 14, Satsuki Sho 1 |
| [Hot☆Summer Night] Maruzensky | Mile Front | 100% / 15016 | - | **100%** / 15016 | +0 ± 0 | - |
| [Stone-Piercing Blue] Grass Wonder | Mile Late | 41% / 9079 | Derby 40, Japan Cup 12 | **98%** / 14353 | +5274 ± 538 | Japan Cup 1, Derby 1 |
| [El☆Número 1] El Condor Pasa | Mile Pace | 53% / 10616 | Derby 36, Takarazuka Kinen 8 | **98%** / 14043 | +3427 ± 561 | Derby 2 |
| [Maverick] Narita Brian | Long Pace | 53% / 10993 | Tenno Sho (Spring) 19, Kikuka Sho 14 | **92%** / 13049 | +2056 ± 554 | Asahi Hai Futurity Stakes 7, Tenno Sho (Spring) 1 |
| [Emperor's Path] Symboli Rudolf | Medium Late | 10% / 6965 | Kikuka Sho 67, Derby 12 | 87% / 13062 | +6097 ± 421 | Japan Cup 6, Arima Kinen 3 |
| [Creeping Shadow] Manhattan Cafe | Long Late | 13% / 6863 | Kikuka Sho 85, Arima Kinen 2 | 79% / 12132 | +5269 ± 341 | Arima Kinen 7, Kikuka Sho 7 |
| [MB-19890425] Mihono Bourbon | Medium Front | 98% / 13377 | Kikuka Sho 2 | **98%** / 13377 | +0 ± 0 | Kikuka Sho 2 |
| [Rosy Dreams] Rice Shower | Long Pace | 28% / 7814 | Derby 36, Kikuka Sho 26 | **92%** / 12479 | +4665 ± 474 | Derby 4, Tenno Sho (Spring) 4 |
| [Tach-nology] Agnes Tachyon | Medium Pace | 19% / 6140 | Derby 38, Kikuka Sho 38 | 83% / 11044 | +4904 ± 534 | Kikuka Sho 8, Satsuki Sho 3 |
| [Murmuring Stream] Super Creek | Long Pace | 24% / 7515 | Kikuka Sho 70, Arima Kinen 5 | **95%** / 12357 | +4842 ± 431 | Kikuka Sho 4, Tenno Sho (Autumn) 1 |
| [Chiffon-Wrapped Mummy] Super Creek | Medium Pace | 27% / 8126 | Kikuka Sho 60, Arima Kinen 8 | 89% / 12079 | +3952 ± 421 | Kikuka Sho 9, Tenno Sho (Autumn) 1 |
| [Jokester ☆ Vibes] Tosen Jordan | Medium Pace | 70% / 11717 | Tenno Sho (Spring) 18, Copa Republica Argentina 5 | **98%** / 13242 | +1526 ± 366 | Tenno Sho (Spring) 1, Tenno Sho (Autumn) 1 |
| [Lucky Tidings] Matikanefukukitaru | Long Late | 15% / 6623 | Kikuka Sho 51, Derby 34 | **95%** / 13457 | +6834 ± 402 | Derby 2, Arima Kinen 2 |
| [Dot-o'-Lantern] Meisho Doto | Medium Pace | 76% / 13483 | Takarazuka Kinen 13, Arima Kinen 3 | **98%** / 13566 | +83 ± 216 | Takarazuka Kinen 2 |
| [Clippety-Tippety-Clop] Matikanetannhauser | Long Late | 15% / 6571 | Kikuka Sho 54, Derby 29 | **94%** / 12926 | +6355 ± 409 | Kikuka Sho 3, Arima Kinen 1 |
| [Red Strife] Gold Ship | Long End | 9% / 5787 | Kikuka Sho 87, Hopeful Stakes 1 | 87% / 11697 | +5910 ± 376 | Hopeful Stakes 4, Takarazuka Kinen 4 |
| [Wild Top Gear] Vodka | Mile Late | 70% / 11545 | Derby 27, Yasuda Kinen 2 | **99%** / 13965 | +2420 ± 523 | Hanshin Juvenile Fillies 1 |
| [Peak Blue] Daiwa Scarlet | Medium Front | not simulated: the live deck holds her character | | | | |
| [Empress Road] Air Groove | Mile Late | 66% / 10754 | Japanese Oaks 30, Tenno Sho (Autumn) 2 | 88% / 12073 | +1319 ± 592 | Hanshin Juvenile Fillies 10, Tenno Sho (Autumn) 1 |
| [Scramble☆Zone] Mayano Top Gun | Medium Front | not simulated: the live deck holds her character | | | | |
| [Down the Line] Mejiro Ryan | Medium Late | 9% / 5975 | Kikuka Sho 54, Derby 32 | 76% / 11461 | +5486 ± 496 | Kikuka Sho 17, Arima Kinen 3 |
| [Get to Winning!] Winning Ticket | Medium Late | 14% / 5962 | Kikuka Sho 53, Derby 29 | 80% / 11405 | +5443 ± 485 | Kikuka Sho 18, Hopeful Stakes 1 |
| [Blossom in Learning] Sakura Bakushin O | Sprint Front | 99% / 14027 | Mile Championship 1 | **99%** / 14027 | +0 ± 0 | Mile Championship 1 |
| [Bestest Prize ♪] Haru Urara | Sprint Late | 94% / 14401 | URA Finale Semifinal 3, URA Finale Qualifier 3 | **99%** / 14047 | -354 ± 126 | February Stakes 1 |
| [Rising☆Fortune] Matikanefukukitaru | Long Late | 15% / 5994 | Kikuka Sho 46, Derby 39 | **90%** / 12309 | +6315 ± 433 | Kikuka Sho 4, Derby 4 |
| [Poinsettia Ribbon] Nice Nature | Medium Late | 19% / 6996 | Kikuka Sho 80, Arima Kinen 1 | **97%** / 12973 | +5977 ± 391 | Kikuka Sho 2, URA Finale Qualifier 1 |
| [King of Emeralds] King Halo | Sprint Late | 29% / 6571 | Derby 49, Hopeful Stakes 17 | 88% / 12013 | +5441 ± 609 | Hopeful Stakes 9, Satsuki Sho 2 |

Over the 27 simulated trainees: rating +3604 ± 93 (paired), incomplete careers 1511 -> 219 of 2700.

**At 90 % or more now (17):** Kitasan Black, Maruzensky, Mihono Bourbon, Sakura Bakushin O, Haru Urara (already
there), and newly Grass Wonder, El Condor Pasa, Narita Brian, Rice Shower, Super Creek [Murmuring Stream], Tosen
Jordan, Matikanefukukitaru (both), Meisho Doto, Matikanetannhauser, Vodka, Nice Nature. Close (76-89 %): Tokai Teio,
Symboli Rudolf, Manhattan Cafe, Agnes Tachyon, Super Creek [Chiffon-Wrapped Mummy], Gold Ship, Air Groove, Mejiro
Ryan, Winning Ticket, King Halo. What still fails: Kikuka Sho for the Medium Late runners (Ryan, Ticket, Teio), the
Junior G1s for a few that now train Power early (Air Groove's Hanshin JF 10, King Halo's Hopeful 9, Narita Brian's
Asahi Hai 7); a later start of the rule lost more than it saved.

## 4. What needs a live check

- **The whole gap is a simulator finding about non-Front runners, and every live goal result so far is a Front
  runner's** (Kitasan 13 of 14, Bourbon 1 of 1). The race scale (2.4) was fitted on Kitasan. Whether Pace/Late/End
  trainees really lose the Derby and Kikuka Sho at Power ~250 live, and whether Power training fixes it, is
  unverified. The first live careers of any Pace/Late/End trainee (the rotation's El Condor Pasa, Vodka, Meisho Doto
  or Haru Urara) settle it: watch Power at the Derby and Kikuka Sho and whether the bot now clicks plain Power
  (decision log rule `train:power` without GC-TRAIN-09 in `removed`).
- Haru Urara loses 354 ± 126 rating for +5 points of completion: if her live careers already pass, a `sprint` group
  override (`power_beats_rainbow_rule: []`) would undo it for her, but King Halo (Sprint Late) gains +5441.
- Agnes Tachyon live: keep her mood up through the Satsuki Sho (turn 31) or her Derby goal turns into the NHK Mile Cup.
  The live goal line shows which goal she has; the plan's goal-ready floors assume the Derby.
- Matikanefukukitaru's random goals: the policy's floors use the guide's first race (Yayoi Sho, Kokura Kinen); the
  live goal line names the real one.
