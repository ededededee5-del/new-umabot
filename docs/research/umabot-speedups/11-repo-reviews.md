# Repo reviews: guard review and pin (2026-11-14)

All six were cloned to `C:\Users\edede\uma_ref\D\<owner>__<repo>` and read only. Nothing from them was installed, built or run. "Recorded" means `.claude/uma_ref_reviewed.json` holds a source fingerprint, so the guard lets that folder run while its source files are unchanged.

Summary: 5 folders recorded (UmaAi UAF, UmaAi grandMasters, UmaGrandMaster, hakuraku, umamusu-utils). 2 repos not recorded (torena-sim, UmatoMusume).

## 1. hzyhhzy/UmaAi
- URL: https://github.com/hzyhhzy/UmaAi
- Branches pinned: `UAF` @ `5c310ddc3d4acccfdfbc6b94c2e53aa64907b33d` (2024-06-29, folder `hzyhhzy__UmaAi`, checked out). `grandMasters` @ `1125dc16c2b3b969a1195283f0b4c12629ddfa2f` (2023-08-17, git worktree folder `hzyhhzy__UmaAi__grandMasters`). `master` is at `e855d52e6bf7284269df84ab61aca4f687c19b26` (2026-07-29, README says maintenance is limited). master was only skimmed (same network grep, same layout), not recorded.
- Licence: MIT (LICENSE.txt has the unfilled "[year] [fullname]" template).
- What it is: C++ simulator, hand-written policy, Monte Carlo search, optional neural-net evaluator, and a C# WinForms manual-input front end (UmaAiForm). Python training and export scripts under `training/`.
- Build/run: Visual Studio solution (`UmaSimulator.sln`), C++17, NuGet `Microsoft.ML.OnnxRuntime.DirectML` 1.17.3, optional libtorch and CUDA 12.1 (paths hard-coded to `C:\local\...`), boost 1.83. Python side needs torch and numpy. Toolchain: MSVC and .NET Framework.
- Findings: no memory access, injection or process spawning. `system("pause")` only. Websocket client connects to `127.0.0.1:4693` only. The game state is read from `%LOCALAPPDATA%/UmamusumeResponseAnalyzer/GameData/thisTurn.json` (UAF) or `packets/thisTurn.json` (grandMasters), which a packet-capture tool writes. File writes are `lastError.json`, `log/` and the exe folder. Python `Scripts/export_*` do GET requests to api.github.com, raw.githubusercontent.com and gametora.com (data scraping, not run by the sim). Committed binaries on UAF: `onnxruntime.dll` (Authenticode valid, Microsoft, 1.17), `onnxruntime.lib`, `zlibstatic.lib`, `CudaBackendKernel*.lib` (unsigned static libs, link time only). A `.reg` file only sets `HKCU\Console VirtualTerminalLevel=1` (do not import, not needed).
- NN weights: present on UAF (and master): `db/model.onnx` 3.4 MB, `db/model.txt` 10.8 MB, `db/model_traced.pt` 3.4 MB. Absent on grandMasters (no `Model*` weights, no dll/lib).
- Verdict: recorded for UAF and grandMasters.
- Gives us: M6/M8 planner design and a scenario simulator (Game.h/cpp) per scenario. grandMasters here is an old branch, so check that its scenario matches the Global Grand Masters before relying on it. The Grand Masters rules in UmaGrandMaster (item 2) cite this branch. JP numbers need Global calibration. Its input is the JSON from a packet analyzer, which fits the approved packet capture (M5).

## 2. KevinPoteau/UmaGrandMaster
- URL: https://github.com/KevinPoteau/UmaGrandMaster, branch `main` @ `b405177f7f5ce64579ae62f273f79f6bd68f739f` (2026-10-29).
- Licence: no LICENSE file. THIRD_PARTY_NOTICES.md reproduces the UmaAi MIT text for the adapted parts. Treat as unlicensed (owner allows copying for private use; keep a source comment).
- What it is: static HTML/JS turn-by-turn Grand Masters career simulator (Oguri Cap, fixed deck). `js/engine.js`, `data.js`, `score-table.js` (a numeric rating table only), `ui.js`.
- Build/run: open `index.html` in a browser. Optional `scripts/playtest.mjs` needs Node and Playwright.
- Findings: only external request is a Google Fonts stylesheet link. No fetch, eval, storage or minified blobs. The one long line is a numeric array.
- Verdict: recorded.
- Gives us: readable Grand Masters rules (training tables, goddess/knowledge mechanics, objective races) for M8 scenario plugin and M6 scoring. Check it against Global.

## 3. jalbarrang/torena-sim (honse-sim)
- URL: https://github.com/jalbarrang/torena-sim, branch `main` @ `753fed8c923f19a03701bd37be0d8042b2f37363` (2026-11-13).
- Licence: GPL-3.0-only (honse-sim/LICENSE also present).
- What it is: Rust workspace, deterministic race simulator (`honse-sim`) plus a WASM adapter (`honse-sim-wasm`), race-mechanics docs, capture fixtures for accuracy tests.
- Build/run: Rust 1.97.0 via `rust-toolchain.toml`, `wasm32-unknown-unknown` target, `wasm-pack` for the npm package; `cargo test --workspace`.
- Findings: the Rust crates are clean (deps serde, rand_xoshiro, wasm-bindgen; Cargo.lock has only crates.io sources; no net, process or build.rs; tests only write a baseline file). Shell scripts only do release checks against crates.io and npm. BUT `tools/career-export/career_export.py` is a Frida script that attaches to the running game, hooks IL2CPP methods and reads game memory (including decoding obscured ints). On Linux it also downloads frida-server from GitHub. That is memory reading and injection against the game, which CLAUDE.md forbids.
- Verdict: NOT recorded. The harm is not hidden or malicious; it is a rule breach if run, and the guard works per folder, so recording would also allow running it. Options for the owner: approve recording with a firm "never run tools/career-export" rule, or we copy only `honse-sim` into our own tree.
- Gives us: M9 race simulation and race-mechanics docs (`docs/race-mechanics/GLOBAL.md`), read-only today.

## 4. akarindt/UmatoMusume
- URL: https://github.com/akarindt/UmatoMusume, branch `master` @ `aa42bc1e91e02b80895910c6680d7717777533e6` (2025-11-13). A `dev` branch exists, not reviewed.
- Licence: MIT.
- What it is: C# WinForms event-helper overlay. OCR of the game window (PaddleOCR-json / RapidOCR) fuzzy-matched against an event database. It does not click or send input.
- Build/run: .NET 9 (`net9.0-windows`), `build.bat` runs `dotnet publish`; ~1130 committed files.
- Findings: `Utils/Updater.cs` downloads a zip from GitHub releases at runtime and overwrites the app folder, then restarts it through `restart.bat` (code downloaded and executed at runtime). The repo commits many unsigned prebuilt binaries that can't be checked by reading: Chromium 138 and chromedriver (x64 and x86), `RapidOCR-json.exe`, `PaddleOCR-json.exe`, paddle and opencv DLLs (only onnxruntime.dll is Microsoft-signed), plus a committed Chrome profile (uBlock Origin settings and caches). Selenium crawlers fetch gametora.com and game8.co. Win32 use is limited to window-event hooks and foreground/placement calls. No game memory access.
- Verdict: NOT recorded (self-updater plus unverifiable binaries, and we don't need to run it). Its source is readable.
- Gives us: data only (`Assets/*.json`, `UmamusumePD.sqlite`: events, races, support cards), and an OCR-engine comparison point for M5/M6.

## 5. rockisch/umamusu-utils
- URL: https://github.com/rockisch/umamusu-utils, branch `master` @ `a25b725d1adf9825692dd4cf4bb4be937ec95902` (2025-11-08).
- Licence: MIT.
- What it is: Python CLI that dumps game assets (UnityPy) and descriptive data (skills, factors, cards) from `master.mdb` and the `meta` DB.
- Build/run: Python >= 3.12; `uv run main.py data extract --kind skill`. Deps from PyPI: aiohttp, lz4, pefile, unitypy (uv.lock has registry sources only).
- Findings: read-only against the game files; writes under `./storage`. Network is declared (CDN hostname constant) but the download command is not implemented. `sqlite3.connect()` opens master.mdb read-write, so always pass `--master-file` pointing at a COPY (project rule).
- Verdict: recorded.
- Gives us: M5 data export patterns (SQL joins for skills, factors, support cards).

## 6. SSHZ-ORG/hakuraku
- URL: https://github.com/SSHZ-ORG/hakuraku, branch `master` @ `2c6deeff8ac395fb0542683ec5c46b87beab2a19` (2024-08-03). It already existed under D; `git fetch` found nothing newer.
- Licence: MIT.
- What it is: React/TypeScript web tool that reads CarrotJuicer packet dumps (msgpack), shows race data, and ships a pre-built `umdb.binarypb.gz`. `umdb/race_data_parser.py` parses `race_scenario`.
- Build/run: Node and yarn (`react-scripts start`); `umdb/generate_db.py --db_path <copy of master.mdb> --version X` needs Python and protobuf.
- Findings: no runtime downloads beyond its own data file and CDN CSS. No binaries. generate_db.py writes only to `../public/data`. Dependencies were not audited (yarn.lock from the npm registry); install only if needed.
- Verdict: recorded.
- Gives us: M5 packet decoding and M9 race-trace parsing (`race_data_parser.py` is the useful part and needs no install).
