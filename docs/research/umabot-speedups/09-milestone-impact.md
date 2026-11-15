# Effect on the plan (with packet capture approved)

Baseline (from the last plan): ~1–1½ weeks of building; live time is the limit.

| Milestone | Before | What changes | New estimate |
|---|---|---|---|
| New: packet reader | — | Read CarrotBlender captures → turn state, event IDs, race traces; screen reading stays as fallback | ~1 day (after owner installs Hachimi + CarrotBlender) |
| M5 Data and events | ½ day | master.mdb loader + GameTora/Game8 event importer keyed by packet event IDs; Torena Sim cross-check | ½–1 day |
| M6 Planner and tuning | 1–1½ days + overnight | UmaAi search/NN behind an adapter; exact state from packets; calibrate to Global; cross-check with umasim | 1½–2 days + overnight NN training |
| M7 Running unattended | 1 day + 48 h soak | Fewer screen-reading failures to handle; emulator/ADB or tscon for locked-PC runs (check compatibility with Hachimi on Steam); Independent Training for parent runs | 1 day + 48 h soak |
| M8 Other scenarios | 2–3 days + recordings | State comes from packets, so recordings are mainly for screen navigation, not reading values. UmaAi `grandMasters` + UmaGrandMaster for Grand Masters. Decide on Grand Live | 1–2 days, far fewer recordings |
| M9 Champions Meeting | 1½–2 days + wait for event | Room Match Trainers Cup on the CM course (no wait) + per-frame race traces to validate the sim | 1–1½ days, no event wait |
| M10 App | 1 day | — | 1 day |

Net: roughly the same total build (~1–1½ weeks, with the packet reader added and M8/M9 shrinking), but much less live time: fewer recordings, no CM wait, and locked-PC runs.
Risk to note: game updates can break Hachimi/CarrotBlender until they're updated; the screen-reading path must keep working as a fallback.
