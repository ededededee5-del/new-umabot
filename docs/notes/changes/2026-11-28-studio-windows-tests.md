---
date: 2026-11-28
type: change
area: Studio (separate repo, C:\Users\edede\refined umabot\Studio)
branch: master (Studio repo, local only)
commit: 953b42d, d7798ce, 83c5142 (Studio repo)
files: studio/gitops.py, tests/test_studio.py, tests/fake_claude.py (all in the Studio repo)
related: 2026-11-27-studio-review.md, 2026-11-28-vault-hook-skips-studio.md
---
# Studio's test suite, first run on Windows

Part of the [changes for 2026-11-28](2026-11-28.md). Back to [Changes](README.md).

Studio's 76 tests had only ever run on Linux (the cloud sandbox that built it). This is the first Windows run, in
the Studio repo itself (not this one).

## What changed

- First run: 74 passed, 2 failed.
- `studio/gitops.py`: `is_repo` no longer counts a folder that sits below an empty git repo it isn't the top of.
  On this PC `C:\Users\edede` is a stray empty repo, so every plain folder under the profile was treated as an
  "isolated" git project with full autonomy; its missions would fail at "this repo has no commits", and write
  audits would scan the whole profile. A subfolder of a repo with commits still counts, and an empty repo that is
  the folder itself still counts, so its "make a first commit" hint still shows.
- New regression test `test_plain_folder_inside_a_stray_empty_repo_is_not_a_git_project` (failed before the fix).
- `tests/fake_claude.py` (the test stand-in for the CLI) now writes UTF-8 like real Claude Code. On Windows a piped
  Python wrote cp1252 and crashed on the check mark in `mcp list`, which broke the MCP parsing test.

- `ruff.toml` in Studio excludes every file, so this repo's editor hook (ruff format + fix on edited .py) no
  longer rewrites Studio code (it had reformatted 1,700 lines of Studio's test file; reverted).
- Studio's `docs/PROGRESS.md` now opens with an overnight report the owner reads in the morning; Studio 2.0 work
  (1.5.0 then UX0) continues overnight on the owner's go, all local commits. Studio has no git remote, so nothing
  is pushed (noted in PROGRESS; no remote created).
- A hand-over note went to the shared side-session notes folder.

## Why

- The Studio handoff says to run the suite on Windows first and fix real Windows bugs, never loosen tests.

## Checked

- Tests: first run 74/76; after the fixes 77/77 (275 s). Independent review of the diff: no findings.
- Live: not installed (`Install Studio.bat` only on the owner's go).

## Related notes

- [Studio review](2026-11-27-studio-review.md)
- [Vault hook skips Studio](2026-11-28-vault-hook-skips-studio.md)
- Next: [Studio 2.0 overnight](2026-11-28-studio-2-overnight.md)
- [Home](../../../Home.md)
