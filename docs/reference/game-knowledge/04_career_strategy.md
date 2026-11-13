# 04 · Turn-by-turn career strategy (rules a bot can follow)

Sources: Game8 training guide, Erzzy's Global reference doc, uma.guide scenario guides, the transcripts in `08_videos.md`, and umasim's AI selectors (`reference/umasim/`).

## Phases
1. **Junior (turns 1–24): bond first.** Click the facilities with the most non-orange cards (+7 bond each). Hints count (+5 bond and a skill). Level the facilities you'll live on (Speed and Wit to Lv2–3 by late August Junior).
   Erzzy scoring: Wit +1 · facility of a stat your deck covers +0.5 · each non-orange card +1 · hint +1 → pick the highest.
2. **Classic (25–48): rainbows.** Once most cards are orange (target: before early June Classic), wait for rainbows. On dead turns, train Wit (energy) or race (G1 if possible).
3. **Summer camp (Classic and Senior, early July–late Aug):** all facilities Lv5. Enter with ~full energy and Great mood (rest or recreation in late June). Train your main stats if there are ≥ 2 rainbows, otherwise Wit. It's also a good time to patch lagging stats.
4. **Senior (49–72):** push the main stats toward targets and caps. Race G1s on dead turns.
5. **Finale (73–78):** energy has no future value, so take max-gain trainings even at higher failure.

## Training choice
- Score = (expected stat value, using the 03 value function, + bond/hint value) × (1 − p) − failure_cost × p. Hard cap ~20 % failure; 15–25 % is the usual "rest now" band.
- Multiple rainbows: prefer the stat your deck has the most cards for (it rainbows most). Ignore a lone rainbow on a weak stat.
- Guts costs the most energy and is usually the least valuable stat (except for rank pushes, or when Guts is a scenario cap like Grand Concert's 1500).
- Wit: +5 energy and Speed. It's the default "dead turn" click and energy management tool.
- After a failure: retrain the same facility next turn (Game8).

## Energy and mood
- Keep energy ≥ 50 % when possible. Failure starts below ~52 energy on non-Wit facilities (see 01).
- Rest before summer camp, or when the best rainbow is too risky.
  Don't rest, or sit at full energy, right before a guaranteed energy event (New Year +30 or +20, raffle +20/+30, Trackblazer's guaranteed +20/+30). Spend energy first.
- Mood: Good/Great = +10 %/+20 % on gains (more with card mood effect). Raise it if ~6+ good turns follow. Free mood-ups: Classic late Mar, Senior late Jan (raffle), Senior early Apr (fan meeting), and race wins in the Fall Triple Crown period.
- Pal date (Riko, Light Hello, Aoi, …) instead of Rest. Plain Recreation when mood ≤ Normal and ~6 good turns follow.
- New Year event: take energy unless energy is full, then SP (Erzzy). Junior→Classic New Year gives ~44 energy with Light Hello and recreation (video 2).
- "Extra training" event (+5 stat −5 energy or +5 energy): take energy unless you're about to rest or refill.

## Races (optional)
- Run only races with ≥ B (ideally A) aptitude in both distance and surface. One-star (low aptitude) races lose.
- G1 days: race unless you have a triple rainbow or a strong double (URA, Unity, GC). In Trackblazer, race almost every graded race (see 02).
- Max 2 in a row normally. 3–5 are fine at the end of a year (the streak resets). Goal races are exempt.
- Don't race at 0 energy (mood and skin penalties). Trackblazer: carry a Skin Outbreak cream and a Miracle Cure.
- Alarm clocks: retry lost goal races. Retry optional races only when the run depends on it.

## Conditions (cure promptly at the Infirmary, or for free in summer camp)
Negative: Practice Poor (+2 % fail), Under the Weather (+5 % fail, infirmary can't fix), Migraine (mood can't rise), Skin Outbreak (random mood drops), Night Owl (random −10 energy), Slow Metabolism (no Speed from training), Slacker (refuses training), Not Ready (+5 energy cost on races).
Positive: Practice Perfect ○ (−2 % fail) / ◎ (−4 %), Charming (+40 % bond gain), Fast Learner (−10 % skill cost), Hot Topic (+40 % Chairman and Reporter bond).
Full list with machine-readable effects: UmaBot already has `uma-data/conditions.json`.

## Acupuncturist (≈ 10 % chance per training; 5 options)
| Option | Success | Success effect | Failure effect |
|---|---|---|---|
| Charm | 50–85 % | +20 energy, mood +1, Charming | −10 energy, mood −1, Practice Poor |
| Winning / Recovery | 40–60 % | Corner Recovery + Straightaway Recovery (≈ 320 SP of skills) | mood −2, −20 energy |
| Health / Energy | 70–100 % | max energy +12, +40 energy, cures all | −20 energy, mood −2, Practice Poor |
Erzzy: Charm early in a run, Recovery late in a run when the skills are needed, Energy when they aren't (e.g. CM builds). Accepting needs a confirm click ("reconsider" loop; Umaplay fix).

## Raffle and New Year (Senior)
Raffle: tissues ~10 % (mood −1), carrot ~50 % (+20 energy), bushel ~30 % (+20 energy, mood +1, +5 all), steak ~10 % (+30, mood +1, +10 all), hot spring ~3 % (+30, mood +1, +10 all). Avoid full energy before it.
New Year 1: +10 stat / +20 energy / +20 SP. New Year 2: +30 energy / +5 all stats / +35 SP.

## Uma-specific rules worth hardcoding (Erzzy, URA)
- Agnes Tachyon: keep mood ≥ Normal for the Satsuki Sho, or her goal changes.
- Curren Chan: win Hakodate Sprint S., Keeneland Cup and Centaur S. → +25 energy, mood +1, +15 Spd/Pow and a hint.
- Gold Ship: win the Takarazuka Kinen twice → mood +1 and Charming (or Gatekept).
- Haru Urara: win the JBC Sprint and Champions Cup (12,000 fans to enter).
- Mayano Top Gun: Fast Learner guaranteed at ≥ 600 Wit when her event fires.
- Mejiro McQueen: Fall Triple Crown → +15 Spd/Sta/Gut and SP.
- Narita Taishin: cure Practice Poor after the Nikkei Sho → +15 all, 63 SP (Practice Perfect ◎ → +20 all, 70 SP).
- Rice Shower: the Tenno Sho Spring needs 600 Stamina.
- TM Opera O: Fall Triple Crown → +10 all, 20 SP. Tokai Teio: Spring Triple Crown → +25 Spd/Pow. Vodka: QE II Cup win → mood +1.
- Trackblazer disables uma goals and secret events (Suzuka can't get Runaway, Ardan can't get Glass Legs).

## When to restart
Quit early runs that are clearly bad. Erzzy budgets ~15 minutes for a bad run vs 90 for a good one.
Signs: first inheritance is bad; Junior facilities still Lv1; bonds not orange by Classic summer; in Unity, the first team race was lost.
For a bot this is a TP decision. Abandoning costs the TP already spent, so restart only before ~turn 24.
