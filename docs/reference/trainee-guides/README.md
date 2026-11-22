# Trainee guides (one note per owned trainee)

Collected 2026-11-22 for the owner's 29 owned trainees (`data/owned_trainees.json`), to feed the trainee plans
(`data/trainee_plans.json`) and the rank work in the [speed and rank roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md).
Back to the [reference README](../README.md) and [Home](../../../Home.md).

Every claim names its source (video title + channel + URL + timestamp, or a page URL). Global server first; Japanese
sources only when marked. Nothing here changes the bot by itself: a rule taken from a guide goes through the simulator
(paired A/B, pass rule first) before it plays live (CLAUDE.md, speed and rank standards).

Each note follows the same sections:

1. **Sources**: what was read or watched, with dates; what kind (YouTube, written guide, wiki).
2. **Build**: distance, style, the stat order and targets (by end of Junior, Classic, Senior summer, final).
3. **Training**: what to train when; which supports she likes; anything about friendship or the Grand Concert.
4. **Races**: goal races and what each needs (stats, aptitude); optional races worth running or skipping.
5. **Events**: her events with a choice that matters (especially traps: conditions, stat losses).
6. **Skills**: the skills to buy first for her distance and style; skills to skip.
7. **Compared with her plan**: where the guides agree or disagree with `data/trainee_plans.json` (targets, skills_buy,
   skills_skip, priority).
8. **Confidence**: how many independent sources agree; what is one person's opinion.

## The notes

The scenario's own guide pile is [grand-concert-guides.md](../grand-concert-guides.md) (25 sources: song and lesson
order, tokens, concerts, contradictions with the [playbook](../grand-concert-playbook.md)).

| Trainee | Distance | Style | Stars |
|---|---|---|---|
| [[Gilded Shrine to Glory] Kitasan Black](gilded-shrine-to-glory-kitasan-black.md) | Long | Front | 3 |
| [[Beyond the Horizon] Tokai Teio](beyond-the-horizon-tokai-teio.md) | Medium | Pace | 3 |
| [[Hot☆Summer Night] Maruzensky](hot-summer-night-maruzensky.md) | Mile | Front | 3 |
| [[Stone-Piercing Blue] Grass Wonder](stone-piercing-blue-grass-wonder.md) | Mile | Late | 2 |
| [[El☆Número 1] El Condor Pasa](el-numero-1-el-condor-pasa.md) | Mile | Pace | 2 |
| [[Maverick] Narita Brian](maverick-narita-brian.md) | Long | Pace | 3 |
| [[Emperor's Path] Symboli Rudolf](emperors-path-symboli-rudolf.md) | Medium | Late | 3 |
| [[Creeping Shadow] Manhattan Cafe](creeping-shadow-manhattan-cafe.md) | Long | Late | 3 |
| [[MB-19890425] Mihono Bourbon](mb-19890425-mihono-bourbon.md) | Medium | Front | 3 |
| [[Rosy Dreams] Rice Shower](rosy-dreams-rice-shower.md) | Long | Pace | 3 |
| [[Tach-nology] Agnes Tachyon](tach-nology-agnes-tachyon.md) | Medium | Pace | 1 |
| [[Murmuring Stream] Super Creek](murmuring-stream-super-creek.md) | Long | Pace | 2 |
| [[Chiffon-Wrapped Mummy] Super Creek](chiffon-wrapped-mummy-super-creek.md) | Medium | Pace | 3 |
| [[Jokester ☆ Vibes] Tosen Jordan](jokester-vibes-tosen-jordan.md) | Medium | Pace | 3 |
| [[Lucky Tidings] Matikanefukukitaru](lucky-tidings-matikanefukukitaru.md) | Long | Late | 3 |
| [[Dot-o'-Lantern] Meisho Doto](dot-o-lantern-meisho-doto.md) | Medium | Pace | 3 |
| [[Clippety-Tippety-Clop] Matikanetannhauser](clippety-tippety-clop-matikanetannhauser.md) | Long | Late | 2 |
| [[Red Strife] Gold Ship](red-strife-gold-ship.md) | Long | End | 2 |
| [[Wild Top Gear] Vodka](wild-top-gear-vodka.md) | Mile | Late | 2 |
| [[Peak Blue] Daiwa Scarlet](peak-blue-daiwa-scarlet.md) | Medium | Front | 2 |
| [[Empress Road] Air Groove](empress-road-air-groove.md) | Mile | Late | 2 |
| [[Scramble☆Zone] Mayano Top Gun](scramble-zone-mayano-top-gun.md) | Medium | Front | 2 |
| [[Down the Line] Mejiro Ryan](down-the-line-mejiro-ryan.md) | Medium | Late | 1 |
| [[Get to Winning!] Winning Ticket](get-to-winning-winning-ticket.md) | Medium | Late | 1 |
| [[Blossom in Learning] Sakura Bakushin O](blossom-in-learning-sakura-bakushin-o.md) | Sprint | Front | 1 |
| [[Bestest Prize ♪] Haru Urara](bestest-prize-haru-urara.md) | Sprint | Late | 1 |
| [[Rising☆Fortune] Matikanefukukitaru](rising-fortune-matikanefukukitaru.md) | Long | Late | 1 |
| [[Poinsettia Ribbon] Nice Nature](poinsettia-ribbon-nice-nature.md) | Medium | Late | 1 |
| [[King of Emeralds] King Halo](king-of-emeralds-king-halo.md) | Sprint | Late | 1 |

## What the pile found across the plans (to check, then test in the simulator)

Collected by five research agents on 2026-11-22 (YouTube and written guides). Almost no YouTube video covers these
cards in Grand Concert: most are URA, Unity Cup or Trackblazer runs, two channels (Torena Chan, Certified Guides) are
auto-scripted and count as one weak source, and most Grand Concert numbers come from Game8, which is also where the
plans came from. So these are leads, not rulings.

1. **Unique skill names for 1-2 star cards.** The plans name the 3-star unique; below 3 stars each card has a weaker
   one under another name (Gold Ship, both Super Creeks, Tachyon, both Fukukitarus, Vodka, Daiwa, Ryan, Winning
   Ticket, Nice Nature and more). Data fix, no simulator needed; affects skill valuing only where the plan names it.
2. **Inherited green skills aren't in `skills_buy`.** The skills each plan lists under its parents are not on the buy
   list, so the shop wouldn't buy them when offered.
3. **Stamina gates for Long goals.** Trainees with Long goals (Rudolf, Bourbon, Ryan, Mayano, Winning Ticket, Nice
   Nature, Daiwa's Arima, Tannhauser, Rice Shower, Cafe) have Stamina low in the plan and no stamina by date; the
   guides agree on roughly 400-500 by Kikuka Sho and 600+ by Tenno Sho (Spring). The simulator already fails Rudolf's
   Kikuka in 67 of 100 careers. The goal-ready push (GC3) covers Speed/Power/Stamina for placing goals; check why it
   doesn't reach these numbers.
4. **Wit above Power.** Several plans train Wit before Power; every guide that ranks them disagrees.
5. **Extra races for fans.** Most plans add races for unique-skill fans; Grand Concert guides say races give no
   Performance Points. A real trade-off: simulator A/B.
6. **Hidden events the plans chase that can't fire** (Vodka's needs two Arima wins; Fukukitaru's random goals) and
   **plan notes that are wrong** (Maruzensky: Radio Nikkei Sho is 1800 m, her A distance, not Long; Haru Urara's goal
   20002 is the JBC Sprint).
7. **New event traps** (Slow Metabolism and stat-loss choices) per trainee, for the event overrides.
8. **Missing key skills:** Groundwork for Maruzensky (her unique needs a recovery skill), Swinging Maestro for several.
