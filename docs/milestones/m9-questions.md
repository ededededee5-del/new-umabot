# M9 questions for the owner (2026-11-17)

The M9 offline session went ahead with the defaults below. Change any of them in `config/cm/cm22.yaml` (or tell the PC
session).

1. **League (Open or Graded).** **Answered 2026-11-17: Open** (`config/cm/cm22.yaml`, `open_rank_max: A+`, the
   cap still to be checked in game). Every finished career so far is S, so none is eligible: CM-mode careers must end
   at A+ or lower (a rating ceiling in the CM career settings, not built yet). Original question: `league: null` for now. The bot will pause at League Selection until you choose.
   The Open League's rank limit changed in 2026 (A+ or lower: re-check in game). If you pick Open, set `open_rank_max`
   and the picker drops higher-ranked veterans.
2. **Stat shortfall weight.** `shortfall_lengths_per_100: 0.5` is a placeholder: 0.5 lengths per 100 points under a
   slot's target, so the score can trade stats against skills. A gain.ts sweep over stats could replace it later.
3. **Veterans not played by the bot.** The picker sees only careers in the run DB (24 finished, mostly Kitasan Black;
   no Pasa, Grass Wonder, Tachyon or Nature yet). Should it also read your in-game Veteran list (screen reading or
   packets, later), or is a bot-played career the only kind it should register?
4. **Legacy is not recorded.** The run DB doesn't store parents or pink sparks, so Pasa is scored at her base Dirt B
   (−1.81 L) even after a 1★ pink Dirt legacy. Should careers record the chosen legacy (packets or the legacy screen)?
5. **Haru Urara / an open ace slot.** The plan names only El Condor Pasa as ace (the advice doc). Should a Dirt-A
   trainee (Urara, or a borrowed-spark Maruzensky) be allowed into slot 1 when her score beats Pasa's?
6. **CM-mode careers.** Brief 3 is offline only: no career runs with CM weights yet. The plan's targets and skill picks
   are ready for that; which trainee first (Pasa ace is the advice doc's order)?
