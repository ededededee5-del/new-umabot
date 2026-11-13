# Desktop app: live verification (2026-11-12)

`python -m umabot app` on the owner's PC, game running borderless full-screen 1920×1080 (Grand Concert, Maruzensky's
turn screen). Screens captured with a screen grab while the app was pinned on top.

| Check | Result |
|---|---|
| Window opens in the concept's style (title bar, icon tabs, sidebar, notice bar, default icon) | yes |
| Home shows real data: game Connected, 1920 × 1080 full-screen, Maruzensky profile, Our Grand Concert, Dry run, What's new from CHANGELOG | yes |
| Picture background (generated test image) with dim 35 %, blur 2 px, glass panels | shows through title bar, sidebar and cards |
| GIF background (generated 10-frame test GIF) | animates (two captures 0.6 s apart differ) |
| Start watching → Live run screen, console streams `screen: career_turn` once a second (dry run, no clicks) | yes |
| Stop → `stopped: stop key`, "The bot stopped." toast, buttons reset | yes |
| Settings › Appearance: Navy theme + Pink accent apply everywhere instantly | yes |
| Window size and position saved on close | yes (`config/app_settings.json`) |

Not exercised live: the file-chooser dialogs (the same import functions were fed directly; unit tests cover them), the
custom-icon swap and the desktop shortcut (would write to the owner's Desktop), Go live (needs `dry_run = false`; the
refusal path is unit-tested), keep-over-side-panel placement (layout maths unit-tested).

Found during the build:
- pywebview serves local pages from a `127.0.0.1` server; `file://` backgrounds can't load from it → owner files are
  copied into the served `web/user/` folder; design anti-goal reworded to "no port reachable from other devices".
- The app opened behind the full-screen game the first time; it is reachable from the taskbar or with Alt+Tab.

Test appearance settings were reset to the defaults afterwards and the generated test files removed.
