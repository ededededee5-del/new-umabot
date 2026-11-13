# ADR 0007: OCR engine and inference runtime

- Status: accepted (M2 Task 10, 2026-11-13; measurements below)
- Context: Prompt §6 names PaddleOCR (ONNX) plus a digit model; prompt §2 names ONNX Runtime with the OpenVINO execution
  provider. Facts (2026-11-12): RapidOCR 3.10 already runs PaddleOCR's models in ONNX Runtime; recognition-only reads take
  ~40 ms on this laptop, detection + recognition ~6–7 s for a panel. `onnxruntime-openvino` (1.24.1) replaces the
  `onnxruntime` package (1.31.1); they can't be installed side by side. Golden round 1 (r-m2-golden.md, 2026-11-13): no
  wrong number, but 5 of 114 settled golden-b training frames were refused because RapidOCR could not read an orange
  outlined "+N" gain cleanly, and the readers were slow (p95: turn read 855 ms, facility read 276 ms; targets 300 and
  200 ms). A turn read made ~25 single OCR calls, a facility read ~10–15. One recognition run costs ~26 ms per 48×320
  line on this laptop (i5-1334U, quiet), batched or not: the model time grows with the number of lines.
- Decision:
  1. **Runtime**: RapidOCR (PP-OCRv6 small recogniser) on ONNX Runtime's CPU provider. OpenVINO was measured (below)
     and is not adopted: slower on this laptop, on the CPU and on the Iris Xe GPU.
  2. **Batched OCR**: `Ocr.read_texts` / `read_texts_scored` / `read_lines_scored` read many single-line crops with
     one `RapidOCR.recognize_txt` call per padded width. RapidOCR pads every line to at least 48×320 and a batch to its
     widest line, so narrow lines share one call and a wider line (the date, the goal, the training banner) gets its
     own: every line is padded exactly as when read alone, and a batch gives the same strings and scores as single
     reads (`test_batch_matches_single`; a narrow line batched with a wide one moved its score 0.95 → 0.996). Each reader
     makes one batch.
  3. **Digit glyphs** (the digit-specialised step, justified by round 1): numbers drawn in a fixed game font are read by
     masked template matching on glyphs cut from dev frames (`ocr/glyphs.py`, `ocr/glyph_build.py`,
     `tools/cut_glyphs.py`, `assets/glyphs/<font>/`, every variant listing its source frames; golden frames are
     refused). Fonts: `gain` and `gain_small` (the training screen's "+N", a '+' then digits on a fixed pitch) and
     `turn_stat`, `turn_cap`, `turn_sp`, `turn_perf` (dark digits on the turn screen's white panels, one ink blob per
     char). A glyph is taken only when its score (OpenCV's masked TM_CCOEFF_NORMED) is ≥ 0.90, it leads the runner-up
     char by the font's margin (0.095–0.12: the smallest dev lead minus 0.03), and its mean pixel difference is
     ≤ max_diff (2× the largest on dev, at least 12: the score alone is blind to a glyph faded or tinted as a whole). A
     "+N" ends at a slot whose best score is below `absent` (highest empty-slot score on dev + 0.05); a solid blob must
     be one glyph's size (two glyphs merged in one blob are Unsure). Anything else is Unsure.
  4. **Who decides a number**:
     - Training gains: glyphs, cross-checked by one OCR line holding every glyph-read gain side by side. Clean OCR that
       agrees → the value; clean OCR that disagrees → Unsure; OCR not clean (score < 0.9 or not one "+N" per gain) → the
       glyph value (OCR stumbling on these digits is the round-1 failure; on dev, a 70 px OCR box read "+7" as a clean
       "+77"); glyphs unsure → Unsure whatever OCR says. A stat gain off its column's centre (a lost digit) is Unsure.
     - Turn numbers (stats, caps, skill points, performance points): glyphs; OCR reads only the ones the glyphs refuse
       (a char not cut yet, e.g. an 8 in a cap; a glyph cut by its box). OCR is the fallback here, not a second vote:
       reading all 16 boxes costs ~400 ms, and OCR had no wrong and no unsure read on these boxes on the 96 dev frames.
     - Failure %, the banner, date, goal, mood, turns left, concert countdown: OCR, strict parse, score ≥ 0.9.
- Measurements (this laptop, 2026-11-13):
  - OpenVINO, in throwaway virtualenvs under `%TEMP%` (never the project venv), the same PP-OCRv6 recogniser on 210 real
    RapidOCR inputs (the 21 turn boxes of 10 dev frames), interleaved rounds on a quiet machine. Every backend gave the
    same argmax as the project's CPU provider on 210/210 lines. On Windows the OpenVINO EP needs the `openvino` package
    (2025.4.1) and `add_openvino_libs_to_path()`; without them it silently falls back to the CPU provider (the first
    measurement did, and was discarded).

    | Backend | ms per line, p50 (3 rounds) | 21-line turn frame, ms |
    |---|---|---|
    | onnxruntime 1.31.1, CPU provider (project) | 27.3 / 26.4 / 27.6 | 678 / 604 / 660 |
    | onnxruntime-openvino 1.24.1, OpenVINO EP, CPU | 30.1 / 30.9 / 31.1 | 691 / 696 / 708 |
    | onnxruntime-openvino 1.24.1, OpenVINO EP, GPU (Iris Xe) | 69.0 / 60.2 / 55.4 | 1674 / 1319 / 1171 |
    | openvino 2026.4 runtime (RapidOCR's `openvino` engine), CPU | 32.0 / 32.2 / 34.1 | 760 / 742 / 785 |
    | openvino 2026.4 runtime, GPU (Iris Xe) | 55.6 / 55.6 / 54.4 | 1113 / 1108 / 1088 |

    RapidOCR 3.10's onnxruntime engine never picks the OpenVINO EP itself (its provider list is CPU, CUDA, DirectML,
    CANN, CoreML), so adopting it would also mean wiring our own session. The GPU compiles each new line width (first
    warm-up 46 s). Threads: ONNX Runtime's default (all cores) beat 1, 2, 4, 6 and 8 intra-op threads.
  - Batched vs single OCR (`tools/bench_ocr.py --frames 20 --repeat 2`, the 21 turn boxes of 20 dev frames): one
    `read_scored` per box p50 792 / p95 852 ms per frame, one batch p50 765 / p95 810 ms, same strings; one 48×320 line
    31 ms. Batching saves the per-call overhead only: the readers got fast by reading fewer boxes with OCR (glyphs).
  - Glyphs on dev (in-sample, the frames they were cut from): every labelled gain (663 stat, 231 performance) and turn
    number (480 per font, 96 skill points) read exactly; true scores ≥ 0.95, smallest lead 0.125–0.278 by font. Held
    out (cut from dev-a only, read on golden-b): stat gains 359/359 exact; performance gains 109 exact, 24 unsure, 0
    wrong; turn numbers 0 wrong (stat 225 exact / 10 unsure, cap 201 / 34, skill points 47 / 0, performance 196 / 39;
    unsure turn numbers fall back to OCR). Swapping one digit of a gain for another (any variant, ±1 px, 50–100 %
    opaque) never read as the original value (exhaustive grid, slow test); a 50 % blend scored 0.85–0.88 as the
    original with a 0.12–0.16 lead, which is why accept stays at 0.90.
  - `umabot bench-perception --split dev` (904 frames), before (ec11964) and after (this change), back to back:

    | | Before | After | Target |
    |---|---|---|---|
    | Turn reader, every field (96 frames) | 89 exact, 7 unsure, 0 wrong | 96 exact, 0 unsure, 0 wrong | ≥ 99 % |
    | Training gains, each g_* field (212 settled) | 198 exact, 14 unsure, 0 wrong | 206 exact, 6 unsure, 0 wrong | ≥ 99 % |
    | Gains refused for a gain read | 8 frames | 0 | |
    | Training failure % | 1 refusal ('0%：' at 0.80) | the same frame | ≥ 99 % |
    | Mid-animation frames read | 0 of 27 | 0 of 27 | 0 |
    | Turn read, p50 / p95 | 822 / 910 ms | 194 / 270 ms | p95 ≤ 300 |
    | Facility read, p50 / p95 | 217 / 293 ms | 146 / 251 ms | p95 ≤ 200 |

    The turn reader's 7 refusals before were the summer-camp infirmary (fixed by e087de6, not here); the 6 training
    refusals left are 4 card-hint disagreements, 1 empty banner (72ad1e) and the failure read above: none is a gain.
    Bonds (16 wrong, the MAX plate) are another change's. Latency varies run to run on this laptop: three passes of
    the facility reader over the same 239 frames gave p95 253 ms over all runs but 174 ms over each frame's fastest
    run (slowest frame 216 ms), so the facility p95 above is mostly scheduling jitter, and is still a miss as measured.
- Consequences: No new dependency. The glyph fonts refuse what they have not seen (a char or a sub-pixel placement not in
  dev yet), so a new career can raise refusals until `tools/cut_glyphs.py` is re-run on its dev frames; for turn numbers
  the refusal costs an OCR read, for gains an Unsure. The fonts must be re-cut if the game's UI or the reference frame
  changes. Remaining latency: a facility read is ~3 recognition runs (banner, failure %, the gains line; ~90 ms), glyphs
  ~15 ms, bond bars ~15 ms; a turn read is the date, goal and three short text boxes (~180 ms) plus ~25 ms of glyphs.
  Next steps if the targets must hold on golden with margin: a glyph font for the failure % and the banner's level digit
  (two fewer recognition runs per facility read), and re-cutting the fonts after each golden round.
