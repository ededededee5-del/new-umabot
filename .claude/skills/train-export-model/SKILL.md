---
name: train-export-model
description: Train, export and ship a vision model (YOLO detector, screen/button classifier, digit OCR) for UmaBot, optimized for an Intel Iris Xe laptop via ONNX Runtime + OpenVINO. Use when labels changed, a class was added, or accuracy/speed regressed.
---

# Train → export → benchmark → ship

## Constraints
- Runtime: ONNX Runtime with the OpenVINO execution provider on Intel Iris Xe; CPU provider as fallback. No CUDA at runtime.
- Size: nano-class models (YOLO11n / YOLOv8n), input ≤ 640 px. All models together ≤ 600 MB RAM.
- Training may run on Colab or a cloud GPU; inference is always benchmarked on the target laptop.

## Steps
1. **Dataset check** — `uv run python tools/dataset_stats.py`: class counts (≥ 50 instances per class), no leakage between train/val/golden (hash-check frames). Fix imbalance before training.
2. **Train** — config in `tools/train/<model>.yaml`: pinned seed; augment brightness/contrast, slight scale, JPEG noise; NO horizontal flips (UI isn't symmetric). Log to `runs/<model>/<timestamp>/`.
3. **Export** — ONNX with pinned opset and static input shape, optionally OpenVINO IR. Check ONNX vs. PyTorch outputs match within tolerance on 20 frames.
4. **Quantize (optional)** — INT8 via NNCF/OpenVINO, calibrated on 200 real frames; keep only if accuracy drops < 1 point.
5. **Benchmark on the laptop** — `uv run umabot bench model --name <model>` → p50/p95 latency, RAM, golden accuracy. Targets: detector p95 ≤ 60 ms, classifier p95 ≤ 10 ms. If you can't run on the laptop, ask the user to run it and paste the output.
6. **Gate** — ship only if golden accuracy ≥ current model AND p95 latency ≤ current × 1.1. Otherwise keep the old model and report why.
7. **Ship** — write `models/<model>/<version>/` with `model.onnx`, `classes.json`, `metrics.json`; record SHA-256 in `models/manifest.json`; bump the version in config. Never overwrite an old version.

## Report
Before/after table: mAP50-95 (or accuracy), per-class golden accuracy, p50/p95 latency, RAM, model size.
