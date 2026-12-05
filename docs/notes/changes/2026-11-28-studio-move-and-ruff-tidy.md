---
type: change
date: 2026-11-28
status: done
---

# Studio moved to a real git repo; ruff tidy on the overnight safety tests

## What changed

- **Studio (outside this repo):** the sandbox's `Studio-repo.zip` (13 commits, handoff `CLAUDE.md`, both master
  prompts) was unpacked into `C:\Users\edede\refined umabot\Studio`. The old non-git copy is kept as
  `refined umabot\Studio.old-2026-11-28` (it held nothing the new repo lacks). The Windows test run happens in its own
  Claude session in that folder.
- **This repo, format only:** `ruff format` on `tests/cli/test_live_lock_all_commands.py`,
  `tests/device/steam/test_pause_drops_pending_tap.py`, `tests/device/steam/test_plugin_tap_no_double.py`; import
  block fixed in `umabot/supervisor/instance.py`; one over-long comment line shortened in
  `tests/test_screen_ambiguity_unknown.py`. No logic touched; the Stop hook's ruff gate asked for it.

## Why

The owner is moving Studio off the Linux sandbox. The ruff gate blocked the session end on files left by the
overnight safety work.

## How it was checked

- Studio: `git status` clean, `git fsck` passes, head `c8b61fa`.
- Ruff check and format check pass on the five files. Their tests: 28 pass, 10 fail. The 10 are the deliberately red
  regression tests of the in-progress [overnight safety fixes](2026-11-26-overnight-safety-fixes.md) (fixes not built
  yet), not caused by formatting.

## Related

- [Studio review](2026-11-27-studio-review.md)
- [Vault hook skips Studio](2026-11-28-vault-hook-skips-studio.md)
