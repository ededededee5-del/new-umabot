# Clicking without the mouse: a Hachimi plugin (design, 2026-11-14)

Owner's ask: let the mod do the clicking so the PC stays usable while the bot plays.

## What was already tested

- **Background window messages** (PostMessage / SendMessage WM_LBUTTON*, 2026-11-14, two buttons): the game ignored
  them and the cursor never moved. Unity reads the mouse through its own input layer, not window messages. This
  matches the note the owner found. Not worth more time.
- **Capture while covered** (PrintWindow, 2026-11-14): works. The bot can see the game behind other windows.

So only the input half is missing.

## How the plugin works

Hachimi Edge gives plugins the game's IL2CPP API through its plugin vtable (`src/core/plugin_api.rs`, `hachimi_init_v3`):
- find classes and methods (`il2cpp_get_class`, `il2cpp_get_method`);
- read and write fields;
- create objects;
- run code on the game's main thread (`il2cpp_schedule_on_thread`).

No il2cpp-bridge-rs and no per-button reverse engineering are needed. A tap goes through Unity's own UI event
system, exactly like a real touch:

1. Build a `UnityEngine.EventSystems.PointerEventData` at the screen point (game coordinates), then
   `EventSystem.current.RaycastAll` to find the UI object under it.
2. Send `pointerDown`, then `pointerUp` and `pointerClick` to that object through `ExecuteEvents.ExecuteHierarchy`,
   on the main thread. The game's own button code runs, and the game sends its normal request to the server.
3. **Back key:** the game's Escape handling needs a separate hook. The first version keeps the bot's existing
   Escape path (keyboard) and adds the plugin route once it's found.
4. **Keep running when not focused:** set `UnityEngine.Application.runInBackground = true` at start, so the game
   doesn't pause when it isn't the front window. It must not be minimised (minimised windows stop rendering);
   behind other windows is fine.

The bot talks to the plugin over a local socket: 127.0.0.1 only, with a per-session random token in a file only
the user can read. The plugin is a dumb tapper. It only taps a point, never "buy" or "confirm" by name.

## Safety

- **All decisions stay in the bot.** That includes the carat guard: the bot still reads the screen (and packets) and
  refuses carat dialogs before asking for a tap, exactly as it does with the mouse.
- **Same checks as a mouse click:** a plugin tap is a new input backend behind the same `Actor` checks (dry-run, carat
  guard, the click-region rules).
- **Mouse stays as the fallback:** if the plugin isn't answering, or after a game update breaks it, the bot uses the
  mouse.
- **Owner stop control:** with the mouse no longer moving, the failsafe corner and "owner moved the mouse" no longer
  stop the bot. A hotkey stop (already there) and a tray/console stop remain. The owner must be told this before it
  goes live.

## What it needs

- A Rust toolchain (rustup, `stable-x86_64-pc-windows-gnu` ships its own linker, so no Visual Studio needed),
  installed with the owner's OK.
- The plugin crate builds `umabot_input.dll`. The owner adds `hachimi\\umabot_input.dll` to `load_libraries` in
  `hachimi/config.json`, as with CarrotBlender.
- Work, roughly:
  - about 1 day for a first tap and the background setting;
  - ½ day to wire it into the bot as an input backend with tests;
  - live checks: one supervised session with the game behind other windows.

## Rule change it needs (on the owner's go)

CLAUDE.md "Input is mouse/keyboard only" becomes: mouse/keyboard, or taps sent through the game's own UI event
system by the project's own Hachimi plugin. Either way the bot never talks to game servers itself.

## What was built (2026-11-14)

On branch `worktree-agent-a0bf211982d7af4c6`; nothing has run in the real game yet.

- **Plugin crate** `plugins/umabot_input/` (Rust, cdylib `umabot_input.dll`, README with the install steps). Built
  against Hachimi Edge 0.33.1, plugin API 3. It exports `hachimi_init_v3`, takes its functions from Hachimi by name
  through `get_api` (a name Hachimi doesn't know gives null and the plugin refuses to start, which is the version
  check; it also refuses when the announced API version isn't 3), and uses: `il2cpp_resolve_symbol`,
  `il2cpp_get_assembly_image`, `il2cpp_get_class`, `il2cpp_object_new`, `il2cpp_unbox`,
  `il2cpp_get_field_from_name`, `il2cpp_get_field_value`, `il2cpp_class_get_methods`, `il2cpp_get_main_thread`,
  `il2cpp_schedule_on_thread`, `il2cpp_string_chars`, `il2cpp_string_length`, `log`. The rest of the IL2CPP C API
  (`il2cpp_runtime_invoke`, `il2cpp_object_get_virtual_method`, ...) is reached through `il2cpp_resolve_symbol`.
- **Server:** TCP 127.0.0.1 only (17230, or any free port if busy; optional `umabot_input.json` beside the DLL),
  random 32-byte token per start in `%LOCALAPPDATA%\umabot\input_plugin.json` (port, token, pid, Hachimi version).
  Commands `ping`, `hit`, `tap`; a wrong token closes the connection without a reply. A job that hasn't started on
  the main thread within 4 s is cancelled and never runs later.
- **ExecuteHierarchy:** it is a generic method and can't be called through the IL2CPP C API, so the plugin does what
  it does with non-generic calls: `EventSystem.current.RaycastAll`, then `GameObject.GetComponents(Type)` per object
  up the parents and the interface methods (`OnPointerDown/Up/Click`) on components that are active and enabled.
- **Bot side:** `umabot/device/steam/plugin_input.py` (`PluginLink`, `PluginTapper`, `make_tapper`), config
  `input.backend: mouse | plugin` (default mouse), `plugin_fallback_to_mouse` (default true), `plugin_info_path`,
  `plugin_timeout_s`. Wired in `open_session`: the plugin backend only exists in a live run (a dry run still uses
  `DryRunMouse` and never connects). The `Actor` is unchanged, so the carat guard and click-region rules apply as
  before. Checks kept: stop/pause keys, dry-run gate. Dropped (no cursor moves): failsafe corner, owner-moved-mouse,
  game-in-front, point-owned-by-game. Escape and drags stay on `SendInputMouse` (drags move the real mouse).
  Plugin unreachable at start or mid-run: the click falls back to the mouse if allowed, else `GameUnavailable`. A tap
  the plugin refuses (point outside the screen, main thread stalled) is `GameUnavailable` and is not retried with
  the mouse. "Nothing under point" is logged, not an error.
- **Tests:** 21 Rust tests (protocol, auth over real sockets, coordinate conversion, info file) and 21 Python tests
  against a fake local plugin server (auth, ping, tap, hit, scaling, fallback, dry run sends nothing, stop key).

## Live checks still needed

1. **The first tap on a real button.** `python tools/plugin_probe.py ping|hit X Y|tap X Y` talks to the plugin by
   hand. Run `hit` on a known button (a Training tile or the Back button) and check the
   path looks like the game's UI; then `tap` it and confirm the game reacts. Unknowns: that `RaycastResult`'s first
   field is `m_GameObject`, that `Behaviour.isActiveAndEnabled` and the `PointerEventData` setters exist in this Unity
   (2022.3), and that the game's buttons are plain uGUI pointer handlers. If a tap reports `down: 0, up: 0,
   click: 0`, the object under the point has no handler: look at its path. If buttons need pointerEnter/Exit, add them.
2. **Coordinates.** Confirm `Screen.width/height` equals the window's client size (the bot scales if not) and that a
   tap at a button's centre hits that button (y flip).
3. **Escape/back** still goes through the keyboard path, which needs the game in front. A plugin route for the back
   key is not built.
4. **Window covered or unfocused.** After `runInBackground`, does the game keep rendering and answering taps when
   another window is in front? When minimised, the plugin should answer "main thread did not pick the job up" (and
   nothing is sent late).
5. **Crash safety.** Watch for any native crash on the first few taps; the plugin cannot catch SEH faults.
6. **Owner stop control** (see Safety): tell the owner before the first live plugin run that moving the mouse no
   longer stops the bot.

## Live results (2026-11-14, Home screen, owner present)

- Three Unity methods are stripped in this game: `Application.set_runInBackground` (internal call used instead,
  `run_in_background: true` confirmed), `GameObject.GetComponents(Type)` (`GetComponent(Type)` used instead).
- **Coordinates:** Unity's `Screen` says 1920x1080, but the UI surface the EventSystem raycasts is **1440x1920
  (portrait)**, drawn into the window's game area (x 148, 810x1080 at 1920x1080 client). Found with a grid of `hit`s;
  checked on the gift, Career and footer buttons. The bot maps window points through the game area
  (`input.plugin_game_area`, `input.plugin_ui_size`). The right-hand side panel (Menu, Log) is not on that surface:
  points there use the mouse.
- **Taps:** gift icon → Presents opened (`pressed: Present`, down/up/click 1/1/1); Close → closed. No mouse movement.
- **Covered window:** the same two taps with another window in front of the game: both worked, checked through
  background (PrintWindow) captures; the game was never brought to the front.
- Still open: a full bot session on `input.backend: plugin`, minimised window behaviour (expected: refused, not
  delayed). Back and scroll are built (below) but not yet run in the game.

## Back and scroll (built 2026-11-15, not yet run in the game)

So the bot can press Back and scroll lists with no keyboard or mouse. Plugin commands `back` and `scroll`.

- **Back.** `IsTriggeredBackKey` is hooked by Hachimi and MinHook can't hook a target twice, so the plugin hooks
  Unity's input internal calls through Hachimi's interceptor (`hachimi_instance` -> `hachimi_get_interceptor` ->
  `interceptor_hook`, keeping the trampoline): `UnityEngine.Input::GetKeyDownInt(UnityEngine.KeyCode)` (true for
  Escape, 27) and `UnityEngine.Input::GetMouseButtonDown(System.Int32)` (true for button 1, right click = back on PC).
  Everything else goes to the original. A `back` command arms a request; the first hooked query for Escape / button 1
  opens the back frame (`Time.frameCount` via icall `UnityEngine.Time::get_frameCount()`; a 20 ms window if that is
  missing), and until the frame ends both report true, then the request is spent. `back` waits up to 1.5 s and
  returns `{consumed, via: "key"|"mouse"|null, hooks}`; an unconsumed request is cancelled, so it can't fire late.
  No hook installed -> `back` is an error. Hooks go in at start; a failed one is logged, the rest still works.
  The state machine (`backkey.rs`) is pure atomics and unit tested; `hooks.rs` is the FFI. `ping` now also reports
  `back_hooks`, `back_frame` ("frame" or "20ms") and `scroll` (bool).
- **Scroll.** `scroll {x, y, dy}`: raycast at the point, walk up from the hit to the nearest
  `UnityEngine.UI.ScrollRect` that scrolls vertically (`GetComponent(Type)` fallbacks as for pointer handlers), call
  `StopMovement`, then add `dy` to its content's `anchoredPosition.y` (content via `get_content`, else the
  `m_Content` field; Vector2 via the managed property, else the internal calls
  `RectTransform::get/set_anchoredPosition_Injected(UnityEngine.Vector2&)`). Runs on the main thread. Replies
  `{scrolled: true, scroll_rect: path, before, after}` or `{scrolled: false, message: "no ScrollRect under point"}`.
  Unity's own `LateUpdate` clamps or springs back according to the list's movement type.
- **Bot side** (`PluginTapper`): `press("escape")` sends `back`; consumed -> logged; not consumed, refused or plugin
  unavailable -> the keyboard (`SendInputMouse.press`) when `plugin_fallback_to_mouse`, else `GameUnavailable`. Other
  keys stay on the keyboard backend. `drag(start, end)` sends `scroll` at the start point, with `dy` = the vertical
  screen distance mapped to UI pixels by the same mapping as taps (window client -> 1920x1080 reference -> UI
  surface), positive for a drag upward (as a finger scrolls the list down). No ScrollRect, refused, unavailable or a
  start point on the side panel -> the mouse drag when allowed, else `GameUnavailable`. Both run the stop-key check and
  the dry-run gate first, like a tap. `python tools/plugin_probe.py back` and `scroll X Y DY` do them by hand.
- **Tests:** Rust (protocol, back-frame state machine incl. frame/time windows and wait/cancel, back and scroll over a
  socket) and Python against the fake plugin server (back consumed / not consumed / refused / plugin gone, scroll
  mapping and sign, window-size scaling, fallbacks, dry run and stop key send nothing).

### Live checks for back and scroll

1. `python tools/plugin_probe.py ping`: `back_hooks` should list `key` and `mouse`; if one is missing the Hachimi log
   says which icall name was not found or could not be hooked (MinHook refuses a target something else hooked).
2. Open a dialog or sub-screen the game closes with Escape; `back`. Expect `consumed: true`. If `consumed: false`, the
   game does not poll these two icalls (new Input System, or its own wrapper): find what `IsTriggeredBackKey` reads.
   Check Escape is not also doing something else that frame (double trigger), and that `back` on the Home screen
   opens the quit/exit prompt at most (never confirms it).
3. Skill list or any long list: `hit` a row to get a point, then `scroll X Y 300` and `scroll X Y -300`. Check the
   direction (positive = list scrolls down), that `after` differs from `before`, that the list's visible rows and
   scrollbar update (virtualised lists need `onValueChanged`, which `LateUpdate` fires), and how far a bot drag maps.
4. The unknowns: `m_Content` / `m_Vertical` field names, that `Vector2` by pointer is right for the managed setter
   (the internal-call route is the fallback), `Time.frameCount` icall name, and whether `GetKeyDownInt` is inlined so
   the hook never fires. A native crash on the first `back` would mean a wrong signature: recheck the icall's arguments.

### Back and scroll, live (2026-11-15, game covered by another window)

- `ping`: `back_hooks: ["key", "mouse"]` (both Unity input icalls hooked through Hachimi's interceptor).
- `back` on Home → "Exit Game?" dialog (`consumed: true, via: mouse`: the game polled the right-click check first).
  Cancel tapped through the plugin; `back` from Missions returned to Home.
- `scroll` on the Missions list (`PartsMissionList/BottomListBaseL/ScrollView`): dy 600 moved the content 0 → 600 and
  the list showed later rows: positive dy scrolls down, as designed.
- Everything a bot session needs now goes through the plugin except the side panel (Menu/Log), which keeps the mouse.

## Virtual mouse and the first plugin career (2026-11-15, overnight, unattended)

- The PC training menu reads the mouse itself, so EventSystem taps selected a tile but never trained it. `vtap`
  (commit b768209) hooks `Input.GetMouseButtonDown/GetMouseButton/GetMouseButtonUp(0)` and
  `get_mousePosition_Injected`, and reports a 5-frame press at the window point. Training through the plugin now
  works: test career 78ff236629ca (Kitasan Black, Grand Concert) ran from turn 9 to the end with the game covered.
- Result: **rank A+, rating 13,591** (stat score 8,637). The Sparks were kept (Confirm, never Reroll).
- Stops met and fixed on the way (each frame saved, nothing guessed):
  - gold "boosted" gain digits after a chevron ("+10", "+2"): the gain font was recut from 1,919 dev samples, with
    gold 0/1/2 and a second chevron variant. Gold 4/5/6/8/9 still have no variant and will stop the bot safely
    when first seen;
  - a lone "0" skill-points read (OCR 0.50): cross-checked against what a tick or a Learn should leave, or told by
    its shape;
  - "Exit without learning skills?": registered (OK drops unconfirmed ticks; it spends nothing).
- Last stop: **Rewards Collected** after the career lists "Carats Amount 100" (carats given). Its registry entry says
  a row with the carat icon makes it the carat entry, with only the owner deciding. So the bot Escaped and paused.
  It wasn't changed overnight. **Owner decision needed:** treat this popup like TROPHY WON! (identified by its
  lettering, carat icons only in its icon column, Close only)? The change was drafted and then reverted: a template for the
  title, a per-entry reward area `REWARD_AREAS`, and tests that a carat icon anywhere else still pauses.
- Packets: every plugin run since 2026-11-15 00:32 recorded **requests only** (335 in the long run; account fields
  redacted, `runs/` git-ignored). No response was decoded, even after fresh game launches. The log shows "response
  before any key and iv arrived", so the key/IV (types 1/2) or the chunked responses (types 4/5) are not reaching the
  decoder as assumed. Next: a raw datagram dump (`umabot packets listen`) during a game start and a few taps, then
  fix the decoder. Until then the bot runs on screen reading alone, as designed.
