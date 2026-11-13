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
     Light fonts (white text on a colour; added 2026-11-13 for the facility read's latency): `failure` (the "N%" in the
     blue or orange failure bubble), `banner_word` (the training banner's facility name, one glyph per word) and
     `banner_level` (its level digit). They are cut and read on `light_text`: 255 minus each pixel's darkest channel,
     scaled so the median (the background) is 255, so the bubble's or banner's colour drops out and one set of glyphs
     serves every colour. Same rules as above (accept 0.90, margin, max_diff, one blob per char), plus a residual
     check: the most ink in an accepted glyph's box off its mask must stay under `residual` (the most on dev + 20).
     Without it, a digit blended at 50 % over another one still read as the original in 18 of 1,229 grid cases on the
     failure font (residual ≥ 128 there, ≤ 80 on every true dev glyph). The banner must split into "<word> Lvl <n>".
  4. **Who decides a number**:
     - Training gains: glyphs, cross-checked by one OCR line holding every glyph-read gain side by side. Clean OCR that
       agrees → the value; clean OCR that disagrees → Unsure; OCR not clean (score < 0.9 or not one "+N" per gain) → the
       glyph value (OCR stumbling on these digits is the round-1 failure; on dev, a 70 px OCR box read "+7" as a clean
       "+77"); glyphs unsure → Unsure whatever OCR says. A stat gain off its column's centre (a lost digit) is Unsure.
     - Turn numbers (stats, caps, skill points, performance points): glyphs; OCR reads only the ones the glyphs refuse
       (a char not cut yet, e.g. an 8 in a cap; a glyph cut by its box). OCR is the fallback here, not a second vote:
       reading all 16 boxes costs ~400 ms, and OCR had no wrong and no unsure read on these boxes on the 96 dev frames.
     - Failure %, the banner: glyphs, OCR only for what they refuse (as for turn numbers): a char dev has not shown
       yet (failure digits 5, 7, 9; level digits are all cut), a sparkle over the bubble, a bubble caught bouncing.
     - Date, goal, mood, turns left, concert countdown: OCR, strict parse, score ≥ 0.9.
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
  - Second latency pass (2026-11-13, 06:12-07:50): the banner and the failure % by glyphs (above), and the screen
    classifier's full-view dialog anchors (carat_icon, close_button, cancel_button: ~35 ms each, ~100 ms of the
    126 ms classify p50) searched coarse-to-fine by `TemplateLibrary.find_fast` (match/templates.py): block-averaged
    template over the block-averaged game view (factor 3 for carat_icon, 4 for the buttons), every coarse position
    scoring ≥ `accept` checked at full resolution, the best fine score against the usual threshold. `accept` sits
    below the coarse score of every position scoring ≥ 0.55 at full resolution (carat_icon: ≥ 0.45) on all dev frames
    and fixtures, and ≥ 0.3 below every true match's. Same matches as `find` (found/not found, box within 1 px,
    score within 0.01) on all 904 dev frames and 80 fixtures, on pastes at every phase at both ends of the game view,
    half outside it, dimmed and faded (test_templates.py). `find` and `find_all` stay exact: the carat guard runs
    the exact search before every click; only the classifier uses `find_fast`. carat_icon has 2 true matches in all
    that data (both fixtures of one dialog), so its evidence is mostly synthetic; a miss there makes the classifier
    say popup/dialog and the guard's exact search refuses the next click. Not adopted: an exact float64 DFT shared by
    the three anchors (4x slower than matchTemplate), merging candidate boxes and OpenCV thread counts (no gain).
    The machine was busy through all of it (the game running for the golden-c recording, CPU ~60 %), so absolute
    times are 1.3-1.8x the quiet ones above; interleaved runs on the same frames give the change itself:

    | | Before | After | Target |
    |---|---|---|---|
    | `bench-perception --split dev`, 2 runs: classify p50 / p95 | 187 / 285, 175 / 290 ms | 59 / 81, 60 / 83 ms | p95 ≤ 50 |
    | same: facility read p50 / p95 | 186 / 423, 176 / 452 ms | 137 / 276, 138 / 270 ms | p95 ≤ 200 |
    | same: turn read p50 / p95 (code unchanged) | 299 / 512, 248 / 502 ms | 323 / 409, 319 / 422 ms | p95 ≤ 300 |
    | interleaved, classify (226 dev frames) | 165 / 246, 237 / 287 ms | 41 / 67, 63 / 84 ms | |
    | interleaved, facility read (238 frames) | 207 / 315 ms | 133 / 242 ms | |
    | interleaved, turn read (96 frames) | 323 / 402 ms | 324 / 419 ms, same reads | |
    | Screens (702 non-transition dev frames) | 702 / 702 | 702 / 702 | |
    | Training, every field (211 settled) | 210 exact, 1 unsure (894639 failure) | 211 exact | |
    | Recognition runs per facility read | 3 | 1 (the gains line), +1 per refused glyph read | |

    Glyphs on dev: banner 211/211, failure 209/211 (a sparkle over "2%", a bubble caught 3 px low: both read by the
    OCR fallback), 0 wrong; held out (cut from dev-a, read on golden-b): banner 40 exact / 73 unsure, failure 85 / 28,
    0 wrong (the refusals are level and failure digits dev-a never showed).
- Consequences: No new dependency. The glyph fonts refuse what they have not seen (a char or a sub-pixel placement not in
  dev yet), so a new career can raise refusals until `tools/cut_glyphs.py` is re-run on its dev frames; for turn numbers
  the refusal costs an OCR read, for gains an Unsure. The fonts must be re-cut if the game's UI or the reference frame
  changes. Remaining latency: a facility read is one recognition run (the gains line, ~30-45 ms), glyphs ~15 ms, bond
  bars and hint templates ~25 ms; a turn read is the date, goal and three short text boxes (~180 ms) plus ~25 ms of
  glyphs; classify is ~20 ms of coarse-to-fine anchors plus ~25 small template searches at 0.3-1 ms each (plus ~3 ms for
  choices_title). Re-cut the fonts after each golden round (failure digits 5, 7, 9 are not cut yet).
