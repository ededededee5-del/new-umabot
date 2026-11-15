# Race / skill simulation

## Simulators
- Umalator (Global), alpha123/pecan — https://alpha123.github.io/uma-tools/umalator-global — GPL-3.0; already planned for M5.
- VFalator (Kachi fork) — https://kachi-dev.github.io/uma-tools/umalator-global — adds RNG-free comparison, virtual pacemaker, wit variance, downhill mode, rushed state, skill activation check.
- Torena Sim — https://github.com/jalbarrang/torena-sim — Global-focused, deterministic race engine in Rust with WASM/npm bindings (GPL-3.0-only); contested (live-field) and synthetic (comparison) engines; data pipeline: `db:fetch` master.mdb → `extract:all` course geometry → `sync:data` GameTora catalog. Mechanics are reverse-engineered and may contain errors (per README).
- mee1080 race sim (stamina-focused, EN by Kachi) — https://kachi-dev.github.io/umasim-en/race
- Skill activation visualizer (Global) — https://alpha123.github.io/uma-tools/skill-visualizer-global
- umalytics race emulator — https://umalytics.pages.dev/emulator — simulates every runner (default 9-runner CM format); its changelog notes hidden per-skill value modifiers (~48 skills) and multi-activation corner skills — worth checking UmaBot's sim handles those.

## Mechanics references
- GameTora Race Mechanics Handbook — linked from https://gametora.com/umamusume
- uma.guide race mechanics (e.g. target speed) — https://uma.guide/guides/target-speed
- Community "Race Mechanics" Google doc (built from parameter files + race-replay packet captures + testing): https://docs.google.com/document/u/0/d/15VzW9W2tXBBTibBRbZ8IVpW6HaMX8H0RP03kq6Az7Xg/mobilebasic

## Validation without waiting for CM
- Room Match Trainers Cup on the CM course (see 06). Compare in-game finish orders/times vs sim over many runs.
- If packets are ever approved (test account only): `race_scenario` gives per-frame traces; Hakuraku parses them.
