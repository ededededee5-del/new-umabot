# Speed and rank roadmap (from the old UmaBot fix prompt, adapted to this bot)

Source: the owner's `UMABOT_FIX_PROMPT.md` and `gc3_prototype.diff` (2026-11-21), written for the old UmaBot
(`uma_ref/own/umabot`). The owner's ruling, 2026-11-21: "add whatever would be useful including the speed tips. Make
those the standard" ([decision log](../../notes/decisions.md)). The working rules are in [CLAUDE.md](../../../CLAUDE.md)
(Speed and rank standards); this page is the work list. It comes after the M7 dailies
([plan](../plans/2026-11-21-m7-dailies.md)).

Where the bot stands (soak 2026-11-21, [note](../../notes/soak-2026-11-21.md)): five careers, about **2 h each**, ranks
S 14,566 to S+ 17,092, no failed goal race. Targets: **≤ 60 min a career** first, then ≤ 45; rank **median ≥ SS
(17,500)**, then SS+ (19,200) on 30%.

## Already in this bot (no work)

- **GC3 Speed/Power readiness** before goal races: `umabot/policy/value/goal_ready.py`, the same need tables and Grand
  Concert weights as the prototype (2.0 / 2.0 / 20 / 1.05), ported 2026-11-16.
- **Cheap frame comparison**: stillness compares 64x36 grey thumbnails, cached per frame (`navigation/watch.py`).
- **Cheap detection first**: screen rules are templates, coarse-to-fine (`find_fast`); OCR only where a reader needs it.
- **Batched single-line OCR** (RapidOCR, ~40 ms a line); the old bot's Tesseract items (in-process Tesseract, psm 7,
  whitelists) don't apply.
- **Taps go through the input plugin** (no mouse travel, no focus wait): 5,019 of 5,019 taps on 11-21.
- **Built but switched off** (owner 2026-11-18: "leave them for now"); each needs one live check before it becomes the
  default (item S1): `career.packet_facilities` (read the other four facilities from packets instead of tapping them),
  `career.skip_empty_lessons`, `nav.reuse_obs_s` (reuse a settled read), `nav.still_s` 0.3.

## Speed (S): measure, then cut the biggest costs

| # | Item | How it fits here | Proof |
|---|---|---|---|
| S0 | **Timing table first.** Per-step phases (capture, classify, read, decide, input, settle, wait) and per screen kind, from the run log; a `umabot timing --run` report. Baseline from the 11-21 soak | **Built 2026-11-21** (branch `claude/go-speed-7a3afd`): `telemetry.timing` (off by default, like every new switch; the app: Settings > Bot > Measuring) writes `<run>/timing.jsonl` (one row per input: capture, classify, read, decide, guard, input, wait, other); `umabot timing --run` reports it, and falls back to `log.jsonl` input gaps for older runs. Same log and result with it on or off on the fixture replay (test). **Baseline still to run** on the owner's PC (the runs are there) | The table itself, before and after every speed change |
| S1 | **Turn on the built switches** one at a time (owner 2026-11-21: "One at a time"), one live career each, in this order: (1) `skip_empty_lessons`, (2) `still_s` 0.3, (3) `reuse_obs_s` 1.5, (4) packet recording on, then `packet_facilities` (it needs `packets.enabled` and `read_state`, both off). The order goes from the narrowest change to the widest: `packet_facilities` (the facility scan is the biggest per-turn cost: four taps and settles a turn), `skip_empty_lessons`, `reuse_obs_s` 1.5, `still_s` 0.3 | Built, tested offline, off | One supervised career each; the timing table; no new stop |
| S2 | **Reuse the settled frame**: the frame that passed stillness is the next step's input, no second capture | **Covered by `nav.reuse_obs_s`** (S1 switch 3): the decided-on observation is the input's. The two captures left before an input are safety checks (the screen hasn't moved; the carat guard's fresh frame): safety wins, they stay | Replay: the same screen and the same read on every step |
| S3 | **Fewer facility taps without packets**: skip a facility whose best possible score is under the best already read (a bound from the gain formula) | **Measured 2026-11-21, not worth building** (`tools/measure_scan_taps.py`, 30 + 30 simulated careers, live deck): today 297 / 281 selects a career (Maruzensky / Kitasan); a true upper bound saves 6 / 3; even a perfect scan order saves only 17 / 16 (~20 s). Wit is the most common pick and is already read last. The four selects go only with the packet facilities (S1) | Simulator and replay: 0 picks changed |
| S4 | **Shorter waits where animations are known short**, from S0's per-kind table (the 11-21 rank screen waited 18-70 s for confetti; fixed by `result` in `ANIMATED`) | Partly done | No mid-animation read in replay |
| S5 | **Quick taps on story text**: a short run of taps on confirmed event text, stopped the moment the screen kind changes | New | Replay; never across a dialog |
| S6 | **Game-side speed**: story Skip x2, Quick mode, race skip set at career start (input gate, nothing paid); lower graphics if frames settle faster | Partly (Skip/Quick are set per event) | Timing table |
| S7 | **Logging off the hot path**: anomaly frames and the run log written from a bounded background queue | Check cost in S0 first | Timing table |
| S8 | **Loop detection by pattern** (A⇄B cycles with no state change): back out once, then the stuck alert; works with `turn is None` | **Built 2026-11-22** (`umabot/supervisor/loopwatch.py`, always on): a 2-4 step cycle over 2+ screens, 3 times with no new turn and no commit, is backed out of once (recovery), then pauses. One screen repeating (event text, list scrolls) never counts; `umabot tour` opts out. Run `pytest -m replay` at home: the recorded sessions aren't on the laptop | Tests for the old 11-08 home⇄training and home⇄race-list loops |
| S9 | **Between-career path**: time launch, TP, deck, legacy, result screens and trim them | The 11-21 rank-screen wait was the biggest; check the rest in S0 | Timing table |

| S10 | **Faster settle polling**: `poll_s` 0.05 (now 0.1) with the steady rule, a cap per screen kind | Config + S0 | Replay: no mid-animation read |
| S11 | **Pick and train in one go**: when the turn's pick is already known from the read facility, tap Train without re-selecting the others; stop the facility scan early once no unread facility can win (S3) | The same measurement as S3: the re-select tap is already skipped when the pick is on screen; see S3 | Simulator and replay: 0 picks changed |
| S12 | **Skill shop time**: record purchases from the points drop, cap repeated Learn taps, stop scrolling at the list's end; visit only when it matters (hint trimming, before a hard goal race, the finale) | Check the shop's share in S0 first | Skill tests; SP left (R0) |
| S13 | **Read while waiting**: OCR regions that have gone still in a worker thread while the rest settles; nothing acts before the whole frame passes stillness; input stays on the one gate | New | Replay: same reads |
| S14 | **Template digits for numbers** (stats, energy, failure %, SP, turn) with OCR as the fallback under 0.6 confidence | Readers | 0 mismatches against OCR on the fixtures |
| S15 | **Parallel OCR** for independent regions of one frame (2-3 engines), inside the worker cap while the game runs | Check OCR's share in S0 first | Timing table; same reads |
| S16 | **Hachimi speed options**: test whether Hachimi Edge has UI animation-speed or frame-rate settings; write the ones that help into the runbook and warn at start if they're missing | **Researched 2026-11-22**: Hachimi Edge has `target_fps` and `ui_animation_scale` ([docs](https://hachimi.leadrdrk.com/docs/hachimi/config.html)); `umabot checkup` reports them and the runbook says how to try them, one at a time | Timing table |
| S17 | **Optional races as a time tie-break** (switch, off by default): within a tiny score margin prefer the option with fewer screens; never changes a pick the scores separate | Planner | Paired simulator run: rank unchanged |
| S18 | **Machine and Windows checklist** for the owner (plugged in, best-performance power plan, Game Mode, no heavy apps during runs; the bot raises its own priority and warns about the game's) | **Built 2026-11-22**: `umabot checkup` and the loop's start log read battery, Battery saver, power plan, Game Mode and the game's priority, read-only; it changes nothing (the runbook has the list). Raising the bot's own priority is left out: the game needs the CPU more | — |

Not carried over, with why:
- In-process Tesseract, psm 7, whitelists, `tessdata_fast`: this bot uses RapidOCR in-process already.
- `loop_delay`, the click-release pause, the light tap read: old engine; taps go through the plugin here (no mouse).
- Fast `match_name`: check the skill list's name matching in S0 before porting anything.
- `mss` → DXGI: capture is WGC here; measure in S0 before touching it.
- Hover to preview a facility: the plugin taps; a hover preview needs a live test first and only matters without packets.
- Perceptual-hash screen lookup and per-frame detect memo: the classifier is already template rules on a cached
  thumbnail; revisit only if S0 shows classify time.
- MuMu second instance: after the RAM upgrade, owner decision first.

## Rank (R): spend what's left, plan the Grand Concert

| # | Item | How it fits here | Proof |
|---|---|---|---|
| R0 | **Career summary line** with the rating split: stat score, unique level, skill score, **SP left**, and the training share per stat; "fell behind at turn N in stat X" against the stat checkpoints | **Built 2026-11-21**: `umabot career-report` and a loop line after each career (rating split, SP left as planned at the last skill visit, turn shares, first checkpoint short against playbook 3.3). Not split: unique level vs skill score (no reader for the unique level) | Shown on every career end |
| R1 | **Spend SP for rating**: value each purchase as rating per SP (`grade × aptitude`), ○→◎ counts the difference, negative skills removed first; the finale visit spends what's left. Target < 30 SP left | **Built 2026-11-21, off** (`kb.finish_leftovers`): the shop already buys by rating per SP; the leftover was the guide's skip list. Simulator: +59 +- 5 rating, P>=SS +1.5 pp, holdout +52 / +2.3 pp ([note](../../notes/sim-2026-11-21-r1-finish-leftovers.md)). Owner rules on the skip list | Simulator with real skill buying; live SP left |
| R2 | **`failure_cutoff` 10** (Grand Concert has 7): +2 pts completion in the old simulator | **Rejected 2026-11-22**: dev pooled -3 +- 18 rating, P>=SS +0.0 pp on 600 paired careers ([note](../../notes/sim-2026-11-21-r2-failure-cutoff.md)); stays 7 | Paired simulator A/B here, pass rule first |
| R3 | **Grand Concert lesson planner**: SP songs, then friendship songs (40-50% by Senior summer), token floor 16-21, hint lessons last; rest almost never | Overlaps KB U1 (tokens) and U2 (songs), both rejected in the simulator on 11-17 ([KB report](../../milestones/r-kb-report.md)); not re-run. A new lesson planner needs its own design first | Simulator A/B; friendship % by turn in R0 |
| R4 | **Specialise**: Speed toward 1600, the best second stat past 1200; re-weight a stat once it will cap | Not built: it changes the trainee guide's per-stat targets (the owner's), so it needs the owner's design call first | Simulator A/B |
| R5 | **Unique skill Lv6**: races for the fan checkpoints (60k Feb, 70k Apr, 120k late Dec Senior) | Overlaps KB U5 (fan milestones), rejected in the simulator on 11-17; not re-run | Simulator, then live |
| R6 | **Mood as a multiplier** (~×1.16 a step on the training still to come) instead of a flat weight | **Rejected 2026-11-22** (`events.mood_horizon` stays 0): with the simulator's new card events on, -9 +- 7 rating, one pick changed in ~33 careers ([note](../../notes/sim-2026-11-22-r6-mood-multiplier.md)) | Simulator A/B |
| R7 | **Calibrate the simulator** against live careers (stats by turn, rests, races, songs, SP at Finish) before any retune; record the error in each weights file | `umabot/sim` exists. **2026-11-22**: `sim.choice_events` (off) plays the cards' real events through the bot's chooser; with the trainee's own events too it runs ~350-600 below live (off: ~300-700 above); R7 picks the side that fits ([note](../../notes/sim-2026-11-22-choice-events.md)). **Done 2026-11-22**: on six laptop careers events off fits (mean -94, fit 0.098; on: -1,092), so it stays off; an R8 screen of more Speed found nothing, less Wit is worse; decks are the lever ([note](../../notes/sim-2026-11-22-r7-calibration-r8-speed-screen.md)) | Calibration report |
| R8 | **Retune on P(rating ≥ 17,500)**, mean as the tie-break; 300+ paired careers, holdout | After R7 | Pass rule written first |
| R9 | **Read facility levels** (the Lv badge) instead of estimating them | Reader | Fixture accuracy |
| R10 | **Event choices by event ID** from packets; text matching stays the fallback | Packets partly decode | Cross-check |

## Reliability (E)

- Phone alerts (stuck, each career's summary, a morning digest) once the owner picks a channel.
- Push after every commit is already the habit; a warning for unpushed commits at session start.

## Order

M7 dailies first (owner, 2026-11-21). Then S0 → S1 → R0 → R1 → R2 → S2-S9 by the timing table → R3-R10 after R7.
