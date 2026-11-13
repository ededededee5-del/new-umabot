---
name: milestone-gate
description: Final quality gate before marking any UmaBot milestone (M0–M10) or large change done. Runs lint, types, tests, golden perception suites, replay and career benchmarks, and checks the milestone's exit criteria from docs/MASTER_PROMPT.md. Use before saying "done", committing a milestone, or opening a PR.
---

# Milestone gate

Never report a milestone as done unless every applicable check passes. Report real measured numbers; never estimate or round up.

## Checks (in order; stop at the first failure, fix it, restart)
1. `uv run ruff check . && uv run ruff format --check .`
2. `uv run mypy --strict umabot`
3. `uv run pytest -q` (unit + property tests). Coverage ≥ 85% on `umabot/policy/` and `umabot/perception/readers/`.
4. `uv run pytest tests/golden -q` → per-screen accuracy table vs. targets in MASTER_PROMPT §1.
5. `uv run pytest tests/replay -q`, including fault-injection cases.
6. `uv run umabot bench career --set default` → mean/std final rating vs. previous milestone (no regression > 1%).
7. `uv run umabot bench latency` → per-turn decision p95 ≤ 1.5 s on the target laptop.
8. Milestone exit criteria from MASTER_PROMPT §16. Live soak tests need the real game: ask the user to run `umabot soak --hours <n>` and wait for their report. Never claim a soak you didn't see.
9. Docs: `docs/PROGRESS.md` updated, ADRs written for decisions made, `docs/incidents.md` updated for bugs fixed.
10. Run the `code-review` plugin on the milestone diff; resolve or explicitly defer every finding.

If a command doesn't exist yet (early milestones), say so and mark the check N/A — don't fake it.

## Report format
```
Milestone Mx — PASS | FAIL
lint/types/tests: ✓/✗  (coverage: policy __%, readers __%)
golden: screens __% | stats OCR __% | events __%
career bench: rating __ ± __ (prev __)
latency p95: __ s
exit criteria: <each criterion: met / not met>
known gaps: …
next step: …
```
