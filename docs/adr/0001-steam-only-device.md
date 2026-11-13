# ADR 0001: Steam PC is the only device

- Status: accepted (owner, 2026-11-12)
- Context: The master prompt (§2) targets the MuMu emulator over ADB first and Steam last. The owner plays the Steam
  Global client at 1920×1080 borderless full-screen and chose **Steam only**. No emulator is installed on the target
  laptop (ASUS Vivobook X1404VA, i5-1334U, Iris Xe, 11.6 GB usable RAM, checked 2026-11-12).
- Decision: One `Device` port with one adapter, `steam_window`: capture the game window, send input with Windows
  `SendInput`. The port stays (tests use a fake device; a future adapter is possible), but no ADB, scrcpy or emulator
  code is written. Coordinates are normalised to the detected game viewport (prompt §2); the 1920×1080 frame is the
  reference the fixtures are captured at.
- Consequences:
  - The bot needs the game window in front and the owner's mouse while it plays. "Never steals the mouse" (prompt §2)
    can't hold on Steam; instead: play windows and runtime caps (prompt §3), a corner failsafe, F8/F9 hotkeys, and the
    bot pauses if the owner moves the mouse (to be designed in the device milestone).
  - Prompt §1's "emulator crash" recovery becomes "game crash / not responding": restart the Steam game, not an emulator.
  - Prompt M1's "≥ 10 fps capture from MuMu" becomes ≥ 10 fps capture from the Steam window.
