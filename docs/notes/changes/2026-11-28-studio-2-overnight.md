---
date: 2026-11-28
type: change
area: Studio (separate repo, C:\Users\edede\refined umabot\Studio)
branch: master (Studio repo, local only; no remote)
commit: see Studio's docs/PROGRESS.md overnight report
files: Studio repo only (runner, obsidian, playbook, desktop, events, tests, tools, docs)
related: 2026-11-28-studio-windows-tests.md, 2026-11-27-studio-review.md
---
# Studio 2.0 overnight: 1.5.0 and UX0

Part of the [changes for 2026-11-28](2026-11-28.md). Back to [Changes](README.md).

The owner gave the go to work on Studio 2.0 through the night, after the
[first Windows test run](2026-11-28-studio-windows-tests.md). All of it happens in the Studio repo, not this one. The
running record is the overnight report at the top of Studio's `docs/PROGRESS.md`; this note only points there.

## What changed

- 1.5.0 slices, each done test-first with its own new test file and reviewed before commit:
  - AG03: graceful stop. The change is in `studio/runner.py`, the fake Claude simulates it, and the tests are in
    `tests/test_graceful_stop.py`.
  - L13: vault safety. Vault writes are guarded, atomic and backed up.
  - Z02: recorded stream fixtures. `tools/record_fixture.py` copies a real mission's stream, scrubs it and saves it
    as a test fixture.
  - L13 also covers the Playbook: when a vault is connected, its pages go through the same guarded writer
    (`studio/playbook.py`). Its tests are in `tests/test_vault_safety.py`.
- UX0 slices:
  - The window shell: no white flash, dark title bar.
  - Accessibility foundations: contrast fixes in every theme (`tools/contrast_audit.py`), forced colours and
    reduced motion (`tests/test_a11y_foundations.py`).
  - Live regions and focus. Its tests are in `tests/test_a11y_semantics.py`.
- Recorded-stream replay tests are in `tests/test_recorded_streams.py`. Replaying them found two bugs in how Studio
  merges result events, now fixed with tests in `tests/test_result_merge.py`:
  - an empty echo after a 5-hour-limit error turned the mission back into a success;
  - the same echo also hid a turn or budget cap.
- AG03 has a decision record: ADR 011, graceful stop. Studio now asks Claude to stop through its streaming input
  instead of killing the process. A one-turn probe of the real Claude Code on Haiku shows this works on Windows:
  the interrupt is answered at once, the result is `error_during_execution`, and the process exits.
- Background specialists that send a "completed" task_notification now count as having reported back. The
  recorded-stream test expectations that encoded the old behaviour (`tests/test_recorded_streams.py`) were updated
  with that fix.
- L13's review found 10 issues in the guarded writer and `playbook._prepend`, all fixed. A second review found 8
  smaller ones, so under the owner's rule (two failed reviews on Sonnet) the rest of the work moved to Opus. The
  tests are in `tests/test_vault_safety.py`.
- Committed in the Studio repo: the parser fixes (`ed75ea1`), the Z02 fixtures (`fdcc5ad`) and L13 vault safety
  (`3ac9f75`, after three reviews). A polish round is fixing L13's low-severity items and its deny rules before
  they are wired into missions. The fake Claude (`tests/fake_claude.py`) is getting the extra modes the AG03 fixes
  need.
- AG03 fixes:
  - Studio's exit paths (`studio/desktop.py`, `studio/__main__.py`) now stop every session through `stop_all`, so
    no Claude process outlives Studio.
  - `studio/runner.py` gets the stop, prompt-write and deadlock fixes. ADR 011 now records the live probe of
    the real CLI. A second review is running.
- L13 polish committed (`f9d1f6d`). UX0 accessibility foundations committed (`cfc756a`). Studio's PROGRESS report now
  lists them and what the owner should look at (theme colour shifts, title bar, High Contrast, reduced motion).
- AG03 round 3:
  - While Studio is closing, nothing new may start (`studio/backlog.py`, `studio/contest.py`, `studio/desktop.py`).
  - Only background specialists count as pending work.
  - Interrupts sent between turns end the session gracefully.
  - The ADR is corrected, and `tests/test_graceful_stop.py` now has 33 tests.
- Paused at the owner's request. Work resumes at 1:41 AM with usage cuts:
  - Sonnet builds; Opus is kept for one review of each safety-critical slice.
  - Subagent reports stay short.
  - The full suite runs once per version.
  - A hand-off brief is in the shared side-session notes, as `studio-overnight-handoff.md`.
- The full Studio suite passed on Windows: 352 tests in 7.5 min, up from 77 at the start of the night.
- Design tokens committed (`69cb66b`, tests in `tests/test_design_tokens.py`). The computed styles came out
  identical on 45 page×theme snapshots. Cascade layers are being applied next.
- In the AG03 round-3 verification, closing Studio marked running missions "stopped", which lost auto-resume.
  Round 4 in `studio/runner.py` restores "interrupted" and auto-resume for them.
- Next UX0 item: design tokens and cascade layers. `tools/gen_tokens.py` writes `tokens.css`, and
  `tools/token_lint.py` counts the remaining raw values., a refactor checked by comparing computed styles before and after.
- L13 polish:
  - Deny-rule escaping, `Edit` rules only, and coverage of new top-level vault entries.
  - "New playbook page" can no longer overwrite an existing page; this touches `studio/server.py` and
    `studio/web/project.js`.
  - Temp-file sweeps and UTC snapshot names.
- The Opus redo of the colour slice keeps the original theme colours in the source and adds ink tokens for text on
  tinted pills. The audit shows 0 failures with no thresholds changed.
- Opus is now fixing the rest of L13 in `studio/obsidian.py` and `studio/playbook.py`: BOM, line endings, byte-exact
  migration, backups, and taking over a Playbook page. It also adds deny rules so missions can't edit the vault
  outside `Studio/`.
- The colour slice moved to Opus too, with a design that keeps each theme's own colours: the text inside tinted
  pills gets its own guarded "ink" token. Studio's `docs/PROGRESS.md` overnight report is up to date.
- The AG03 review found 3 issues, now being fixed:
  - Claude could outlive Studio on one exit path.
  - Sessions that keep working after their first result couldn't be asked to stop.
  - A failed prompt write could leave a mission waiting forever.

  It also flagged a possible stdin/stdout deadlock to guard against. L13's round-3 fixes continue in
  `studio/obsidian.py` and `tests/test_vault_safety.py`.

## Why

- Studio's handoff (`CLAUDE.md`) names 1.5.0 and UX0 as the next work, and the owner approved starting it tonight.

## Checked

- Tests: the full Studio suite runs on Windows before each version is called done (see PROGRESS).
- Live: `Install Studio.bat` only runs when no mission is active.

## Related notes

- [Studio's tests, first run on Windows](2026-11-28-studio-windows-tests.md)
- [Studio review](2026-11-27-studio-review.md)
- [Home](../../../Home.md)

- Next: [Studio 2.0 usage budget, code map, phone and theme import dropped](2026-11-30-studio-usage-budget.md) (2026-11-30).
