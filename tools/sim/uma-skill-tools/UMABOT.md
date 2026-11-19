# uma-skill-tools (own copy)

- Source: alpha123/uma-skill-tools @ 8b3f5e2, copied from the owner's reference folder (`uma_ref`, D) under the owner's
  decision of 2026-11-14 (reference code may be copied and run once reviewed); harm review recorded 2026-11-15 in
  `.claude/uma_ref_reviewed.json`.
- Licence: GPL-3.0-or-later (`LICENSE`). Private personal project: check the licence before sharing the bot.
- Left out: `tools/basinnhyou.ts` (the only network code: Google Sheets API), the `google-auth-library` and
  `google-spreadsheet` dependencies, and `test/` (87 MB of regression checkpoints).
- Changed (2026-11-19): `tools/gain.ts` takes `--hp`, which races both umas with `GameHpPolicy` (as
  `RaceSolverBuilder` does) instead of `NoopHpPolicy`, so recovery skills and a stamina shortfall count. Without `--hp`
  it runs exactly as upstream. Why: [r-hp-skills](../../../docs/milestones/r-hp-skills-2026-11-19.md).
- Dependencies: installed here with scripts disabled (`--ignore-scripts`); `node_modules/` is git-ignored.
- Used by `umabot/sim/skill_gain.py`: `npx ts-node --transpile-only tools/gain.ts -c <course> -s <skill> --nsamples N
  --seed 1 <uma.json>`, about 4 s per call at 200 samples.

Upstream docs: [README](README.md), [tools](tools/README.md). Used by the [simulator](../../../docs/simulator.md).
