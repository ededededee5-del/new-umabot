# ADR 0006: Perception approach

- Status: proposed
- Context: Prompt §6 describes a screen classifier and a YOLO element detector. Umaplay, the only blueprint with YOLO,
  needed it for many resolutions and devices; its models overfit (~300 frames, same-session validation). Umabot sees one
  resolution, and the first build's templates scored 0.93–0.95 across windowed and full-screen frames.
- Decision:
  - **v1**: the game viewport is found and mapped to the 1920×1080 reference frame. Screens are identified by ordered
    rules over positive anchors (templates in fixed search regions), with a confidence per rule; an unknown screen is a
    class. Buttons, bond colours, mood, energy, greyed state: templates + colour features. Text and numbers: OCR on fixed
    regions with field validators (ADR 0007). Every reader returns a value with a confidence or "unsure".
  - **Detector**: a YOLO11n (≤ 640 px, ONNX) is trained only for objects whose position or count varies where templates
    prove weak (support cards and hint badges on training tiles, event-choice rows), and only after the data pipeline
    has ≥ 2,000 labelled frames with a held-out set from different sessions and trainees. A screen-classifier CNN is added
    only if rule-based identification misses the prompt §1 target (≥ 99.5 %) on the golden set.
  - Accuracy targets (prompt §1) are measured on the golden-screenshot set from M2 on, whatever the method.
- Consequences: No labelling needed to start; the data pipeline (auto-capture, low-confidence queue, Label Studio export)
  is still built in M2 so a detector can be trained when the numbers say so.
