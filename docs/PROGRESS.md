# Progress

Milestones from [the restart design](superpowers/specs/2026-11-12-restart-design.md) §5. First build: tag `pre-restart`.

## M0: Research, ADRs, skeleton

- [x] Owner's answers recorded ([MASTER_PROMPT.md](MASTER_PROMPT.md)): Steam only, restart, never carats, desktop app UI
- [x] Blueprints studied ([research/blueprints/](research/blueprints/)), compared in [blueprint_analysis.md](blueprint_analysis.md)
- [x] ADRs 0001–0012 written ([adr/](adr/))
- [x] Restart design written
- [x] Design and ADRs approved by the owner (2026-11-12, "Approve, start M0")
- [x] `restart` branch with the prompt's §5 layout, uv + ruff + mypy + pytest + pre-commit, `tools/check` green
- [x] YAML config (`config/umabot.yaml`), JSON run logs, `umabot` CLI
- [ ] CI: private GitHub repository (needs the owner's OK)

## M1: Device, capture, calibration

- [x] Normalised geometry, viewport detection, `calibrate` (live: game 0,0 1920x1080)
- [x] Device port + fake device; Steam window, WGC capture with PrintWindow fallback (live: 27–29.5 fps, p95 ≤ 63 ms)
- [x] SendInput mouse with failsafe, focus, covered-point and owner-activity checks; F8/F9 hotkeys
- [x] Templates, OCR, carat guard (taps and confirms), Actor (live tap landed)
- [x] `bench-capture`, `tap`, `capture` commands; RAM 122 MB
- [x] AnchoredTouch spike: rejected ([r-m1-report.md](milestones/r-m1-report.md))
- [x] Final whole-branch review (fresh reviewer; 4 Important + 1 re-graded fixed, minors deferred)

## M2–M10
- [ ] not started
