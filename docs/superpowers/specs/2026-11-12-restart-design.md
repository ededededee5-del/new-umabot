# Umabot restart — design

Date: 2026-11-12
Status: draft, for the owner's approval (with the ADRs it links)
Inputs: the owner's master prompt ([docs/MASTER_PROMPT.md](../../MASTER_PROMPT.md), owner overrides at its top),
[blueprint analysis](../../blueprint_analysis.md), [ADRs 0001–0012](../../adr/), the logic survey
(`docs/research/logic-survey/`), and the first build (tag `pre-restart`).

## 1. Intent

A private bot that plays Umamusume: Pretty Derby (Global) on the owner's Steam PC for days without help: it finishes
careers end to end, produces top-rank trainees, and runs Champions Meetings. The owner restarted the project to get the
production-grade system the master prompt describes (typed, tested, observable, recoverable) instead of growing the
first build. Answers given 2026-11-12: **Steam only**, **restart from the prompt**, **never spend carats**, and **the
desktop app is the UI** with everything ported into it.

## 2. Goals, non-goals, anti-goals

**Goals:** the prompt's §1 targets, adjusted for Steam:

| Area | Target |
|---|---|
| Unattended careers | ≥ 99 % of 50 consecutive careers finish without input |
| Stuck detection | unknown/stuck screen detected ≤ 30 s; recovered ≤ 3 min or escalated (pause + notify) |
| Crash recovery | game crash, game not responding, network error, maintenance → recover and resume from the exact career turn |
| Perception | ≥ 99.5 % screen identification; ≥ 99 % exact OCR on stats/SP/failure %/turn; ≥ 98 % event-title match (golden set) |
| Decision quality | mean final rating within 5 % of an expert human with the same trainee/deck/parents (benchmark set, §6) |
| CM | builds track-specific aces, registers, spends all daily entries, claims rewards each round |
| Latency | ≤ 1.5 s per turn decision, excluding animations, on the target laptop |

**Non-goals:** emulator/ADB backends (ADR 0001); a web dashboard (ADR 0003); scheduled scraping (ADR 0010); background
play is not promised (ADR 0005 spike decides).

**Anti-goals** (a failure even if everything else works):
- Any carat spent, free or paid (ADR 0002).
- Memory reading, packet hooks, injection, game-file changes (prompt §3).
- Clicking on a screen the bot doesn't recognise, or acting on low-confidence perception (prompt §5).
- Endless restart loops, or anything that touches the PC beyond the game (no `shutdown`, no killing other programs).
- Running code from the reference folder `C:\Users\edede\uma_ref`.

## 3. Constraints

- Hardware (checked): ASUS Vivobook X1404VA, i5-1334U, Intel Iris Xe, 11.6 GB usable RAM, Windows 11. No CUDA. Bot RAM
  ≤ 1.5 GB.
- Game: Steam Global, window "Umamusume", 1920×1080 borderless full-screen; `master.mdb` read-only from a copy.
- Ban risk: play windows and daily runtime caps on by default; human-paced input timing (prompt §3).
- Licences: ADR 0004.

## 4. Approach

The prompt's architecture (§5, hexagonal) with these decisions:

| Concern | Decision | ADR |
|---|---|---|
| Device | One `Device` port, one `steam_window` adapter | 0001 |
| Capture / input | WGC capture (PrintWindow fallback); SendInput with the game in front; AnchoredTouch spike | 0005 |
| Perception | Fixed regions + templates + colour + OCR with validators; YOLO11n only for variable objects, gated by data | 0006 |
| OCR / runtime | RapidOCR (PaddleOCR ONNX) on ONNX Runtime CPU; OpenVINO benchmarked | 0007 |
| Navigation | Own MaaFramework-style pipeline in Python; one `Actor` click path with the carat guard | 0008 |
| Race sim | uma-skill-tools as a separate Node process, offline, cached | 0009 |
| Data | master.mdb catalogs, screen for event effects, bundled MIT event file as fallback | 0010 |
| Tooling | uv, ruff, mypy --strict, pytest + hypothesis, pydantic v2, YAML, structlog, SQLite, typer | 0011 |
| Repo | `restart` branch, prompt layout; first-build parts move in with their tests | 0012 |
| UI | The desktop app, rewired milestone by milestone | 0003 |

Approaches considered for the restart as a whole: (a) adopt the prompt literally (MuMu first, web dashboard, free
carats) — rejected by the owner's answers; (b) grow the first build — rejected by the owner ("restart from the
prompt"); (c) the prompt's architecture with the owner's overrides and the ADRs above — chosen.

Core loop (prompt §5): `capture → perceive → GameState (with confidence) → decide → act → verify`. Every action declares
its expected next screen; not reached in time → recovery. Low confidence never acts: re-capture up to N times, then a
fallback reader, then recovery.

## 5. Milestones (prompt §16, adjusted)

| # | Milestone | Exit criteria |
|---|---|---|
| M0 | Research, ADRs, skeleton | blueprint analysis + ADRs approved; `restart` branch with the §5 layout, tooling, `tools/check` green |
| M1 | Device, capture, calibration | WGC capture ≥ 10 fps on the laptop; viewport detection + `calibrate`; normalised taps through `Actor` + carat guard; AnchoredTouch spike result recorded |
| M2 | Perception v1 | screen identification + training-screen reader meet the §2 accuracy targets on a golden set; data pipeline (auto-capture, low-confidence queue, Label Studio export) |
| M3 | Navigation + recovery | screen graph, interrupts, dialog registry, playbooks (back/close → home → restart game via Steam → backoff → pause + notify), watchdog process, per-turn state persistence; survives fault injection on the replay harness |
| M4 | URA greedy career | a full URA career unattended: events, goal races, skills |
| M5 | Data layer, event resolver, sim-backed skills | unknown-event rate < 2 %; skill buys valued by the simulator |
| M6 | Rollout planner + tuning | rating ≥ greedy + measurable gain on the benchmark set |
| M7 | Meta loop | 48 h soak: TP (natural + items only), legacy, deck, friend card, veterans, dailies |
| M8 | Unity Cup → Make a New Track → Grand Live plugins | each passes benchmark + soak (verify the current Global scenario list on GameTora first) |
| M9 | Champions Meeting | auto build → register → all entries → rewards for a full CM |
| M10 | App port and polish | every feature reachable from the desktop app (state, utility breakdown, history, rating trends, CM, overlay); notifications; runbooks |

Each milestone ends with passing tests, a short demo log, and a report (shipped, metrics vs targets, gaps, next step).
`docs/PROGRESS.md` tracks the checklist.

## 6. Needs from the owner along the way

- **Benchmark set (M4/M6):** fixed trainee/deck/parent combinations and the owner's own final ratings for them, to
  measure "within 5 % of an expert human".
- **Soak tests (M7+):** 48 h with the PC on, the game in front, and nobody using the mouse (ADR 0005).
- **CI:** OK to create a private GitHub repository and push to it (ADR 0011); until then checks run locally.
- **Screens the bot can't see on its own:** the prompt (§17.3) says to ask for exact captures; requests will name the
  screen and the `capture` command.
- **Simulator licence reading** (ADR 0009).

## 7. Left to the builder

Package internals within the §5 layout, test names, exact config keys, the order of tasks inside a milestone, how
the screen graph is split into files, and the dashboard screens' layout (within the desktop app's existing style).
