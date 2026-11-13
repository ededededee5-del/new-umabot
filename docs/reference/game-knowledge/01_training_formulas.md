# 01 · Training formulas (stat gains, failure rate, energy, cards)

Everything here is community reverse-engineering, mostly from umasim (mee1080, AGPL-3), which
is the most complete open implementation. Code copies are in `reference/umasim/`. Numbers marked
**JP** come from the Japanese client's latest balance. Global sometimes differs, so check against
`master.mdb` (see `10_game_data_master_mdb.md`) or on-screen readings.

## 1. Stat gain per training (per stat, including skill points)

```
gain = floor( (base + Σ stat_bonus)                       # base = facility table value for this stat (0 → no gain)
            × (1 + growth%/100)                            # trainee's growth rate for this stat (not applied to SP)
            × Π friendship_factor                          # only cards on their OWN specialty facility with bond ≥ 80 (orange)
            × (1 + mood_coef × (1 + Σ mood_effect%/100))   # mood_coef: Great +0.2, Good +0.1, Normal 0, Bad −0.1, Awful −0.2
            × (1 + (Σ training_effect% + scenario/item bonus%)/100)
            × (1 + 0.05 × cards_on_facility)               # every card/NPC on the facility, rainbow or not
            × scenario_factor )                            # e.g. item multipliers; 1.0 by default
```
Source: `reference/umasim/Calculator.kt::calcTrainingStatus`. umasim caps a single gain at 100 and adds 0.0002 before flooring.

- **Stat bonus** (e.g. "Speed Bonus +1") is added to the base *before* every multiplier, and applies to every stat that facility raises. Summed across cards.
- **Friendship bonuses multiply each other** (25 % and 10 % → ×1.375, not ×1.35). The card's own "unique friendship" also multiplies.
- **Training effect and mood effect add** within their category, then multiply.
- On-screen gains already include mood. Don't apply mood a second time (UmaBot rules v7 already does this).
- Friend/Pal cards (Riko, Light Hello, …) never rainbow. They only add the ×1.05 per head and their events.

### Base values by facility (Lv1 → Lv5; columns: Spd/Sta/Pow/Gut/Wit/SP/Energy)
Full table with failure constants: `data/training_tables_umasim_JP.csv`.

| Scenario | Speed Lv1 | Stamina Lv1 | Power Lv1 | Guts Lv1 | Wit Lv1 |
|---|---|---|---|---|---|
| URA (JP) | 11/0/6/0/0/4/−21 | 0/10/0/6/0/4/−19 | 0/6/9/0/0/4/−20 | 5/0/5/8/0/4/−22 | 2/0/0/0/10/5/+5 |
| Unity Cup (JP) | 8/0/4/0/0/4/−19 | 0/8/0/6/0/4/−20 | 0/4/9/0/0/4/−20 | 3/0/3/6/0/4/−20 | 2/0/0/0/6/5/+5 |
| Unity Cup (Global, GameTora) | 8 Spd 4 Pow, SP2, −19 | 7 Sta 3 Gut, SP2, −17 | 4 Sta 6 Pow, SP2, −18 | 3/3/6 Gut, SP2, −20 | 2 Spd 6 Wit, SP3, +5 |
| Trackblazer (JP = Global per uma.guide) | 8/0/4/0/0/2/−19 | 0/7/0/3/0/2/−17 | 0/4/6/0/0/2/−18 | 3/0/3/6/0/2/−20 | 2/0/0/0/6/3/+5 |
| Grand Concert | 8/0/4/0/0/4/−19 | 0/8/0/6/0/4/−20 | 0/4/9/0/0/4/−20 | 2/0/2/7/0/4/−20 | 2/0/0/0/6/5/+5 |
| Grand Masters (coming to Global) | 10/0/3/0/0/5/−19 | 0/8/0/6/0/5/−20 | 0/4/9/0/0/5/−20 | 2/0/3/9/0/5/−20 | 2/0/0/0/8/5/+5 |

Per level: the main stat is +1 per level (Lv4 and Lv5 also raise the secondary stat). Energy cost rises by 1, 1, 2, 2. Wit is always +5 energy.
Trackblazer per-level values (uma.guide), Lv1→Lv5:
Speed 8/4/2/−19 → 9/4/2/−20 → 10/4/2/−21 → 11/5/2/−23 → 12/6/2/−25 · Stamina 7/3 → 8/3 → 9/3 → 10/4 → 11/5 (energy −17…−23) ·
Power 4/6 → 4/7 → 4/8 → 5/9 → 6/10 (−18…−24) · Guts 3/3/6 → 3/3/7 → 3/3/8 → 4/3/9 → 4/4/10 (−20…−26) · Wit 2/6 → 2/7 → 2/8 → 3/9 → 4/10, SP 3, +5.
Grand Concert per level (uma.guide): Speed +8/+9/+10/+11/+12 Spd with +4/4/4/5/6 Pow; Stamina 8→12 Sta with 6/6/6/7/8 Gut; Power 9→13 Pow with 4/4/4/5/6 Sta;
Guts 7→11 Gut with Spd 2/2/2/3/3, Pow 2/2/2/2/3; Wit 6→10 Wit with Spd 2/2/2/3/4. SP +4 (Wit +5).

> ⚠️ Global Unity Cup got a balance update on 2026-07-01, so GameTora's "Global" column may be pre-update. Treat the Global row as unconfirmed until it's read from master.mdb or the screen.

### Facility level rules
- URA, Trackblazer, Grand Concert, Grand Masters: +1 level per **4 uses** of that facility (max 5). Trackblazer "Training Application" items add +1 permanently.
- Unity Cup: the level follows **team rank** per stat (F/G→1, D/E→2, B/C→3, A→4, S→5), not use count.
- Summer camp (Classic and Senior, early July → late August, 4 turns each): every facility counts as Lv5.
- Grand Masters: Darley Wisdom temporarily pushes facilities past Lv5 for one turn.

## 2. Failure rate (umasim `calcTrainingFailureRate`)
```
if energy ≥ 100 → 0
base      = (energy − 100) × (energy × 10 − F) / 400        # F = facility failure constant from the table (Speed L1 520, Stamina 507, Power 516, Guts 532, Wit 320; +4 per level, Wit +1)
supported = base × Π card_failure_mult × (1 − scenario_failure_down/100)
failure%  = clamp(ceil(supported), 0, 99) + condition_mod    # Practice Poor +2, Practice Perfect ○ −2, (JP-only conditions +5/−2)
```
- `card_failure_mult = (100 − card.failureDown)(100 − unique.failureDown)/10000`.
- Worked example (Speed L1, no cards): energy 50 → (−50)(500−520)/400 = 2.5 → **3 %**. Energy 30 → 38.5 → **39 %**. Energy ≥ 52 → 0 %.
- Wit (F=320) only starts failing below ~32 energy.
- Trackblazer **Good-Luck Charm** sets failure to 0 for one turn. Unity Cup **Extreme Spirit Burst** sets that training's failure to 0.

### What a failure costs (umasim, matches Game8 and Erzzy)
- Wit failure: no penalty except the turn (you still get the +5 energy).
- failure < 30 %: mood −1, trained stat −5 (sometimes adds Practice Poor).
- failure ≥ 30 %: energy +10, mood −2 to −3, trained stat −10, two random stats −10 (worse event, may add Practice Poor).
- Erzzy: worst-outcome odds 0 % at 1–19 % failure, ~30 % at 20–79 %, 100 % at 80 %+.
- Decision rule from Erzzy: if (stat gain) < 2 × failure%, rest instead. Example: 27 % failure with +51 total → 51 < 54 → rest.

## 3. Energy
- Training energy cost after cards: `base − floor(base × (Σ card_energy_down% + scenario_energy_down%)/100)`.
- Wit: `+5 + Σ wit_friendship_recovery` (only from cards rainbowing on Wit).
- Grand Masters Darley: 10–23 % energy discount by level.

## 4. Support card mechanics
- **Where cards appear** (umasim `calcCardPositionSelection`): the specialty weight is `100 × (1+spec%)(1+unique spec%)(1+bonus%)`. Every other stat has weight 100 and "absent" has weight 50. With no specialty bonus that gives an 18.2 % chance per facility. Example: +80 % specialty → 180, ×1.2 unique → 216, so 216/666 = 32.4 % on its stat (umareference).
- Friend and Pal cards: equal weight on all 5 stats, plus "absent" at 100.
- **Hint chance per training** = `0.025 + 0.05 × (1 + hint_freq%)(1 + unique hint_freq%)`.
- **Bond gain:** normal training +7, hint training +5, card event +5/+10. Charming adds +2 per training (Erzzy: +40 % bond gain). Orange (rainbow) needs ≥ 80.
- **Race bonus:** race stats and SP × (1 + Σ race_bonus%). Erzzy's table shows a jump at 34–35 %, and Trackblazer guides want ≥ 50 %.
- **Skill point bonus:** added to SP base before the multipliers.
- **Event recovery up / event effect up:** multiply that card's own events.
- **Initial stats / initial bond:** applied at career start.
- kamigame formula list (JP): https://kamigame.jp/umamusume/page/147018895071419650.html

## 5. Rest, recreation, infirmary (normal turns, not summer)
| Action | Outcomes (umasim / Erzzy) |
|---|---|
| Rest | +70 energy 25 % · +50 62 % · +30 10 % · +30 and mood −1 (Night Owl risk) 3 % |
| Recreation (no Pal) | Karaoke mood +2 ~35 % · Stroll mood +1, +10 energy ~30 % · Shrine mood +1 with +10/+20/+30 energy 20/10/5 % · crane game after-event 25 % (Classic+) |
| Summer camp Rest | +40 energy, mood +1, and cures all bad conditions (umasim `isLevelUpTurn`) |
| Infirmary | +20 energy, cures one condition (all at once on Tazuna outings 2 and 4) |
| Pal card date (Riko, Light Hello, …) | usually mood +1 plus energy and stats; since 2026-02-05 Riko no longer needs a green bond. Use it instead of Rest. |

Mood multiplier on stats is ±10 % per step (±20 % at Great/Awful) plus card mood effect. In races, mood changes stats by ±2 % per step.

## 6. Race rewards (career, non-goal; umasim + Erzzy)
| Grade (1st place) | Stats | SP |
|---|---|---|
| G1 | +10 to one random stat | +45 |
| G2 / G3 | +8 | +35 |
| OP / Pre-OP | +5 | +35 |
| Goal races (G1) | 5 stats × 3 | +45 |
- Everything × (1 + race bonus %). Lower placings pay less. A race costs −15 energy (goal races: free).
- Fans gained = `base_fans × U(0.010, 0.0109) × (100 + fan_bonus%)`.
- Skill hint after a win: 10 % on turf, 20 % on dirt (Erzzy).
- Consecutive optional races (goal races exempt):

| Race in a row | 1 | 2 | 3 | 4+ |
|---|---|---|---|---|
| Mood −1 (energy > 0) | 0 % | 0 % | 60 % | 100 % |
| Mood −1 (energy 0) | ~15–20 % | ~33 % | ~90–95 % | 100 % |
| Skin Outbreak (energy > 0) | 0 | 0 | 12–15 % | 33 % |
| −10 to 3 random stats | 0 | 0 | 0 | 40 % |
- **The streak counter and debuffs reset at the end of each year**, so 5 G1s in a row ending in late December is fine (video 3, `08_videos.md`).
