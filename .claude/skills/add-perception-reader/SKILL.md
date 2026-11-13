---
name: add-perception-reader
description: Procedure for teaching UmaBot to see something new — a screen, UI element, popup, field or scenario overlay. Use when perception misreads, when adding a scenario or screen, or when a reader is below its accuracy target.
---

# Add or fix a perception reader

Every new thing the bot reads is backed by labeled data, a typed reader, golden tests and a measured accuracy. No permanent hardcoded coordinates.

## 1. Define the target
- Name the screen/element and its typed output (pydantic model in `umabot/core/`). Example: `UnityRaceSelect -> list[UnityOpponent(name, rank, power)]`.
- Write the acceptance metric first: screen class ≥ 99.5%, numeric OCR ≥ 99% exact, text ≥ 98% fuzzy-match.

## 2. Collect frames
- `umabot capture --screen <name> --count 30` (add the command if missing). Cover ≥ 3 trainees, different backgrounds, and edge states (popup over it, mid-animation).
- If you can't capture live, STOP and ask the user for frames, giving the exact command to run. Never synthesize frames and present them as real.
- Frames go to `datasets/raw/<screen>/<date>/` (gitignored; tracked by a manifest with SHA-256).

## 3. Label
- Boxes/labels in Label Studio; export to `datasets/labeled/`. New classes are appended to `tools/label_config.xml` — never renumber classes.
- Hold out ≥ 20% as golden frames in `tests/golden/<screen>/` with expected outputs in `expected.json`.

## 4. Implement
- Use the cheapest primitive that meets the metric: color/region check → template/feature match → classifier → YOLO detection → OCR. Combine them (detect region → OCR inside it).
- All coordinates normalized to the calibrated game viewport.
- Every field gets a validator (range, type, cross-field consistency). Low confidence returns `Uncertain[T]`, never a guess.
- Reader lives in `umabot/perception/readers/<screen>.py`; register the screen in the screen classifier and the navigation graph.

## 5. Test
- Unit tests for parsing/validation; a golden test over every frame in `tests/golden/<screen>/` reporting per-field accuracy.
- Fault cases (occluded, dimmed by popup, mid-animation) must return `Uncertain`, not a wrong value.
- `uv run pytest tests/golden -k <screen>` must meet the metric. Paste the accuracy table in the commit message.

## 6. Wire up
- Navigation edge(s) with expected destination; an interrupt handler if it's a popup.
- Log confidence; low-confidence frames go to the active-learning queue automatically.

## Done when
Metric met on the golden set, no regression in other golden suites, screen reachable in the nav graph, `docs/PROGRESS.md` updated. If a detector/classifier was retrained, follow `train-export-model`.
