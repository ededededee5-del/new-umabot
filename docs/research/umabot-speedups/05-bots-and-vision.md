# Other bots and vision helpers

| Project | Status | Scenarios | How it sees | Notes |
|---|---|---|---|---|
| Magody/Umaplay — https://github.com/Magody/Umaplay | Archived 2026-04-24 (v0.4.0) | URA, Unity Cup (presets mention GM/Aoharu/MANT) | YOLO (40+ UI classes) + PaddleOCR | ADB mode for BlueStacks/LDPlayer; has a skill/race/event scraping pipeline; `models` folder present (weights not confirmed); license not stated. |
| TomerGamerTV/UAT-Global-Server — https://github.com/TomerGamerTV/UAT-Global-Server | Active fork | URA, Aoharu/Unity | Screen | Runs on Android emulators in background; stat caps / soft caps logic. |
| shiro102/umamusume-auto-train-emulator — https://github.com/shiro102/umamusume-auto-train-emulator | — | — | OCR | Inspired by shiokaze/UmamusumeAutoTrainer; known OCR misread of failure % (33%→3%) — a useful test case. |
| NateScarlet/auto-derby — https://github.com/natescarlet/auto-derby | Old (JP DMM) | URA era | Screen | Plugin system; team race/daily race; check forks. |
| akarindt/UmatoMusume — https://github.com/akarindt/UmatoMusume | Archived 2025-11-13, MIT | — | PaddleOCR / RapidOCR + fuzzy match | Event OCR → fuzzy-match against GameTora/Game8 DB; crawler + JSON. |
| Void's Training Event Helper — https://daftuyda.moe/ | Web | — | PC screen capture | Scores event options from capture. |
| JohnDoeAntler/uma-club-helper-bot — https://github.com/JohnDoeAntler/uma-club-helper-bot | — | — | Screenshot parsing | Parses veteran screenshots (stats, skills, aptitudes) → prefilled sims; reference for reading veteran screens (M10/app). |
| Promizero/Umamusume-Icarus — https://github.com/Promizero/Umamusume-Icarus | Proprietary, obfuscated exe | URA, Unity Cup, MANT, Grand Live | Game API directly (no screen) | RULED OUT: can't be reviewed; own page warns of real account risk and that nothing is undetectable. |

## Vision notes
- Known OCR pitfall worth a regression test: failure-rate digits dropped (33% read as 3%).
- Fuzzy string matching against an event DB is the common way to tolerate OCR errors on event titles.
- No public UI-element dataset for Umamusume was found (Roboflow/HF hits were unrelated or art datasets).
