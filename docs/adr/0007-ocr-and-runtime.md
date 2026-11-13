# ADR 0007: OCR engine and inference runtime

- Status: proposed
- Context: Prompt §6 names PaddleOCR (ONNX) plus a digit model; prompt §2 names ONNX Runtime with the OpenVINO execution
  provider. Facts (2026-11-12): RapidOCR 3.10 already runs PaddleOCR's models in ONNX Runtime; recognition-only reads take
  ~40 ms on this laptop, detection + recognition ~6–7 s for a panel. `onnxruntime-openvino` (1.24.1) replaces the
  `onnxruntime` package (1.31.1); they can't be installed side by side.
- Decision: RapidOCR on ONNX Runtime's CPU provider. Numbers and short labels use recognition only on fixed regions;
  multi-line panels use detection only when needed, and slow reads are profiled in M2. Each field has a validator (range,
  monotonic within a turn, cross-checks such as gains vs preview). OpenVINO is benchmarked in a separate virtualenv in M2
  and adopted only if it is faster on this laptop and RapidOCR works with it. A digit-specialised model is added only
  if field accuracy misses the ≥ 99 % target.
- Consequences: No new heavy dependency now; bot RAM stays well under the 1.5 GB budget (to be measured).
