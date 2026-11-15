# Plan update after the speed-up pack (step 1, 2026-11-14)

Starting point: `09-milestone-impact.md`. Corrections and decisions from checking it against the repo:

## Corrections to the pack

- **Grand Live is Our Grand Concert.** It is not a separate scenario: it is the bot's main scenario, already built
  (M4 work: Grand Concert facts, plugin, lessons, concert final). So M8 doesn't need to "decide on Grand Live";
  M8 is Unity Cup, Trackblazer (Make a New Track), URA Finale, and Grand Masters when it reaches Global (est. early
  Dec 2026).
- **06-live-testing-shortcuts.md says per-frame race data "is not approved"**: superseded by the owner's 2026-11-14
  decision (packet capture approved; see CLAUDE.md).
- **What was downloaded** (2026-11-14, `C:\Users\edede\Downloads`, none signed):
  - `Hachimi-Edge-0.33.1.zip` is the **source code** (Rust), not a built mod. It can't be used without building it.
  - `cri_mana_vpx.dll` reports itself as **Hachimi 0.21.6**: a built Hachimi DLL, presumably the Global
    plugin-support build from the UmaLauncher Discord.
  - `hachimi_installer.exe` is Hachimi Installer 3.2.4.
  - `CarrotBlender.dll` has no version info.
  - `UmaLauncher-Global.exe` is Uma Launcher (Global) 1.17.2.0.
  - The owner should install whichever Hachimi build UmaLauncher's Global README asks for. If the installer and the
    DLL disagree, use the DLL from the Discord.
- SHA-256 of each file, for checking against what the Discord posts:
  - installer `26F744A3…2A0628`
  - UmaLauncher `17F9E2D3…F82BDA`
  - `cri_mana_vpx.dll` `4633CF38…470C8B`
  - `CarrotBlender.dll` `40F2DFE0…2FC189`

## Updated plan (M5–M10)

| Step | What | Depends on | Estimate |
|---|---|---|---|
| Packet reader | Read CarrotBlender captures (msgpack): turn state, event IDs, race traces (`race_scenario`, Hakuraku's parser as the reference). Packets become the main state source; the screen readers stay as the fallback and as a cross-check. | Owner installs Hachimi + CarrotBlender | ~1 day |
| M5 Data and events | master.mdb loader (hakuraku / rockisch patterns). Event outcomes keyed by **event ID** from packets instead of fuzzy title matching. The 3,271-event database already merged stays as the fallback. Torena Sim / Umalator for skill value. | Packet reader for IDs | ½–1 day |
| M6 Planner | UmaAi (UAF / grandMasters branches) behind an adapter (our state ↔ `thisTurn.json`). Cross-check UmaAi vs umasim vs our simulator on the same turns before any tuning. Calibrate our simulator against today's real career. | Guard review of UmaAi | 1½–2 days + overnight offline |
| M7 Unattended | Career starter (merged) + overnight runs. Locked-PC option: with Hachimi being Windows/Steam only, the emulator/ADB route loses packet capture; `tscon … /dest:console` keeps it. Proposal only until the owner picks. | — | 1 day + 48 h soak |
| M8 Other scenarios | Unity Cup, Trackblazer, URA from reference bots; Grand Masters from UmaAi `grandMasters` + UmaGrandMaster as a rules oracle. With packets, recordings are only needed for navigation. | Packet reader | 1–2 days |
| M9 Champions Meeting | Room Match Trainers Cup on the next CM course (no event wait); race traces from packets validate the race sim. Live runs need the owner's OK each time. | Packet reader | 1–1½ days |
| M10 App | Port the old app from `master`. | — | 1 day |

Total build roughly 1 week; live time drops most (fewer recordings, no CM wait).

## Order, given the weekly usage limit

1. Packet reader, as soon as the owner has installed the mods and played a few turns (cheapest big win: it
   removes most OCR work everywhere).
2. M7 overnight runs (they cost no tokens while the bot plays).
3. M5, then M6 (UmaAi review + adapter), then M8 / M9 / M10.

Steps 2–7 of the pack's prompt run one at a time, with a report after each.
