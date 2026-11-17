# Code health (2026-11-17)

Nothing here was deleted; the owner decides. Importers were found with an AST import scan over `umabot/`, `tests/`,
`tools/`, `plugins/`. None of the restart packages (`core, device, perception, navigation, policy, sim, meta, data,
supervisor, telemetry, cli`) imports any first-build module. The restart ports (`device/steam/*`, `perception/match/templates.py`,
`perception/ocr/rapid.py`) only mention their origin in docstrings.

## 1. First-build modules (pyproject `extend-exclude`)

The only live consumer is the desktop app launcher: `python -m umabot app` -> `umabot/app/window.py`, which builds the
first build's `Runner` and uses `platform.*`, `vision.*`, `config`. The restart CLI (`umabot = umabot.cli.main:app`)
does not touch any of it. `umabot/app/loop_bridge.py` (the app's M10 bridge to the new core) is a subprocess wrapper
and imports nothing from `umabot`.

| Module | Importers (outside itself) | Recommendation |
|---|---|---|
| `umabot/__main__.py` | none (entry `python -m umabot`); imports config, platform, vision, tools, runner, app | **keep until the app is ported (M10)**, then delete with the rest |
| `umabot/runner.py` | `__main__`, `app/window.py`, `tests/test_runner.py` | **delete** with `__main__`'s `run` command; app/window.py is its only live user |
| `umabot/actor.py` | `tests/safety/test_carat_guard.py` only | **delete** (nothing imports it; the restart has its own carat guard: `umabot/navigation/carat_guard.py`) |
| `umabot/config.py` | `__main__`, `app/window.py`, `app/api.py`, `platform/input.py`, `runner.py`, tests (`test_config`, `test_runner`, `platform/test_input_capture_hotkeys`, `app/test_bot_bridge`) | **delete last**, once `app/api.py` and `app/window.py` stop using it (restart config is `umabot/core/config.py`) |
| `umabot/platform/` (capture, geometry, hotkeys, input, window) | `app/window.py`, `app/api.py`, `app/bot_bridge.py`, `runner`, `actor`, `tools/capture_tool`, tests/platform, tests/app, `test_runner`, `safety/test_carat_guard` | **delete** after the app is ported; replaced by `umabot/device/steam/*`. `platform/geometry.py` is still used by `app/window.py` (REF_W, Rect): move into the app or reuse `core/geometry.py` first |
| `umabot/vision/` (ocr, templates) | `app/window.py`, `__main__`, `screens/detect`, `safety/carat_guard`, tests/vision, tests/screens, `test_runner` | **delete**; replaced by `perception/ocr/rapid.py` and `perception/match/templates.py` |
| `umabot/screens/` (detect, ids) | `runner.py`, tests/screens, `test_runner` | **delete**; replaced by `perception/` classifiers and `navigation/` graph |
| `umabot/safety/` (carat_guard) | `actor.py`, `tests/safety/test_carat_guard.py` | **delete**; replaced by `umabot/navigation/carat_guard.py` (keep the restart one's tests as they are) |
| `umabot/tools/capture_tool.py` | `__main__` (`capture` command), `tests/tools`, `tests/vision/test_templates` | **delete**; the restart has capture/record tooling in `umabot/cli` and `tools/` |
| `umabot/app/bot_bridge.py` | `tests/app/test_bot_bridge.py` only (imports `platform.hotkeys`, `platform.input`) | **delete** with its test: `loop_bridge.py` replaced it (its go-live tests already fail on Linux) |
| `umabot/app/` rest (`api, assets, history, loop_bridge, profiles, settings_store, settings_toml, window`) | `__main__` (`app` command), tests/app | **keep** (the desktop app, ADR 0003/0012). Port `window.py`/`api.py` off `runner`, `config`, `platform`, `vision`, then the modules above can go |

**Done 2026-11-17 (owner's decision): `actor`, `safety` and `app/bot_bridge` deleted with their tests**
(`tests/safety`, `tests/app/test_bot_bridge.py`; `tests/app/test_api.py` now takes `Event` from `loop_bridge`). `screens`, `tools` and `runner` go together with
`__main__`'s `capture`/`cut-template`/`run` commands. `platform`, `vision`, `config` need `app/window.py` and
`app/api.py` changed first. Tests that go with each: `tests/{safety,screens,vision,platform,tools}`, `tests/test_runner.py`,
`tests/test_config.py`, `tests/test_guard_hook.py` (check: it guards the hook, not a module), `tests/app/test_bot_bridge.py`.

## 2. Duplicate functions in the restart code

Found by hashing the AST of every function body (docstrings stripped) in the restart packages.

Fixed (small, outside the files another session edits):
- `interpolate` / `_interp` were byte-identical in `sim/mechanics.py` and `policy/value/goal_ready.py`. Now one
  `umabot/core/mathtools.py:interpolate`, with a test (`tests/core/test_mathtools.py`).

Left (not copies, inside the files that must not be touched, or pinned by a test):
- The checked turn read (`read_turn` plus ValueError -> `Unsure`) is copied in `policy/readers.py:real_readers` and
  `supervisor/wiring.py:real_perception`. Tried a shared helper; `tests/supervisor/test_bot.py::test_real_perception_turn_that_fails_its_checks_is_unsure`
  monkeypatches `wiring.read_turn`, so the copy in wiring has to stay unless that test is changed (owner's call).
- `policy/readers.py` repeats the same `try: read_x(...) except ValueError -> Unsure(name, msg)` wrapper five times
  (facility, race_list, event, ...). Similar shape, different message and reader; a decorator would fix it, but the change touches
  every reader in the file for little gain. Low value.
- `navigation/navigator.py` (two `__init__`s) and `supervisor/recovery.py:__init__` share the same constructor shape; not
  duplicated logic. `navigator.py` is off limits anyway.

## 3. Types and tests

- `mypy` (strict, the pyproject file list) on Linux reports 10 errors, all of the form "module has no attribute
  `windll` / `WinDLL` / `startfile`" in Windows-only code (supervisor/heartbeat, watchdog; device/steam/window, input,
  capture, lifecycle). With `mypy --platform win32` the result is clean: no issues in 144 files. CI uses `--platform win32`.
- Restart modules no test imports by name (some are covered through `policy/career`/`sim` tests, so this is a lead,
  not proof): `policy/flows/{race,turn,recreation,nav,concert,train_scan}.py`, `sim/grand_concert.py`. Worth a direct test
  or a coverage check (`pytest --cov=umabot/policy/flows --cov=umabot/sim`). `umabot/meta` has no modules.
  Checked 2026-11-17 (PC): `pytest tests/policy --cov=umabot/policy/flows` gives 97 % (1,103 statements, 32 missed;
  every flow 93-100 %): the flows are tested through tests/policy/test_*_flow.py, not by import name. Not a gap.
- `ruff check` and `ruff format --check` pass on the whole tree.

## 4. Linux CI

`.github/workflows/ci.yml`: ruff, ruff format, `mypy --platform win32`, headless pytest. It installs the dependencies
without pywin32, windows-capture and pywebview, and leaves out the Linux-only failures (test_lifecycle and cli/test_main
as whole files, the rest by node id). Not run on GitHub from here; the same command line was run locally.
