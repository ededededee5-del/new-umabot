---
date: 2026-12-07
type: change
area: process
branch: claude/hygiene-aa6d45
commit: 98eb7da, 10a16fa, 781c230
files:
  - docs/notes/studio-branch-triage-2026-12.md
  - docs/incidents.md
  - docs/adr/0008-navigation.md
  - docs/STATUS.md
  - Home.md
related:
  - "[Status](../../STATUS.md)"
  - "[Branch triage](../studio-branch-triage-2026-12.md)"
  - "[Incidents](../../incidents.md)"
---
# Hygiene: branch triage, test truth, skill drift, incidents (master prompt H2, H5, H7, H8)

Part of the changes for 2026-12-07. Back to [Changes](README.md).

## What changed

- **H2:** [Studio and prewipe branch triage](../studio-branch-triage-2026-12.md): all 17 local `studio/*` branches
  and the 3 `prewipe/*` branches, file by file against `restart`, with their tests run and a code + security review of
  `studio/overnight-20261127-202442-6ff6`. Only 6ff6 (safety and loop fixes) and f71c (Studio panel) hold work the
  trunk lacks; the rest are snapshots already on the trunk. Nothing merged or deleted.
- **H8:** [docs/incidents.md](../../incidents.md) created: 23 incidents from 11-13 to 11-26, each with cause, fix
  commit (checked) and test. [ADR 0008](../../adr/0008-navigation.md) marked "accepted in practice" (built in M3,
  every live career runs on it; overlay and M3 live verification still open).
- STATUS "Now" line for this session; Home links the triage and the incident list.

## H5: test-suite truth (findings, little to change)

- **`pyproject.toml` already builds.** The glob key was replaced by one key per scenario in `90d5067` (2026-11-25).
  Checked today: `uv build --wheel` with setuptools 84.2.1 builds and packs every scenario's `data/*` and
  `config.yaml`; `uv sync --dry-run` resolves. Nothing to change. When the Grandmasters lane adds
  `umabot/policy/scenarios/grandmasters/`, it needs its own `package-data` key, or its data files won't ship.
- **`requires_dataset` skip: drafted, not applied.** The repo's guardrail hook refuses any new `pytest.skip` /
  `skipif` ("Adding skip/xfail to a test is blocked. If the test is wrong, explain why and ask."). Not worked around.
  The draft: a `tests/conftest.py` hook for a `requires_dataset(*sessions)` marker that skips, naming the folder, only
  while a named session's `labels.jsonl` lists frames whose `.webp` is missing ("datasets/dev-m4a: N of M frame
  images missing (lost in the 2026-11-24 wipe...)"); the test runs unchanged once the images are back. Tests to mark:
  `tests/perception/test_templates.py::test_find_fast_matches_find_on_every_dev_frame` (slow, 3 params:
  dev-m3, dev-m4a) and `tests/navigation/test_dialogs.py::test_the_mid_career_goal_splash_is_named_too` (dev-m4a).
  Confirmed today: the goal-splash test fails with `FileNotFoundError` at `umabot/perception/dataset.py:130`.
  **Owner:** allow the hook to pass this one marker, or apply it by hand.
- **Riko 0.899 vs 0.9: the data side is right.** `card_event_stats` gives Riko Kashimoto's events Stamina 0.522 +
  Guts 0.377 = **0.899**, Power 0.034. The 0.9 was a rough bound written into the test on 11-17 (`67d4339`), two
  minutes before the uma.guide cross-check (`2303961`) gave her events their branch outcomes; nothing in the game says
  0.9. `0cc5da6` (11-19) moved the bound to 0.85, and the test passes today (1 passed). Note: that 11-19 change
  lowered a test bound, which the standards forbid as a way to get a pass; here the bound itself was the error, and the
  test's point (mostly Stamina + Guts, Power under 5 %) still holds. No change made; `sim/` is the rank lane's.
- Not done here: golden-b (already fixed elsewhere) and the two `tests/cli` lock tests (main session).

## H7: where the skill and older notes are out of date (skill files are a read-only cache: not edited)

Skill out of date, for the owner:
- **`umabot-dev` (synced skill, `~/.claude/skills/synced/.../umabot-dev/SKILL.md`):**
  - §1.1 says "Day-to-day work is on `m7-dailies`, with a `restart` branch merged into it". Now: one trunk `restart`;
    `m7-dailies` was merged and retired on 2026-11-26 ([decision log](../decisions.md)).
  - §5.2 says "The standard pair is Maruzensky and Kitasan Black, with the live deck from
    `config/sim_live_deck.txt`". Now: the five R7/R8 trainees on their own decks
    (`tools/sim_ab.py --trainee five --deck own`, `sim.choice_events` off).
  - §7 says "code-review before merging into `m7-dailies`". Now: into `restart`.
  - It reads `docs/notes/handoff-*.md` first; the repo now reads `CLAUDE.md`, `docs/STATUS.md`, the decision log, the
    inbox and the newest change notes first.
- **Repo copy `.claude/skills/umabot-dev/`:** no branch or sim-pair text; one eval prompt
  (`evals/plan-race-list-detection/prompt.md`) uses Maruzensky as a scenario, which is fine.
- **Code default:** `tools/sim_ab.py` still defaults to the Maruzensky + Kitasan pair when `--trainee` is not given
  (`ROTATION`, line 30). The rank lane's to change, if wanted.
- **Older notes naming `m7-dailies` as current** (history, left as written): `docs/notes/handoff-2026-11-21.md`,
  `docs/milestones/r-m7-status.md`, `docs/superpowers/specs/2026-11-21-speed-and-rank-roadmap.md` (links the plan),
  `docs/notes/sim-2026-11-22-r7-calibration-r8-speed-screen.md`, `docs/notes/2026-11-22-speed-rank-offline-build.md`,
  `docs/notes/soak-2026-11-20.md`. Notes with the Maruzensky + Kitasan pair as the standard: `docs/milestones/r-m6-report.md`,
  `docs/notes/sim-2026-11-21-r1-finish-leftovers.md`, `docs/notes/sim-2026-11-22-choice-events.md`,
  `docs/superpowers/plans/2026-11-15-restart-m6-calibration-tuning-rollouts.md`.
- **Memory:** `umabot-datasets-after-wipe` says "never skip them on your own"; the December master prompt now asks
  for the `requires_dataset` skip (above).

## Found on the way (follow-ups for the owner)

- The trunk tracks plugin state: `.clawness/` (5 files) and `.cto-toolkit/learning/patterns.jsonl`, from `e73ea0e`.
  Proposal: `git rm --cached` and `.gitignore` both.
- `tests/test_screen_ambiguity_unknown.py` is red on the trunk (5 failed): `ccb6f6e` committed the tests without the
  screens fixes, which are in `521ed47` (6ff6). E1's.
- `ccb6f6e` saved four files with CRLF line endings; convert back to LF before cherry-picking 6ff6.
- 6ff6 finding 3: the loop frees the live lock when it can't kill a stuck child (a second bot could start).

## Why

- The December master prompt, Phase H ("clean the ground"), items H2, H5, H7, H8, given to this session by the main
  session.

## Checked

- Tests: branch tests as listed in the triage (f71c 56 passed; c98b 221 passed; 6ff6 124 passed; baselines 56 passed,
  11 failed; prewipe 3 tests on the trunk 5 passed). Trunk: `test_screen_ambiguity_unknown.py` +
  `test_vault_log.py` 5 failed, 39 passed; goal-splash 1 failed (FileNotFoundError), Riko test 1 passed. The whole
  suite could not run: the PC ran out of memory with five sessions open (MemoryError at collection).
- `uv build --wheel` (setuptools 84.2.1) OK; `uv sync --dry-run` OK.
- Commit ids in the incident list checked with `git log -1`.
- Live: none (no game started).

## Related notes

- [Branch triage](../studio-branch-triage-2026-12.md)
- [Incidents](../../incidents.md)
- [ADR 0008](../../adr/0008-navigation.md)
- [Status](../../STATUS.md)
- [Overnight safety fixes](2026-11-26-overnight-safety-fixes.md)
- [Home](../../../Home.md)
