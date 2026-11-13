# 07 · Concrete UmaBot improvements this research supports (ordered by expected gain)

These map to UmaBot's own gap list (`uma-data/FORMAT.md` "Gaps", `uma-bot/docs/rules_notes.md` "Gaps for other lanes" and "Assumptions to confirm").

1. **Exact Global numbers from master.mdb** (`10_game_data_master_mdb.md`, `tools/extract_master_mdb.py`).
   Fills the training gains for Trackblazer and Grand Concert levels 2–4 (now also in `data/training_tables_umasim_JP.csv` and `01`), the official skill `grade_value`s, rank thresholds and, likely, EN event choice text.
2. **Replace the failure guess with the formula** (`01` §2): `(E−100)(10E−F)/400 × card multipliers`, ceil, clamp 0–99, plus conditions. Use it to *predict* failure for facilities that haven't been inspected yet, and to sanity-check OCR (the pool background bug).
3. **Rank mode value function** (`03` §9): score trainings, events and the final skill buy by Δrating. That means the stat_score table on the projected final stat, 2.0 rating per SP, the scenario caps, and skill `grade_value × aptitude_mult`. Add `RunPlan.goal="rank"` next to `"parent"`.
4. **Estimated gains = the real formula** (`01` §1) with card data from `support_cards.json`: friendship multiplies across cards, the +5 % per head, the mood term with card mood effect, stat bonus added first, growth.
   This replaces `base × 1.25^friendship × …` in rules v7. Important while gains OCR recall is ~16 %.
5. **Card placement probabilities** (`01` §4) to estimate the value of resting, a Reset Whistle, or "wait for rainbow" turns.
6. **Scenario hooks** (`02`):
   - Unity: burst and flame scoring (uma.guide turn values), opponent choice (avoid ≥ 3 △/×), restart after losing race 1, fix the team before Zenith, facility level from team rank.
   - Trackblazer: shop policy table, race-vs-train threshold (≥ 80 with items), year-end streak reset, 3 hammers for the Climax, keep ~150 coins for the final shop.
   - Grand Concert: token budgeting for priority songs, ≥ 3 songs per concert, 18 before GIRLS' LEGEND U, spend everything at the end.
   - Grand Masters (December): fragment and colour planning.
7. **Rest, recreation and race EV** from the outcome tables (`01` §5–6), including the consecutive-race penalty table with the year-end reset (the rules currently cap at 2 in a row).
8. **Event defaults** (`04`): New Year (energy unless full, then SP), Extra Training, the Acupuncturist (Charm early, Recovery late), raffle timing, and uma-specific secret-event conditions.
9. **Skill buy timing:** after the Senior Inspiration (early April) or at career end. Hint trimming for multi-hint cards. Remove ×-skills first (~3.2 rating/SP).
10. **Parent mode:** blue-spark star odds by final stat (> 1100 → 10 % 3★), white-skill count, G1 overlap for affinity (`06`).
11. **Race mechanics for goal-race safety** (`05`): required stamina by distance and style (subtract 400 in career), skill activation and rushing from Wit. That gives a cheap win-probability estimate before optional races.
12. **Planner architecture** (from UmaAi): simulator, then a handwritten policy, then Monte Carlo rollouts per action. umasim's Kotlin calculators and the scenario `*Calculator.kt` files are a ready-made reference for the simulator part (AGPL-3; fine for a private bot).
