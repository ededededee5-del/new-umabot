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

## Final review (2026-11-12)

A fresh reviewer read the whole branch. No critical issues: every run starts dry, live needs Go live and
`dry_run = false`, and the carat guard is untouched. Fixed, each with a test:

- Two quick Start clicks launched two runners (only one stoppable from the UI): `BotBridge.start`/`go_live` now hold a
  lock, the runner gets its own mouse, the page disables Start while starting, and the window moves over the side
  panel only when a run really started.
- The app ignored `pause_key`/`stop_key` from `settings.toml`: the app's controls and every hotkey label now use them.
- Side-panel placement used physical pixels where pywebview wants logical ones (wrong at 125 % scaling).
- A window closed while minimised (−32000) or on an unplugged monitor reopened off-screen: geometry is checked on save
  and pulled onto the screen on load. Found while re-checking: the window also shrank a little every launch
  (pywebview reports a smaller size than it was created with); the difference is now added back when saving.
- Switching to dry run while a click waited for the game's focus could still let that click through: the live mouse
  re-checks the switch right before the OS click.
- The page could start on the browser-preview stub if pywebview was slow; it now waits for pywebview and switches to
  the real API if it ever booted on the stub.
- `save_settings` from the page only accepts appearance keys (not files, window or profile); settings writes are
  locked; unreadable or oversized images and copy errors come back as messages, not exceptions; a new custom icon
  refreshes its preview.

Left as minor, not fixed: hide names doesn't rewrite lines already in the console; clicks and F8 pauses don't show in
the console (the live mouse logs with `print`); Start doesn't focus the game (design §8.2); the 2 s refresh resets a
slider being dragged; `set_dry_run` writes in place (fails safe: a cut-off file reads as dry run). When milestone 2
adds clicks, they go through `Actor`, never the runner's mouse directly.
