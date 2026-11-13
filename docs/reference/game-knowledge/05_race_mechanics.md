# 05 · Race mechanics (what stats actually do in races)

Exact formulas from umasim's race module (`reference/umasim/RaceState.kt`, `constants.kt`, ported from uma-clock-emu), plus GameTora's Race Mechanics Handbook, uma.guide and KuromiAK's doc.
These matter for building strong umas (Champions Meeting, Team Trials, goal races) more than for rank.

## Stats before a race
- Above 1200, a stat counts half: `eff = 1200 + (stat − 1200)/2`. Hard limit 2000 (2500 after the JP 5th anniversary).
- Mood multiplier: Great 1.04 · Good 1.02 · Normal 1.00 · Bad 0.98 · Awful 0.96.
- Career races add a hidden +400 to all stats, so goal races are easier than they look.
- Course stat thresholds: some tracks give +5/10/15/20 % Speed if the listed stat(s) are ≤ 300 / ≤ 600 / ≤ 900 / > 900.
- Ground: heavy ground −50 Speed. Turf non-firm −50 Power. Dirt firm −100, good −50, soft/heavy −100 Power.
- Effective Wit × strategy aptitude: S 1.1, A 1.0, B 0.85, C 0.75, D 0.6, E 0.4, F 0.2, G 0.1.

## Speeds
- Base speed `v_base = 20 − (distance − 2000)/1000` m/s.
- Phase target speed (Early/Mid/Late): `v_base × (style_coef[phase] + wit × log10(wit/10)/550000 − 0.00325)`. In the late phase add `sqrt(speed/500) × distance_apt_coef`.
- Style coefficients (early/mid/late): Front 1.0/0.98/0.962 · Pace 0.978/0.991/0.975 · Late 0.938/0.998/0.994 · End 0.931/1.0/1.0 · Runaway 1.063/0.962/0.95.
- **Max spurt speed** = `(v_base × (late_coef + 0.01) + sqrt(speed/500) × dist_apt) × 1.05 + sqrt(500 × speed) × dist_apt × 0.002 + (450 × guts)^0.597 × 0.0001`.
- Distance aptitude (speed) S 1.05, A 1.0, B 0.9, C 0.8, D 0.6, E 0.4, F 0.2, G 0.1.
- Speed only matters in the late race and last spurt.

## Acceleration
- `accel = 0.0006 × sqrt(500 × power) × style_accel_coef × surface_apt × distance_apt_accel`. The start dash adds +24 until 0.85 × v_base.
- Style accel coefficients (early/mid/late): Front 1.0/1.0/0.996 · Pace 0.985/1.0/0.996 · Late 0.975/1.0/1.0 · End 0.945/1.0/0.997 · Runaway 1.17/0.94/0.956.
- Surface aptitude (accel): S 1.05, A 1.0, B 0.9, C 0.8, D 0.7, E 0.5, F 0.3, G 0.1. Distance aptitude (accel): S–D 1.0, E 0.6, F 0.5, G 0.4.

## HP (stamina)
- **Max HP** = `distance + 0.8 × stamina × style_hp_coef`. Front 0.95, Pace 0.89, Late 1.0, End 0.995, Runaway 0.86.
- **HP per second** = `20 × (v − v_base + 12)² / 144 × ground_coef`. In the late phase and last spurt × `(1 + 200/sqrt(600 × guts))`.
  Rushing ×1.6, spot struggle ×1.4 (Runaway ×3.5), pace-down ×0.6, downhill mode ×0.4.
- Gold recovery = 5.5 % of max HP, white 1.5 %. Unique heals 3.5 % below 3★ and 5.5 % at 3★+.
- If HP can't cover a full spurt, the game picks a slower spurt. Wit affects that choice (15 + 0.05 × Wit % per candidate).

### Required stamina (Erzzy chart; 1200 Speed/Power, 600 Wit, heals only; Front/Pace/Late/End)
| Race | Front | Pace | Late | End |
|---|---|---|---|---|
| Sprint 1400 | 570 | 540 | 500 | 510 |
| Mile 1800 | 800 | 770 | 720 | 740 |
| Mile 1800 + 1 gold heal | 640 | 600 | 560 | 580 |
| Medium 2400 + 1 gold | 910 | 930 | 870 | 900 |
| Medium 2400 + 2 gold | 710 | 720 | 680 | 700 |
| Long 2600 + 1 gold | 1130 | 1110 | 1030 | 1060 |
| Long 2600 + 2 gold | 900 | 870 | 820 | 850 |
| Long 3200 + 2 gold | 1080 | 1060 | 990 | 1020 |
| Long 3200 + 3 gold | 830 | 800 | 750 | 780 |
In career races, subtract ~400 (hidden bonus). A Stamina shortfall hurts more than a Speed one: 100 below the requirement makes 1 Stamina ≈ 3 Speed, and 300 below makes Speed nearly worthless.
Spreadsheet: https://docs.google.com/spreadsheets/d/1x6go-4Er40nbC3WgsXqHD5GkyzC_zbJ141C96OodVew · calculator: daftuyda.moe/stamina.

## Guts, Wit, Power extras
- Guts thresholds (Erzzy): Sprint 210, Mile/Dirt 260, Medium 320, Long 3000 380, Long 3600 440. Target ~300, rarely > 400.
- **Skill activation chance** = `max(100 − 9000/wit, 20) %` (base Wit). 300 → 70 %, 600 → 85 %, 900 → 90 %, 1200 → 92.5 %.
- **Rushing (kakari) chance** = `(6.5 / log10(0.1 × wit + 1))² %` (−3 % with Self-Control). 300 → 19 %, 600 → 13.3 %, 900 → 11 %, 1200 → 9.7 %. Lasts up to 12 s (60 % end roll every 3 s).
- Power above 1200 enables "power conservation", released at the spurt for extra acceleration.
- Stamina above 1200 on 2100 m+ races enables the "stamina contest" (extra spurt speed).
- Dueling and spot struggle speed scale with Guts: `(200 × guts)^0.708 × 0.0001` and `(500 × guts)^0.6 × 0.0001`.

## Phases (fractions of distance)
Early 0–1/6 · Mid 1/6–2/3 · Late 2/3–5/6 · Last spurt 5/6–end. Position keep runs until mid-race (checks every 2 s). The start delay is random 0–0.1 s and Wit does not affect it.

## Team Trials frequencies (Erzzy; useful for picking builds)
Sprint 1200 m 54 %, 1400 m 38 % · Mile 1800 m 58 %, 1600 m 37 % · Medium 2000 m 63 %, 2200 m 20 %, 2400 m 13 % · Long 2600 m 37 %, 2500 m 18 %, 3000 m 17 % · Dirt 1800 m 55 %, 1700 m 35 %.
Season: spring 40 %. Weather: sunny 58 %. Ground: good 77 %.

## Simulators (to evaluate a build offline)
- Umalator / VFalator (Global): https://alpha123.github.io/uma-tools/umalator-global · https://kachi-dev.github.io/uma-tools/umalator-global (source github.com/alpha123/uma-tools, kachi-dev/uma-tools)
- umasim race emulator (mee1080): https://kachi-dev.github.io/umasim-en/race. The Kotlin source is in `reference/umasim/`, and it also ships an MCP server, so Claude Code could query races directly.
- Skill activation visualizer: https://alpha123.github.io/uma-tools/skill-visualizer-global
