# umabot_input

Umabot's own Hachimi Edge plugin. It lets the bot tap the game through Unity's UI event system, so the bot can play
without moving your mouse and the game can sit behind other windows. Design: `docs/research/umabot-speedups/12-click-plugin.md`.

Built against **Hachimi Edge 0.33.1**, plugin API version 3. On any other API version, or if Hachimi lacks any
function this plugin needs, it refuses to start (the game runs normally, the bot falls back to the mouse).

## What it does (and only this)

1. At start, sets `UnityEngine.Application.runInBackground = true` on the game's main thread, so the game keeps
   running when it is not the front window. Do not minimise the window: minimised windows stop rendering.
2. Listens on **127.0.0.1 only** (port 17230, or the next free one) for line-delimited JSON. A random 32-byte token is
   generated at every start and written, with the port, the process id and the Hachimi version, to
   `%LOCALAPPDATA%\umabot\input_plugin.json` (your own profile folder). Every request must carry the token; a wrong or
   missing token closes the connection without a reply.
3. Five commands, nothing else (no method names, no named actions such as "buy" or "confirm"):
   - `ping`: versions, screen size, process id.
   - `hit {x, y}`: which UI object is under the point (name and hierarchy path). Taps nothing.
   - `tap {x, y}`: sends pointerDown, pointerUp and pointerClick to the topmost UI object under the point, the way
     Unity's own input module does for a mouse click. Runs on the main thread. Returns what it hit, or
     "nothing under point".
   - `back`: the game's Back. Hooks Unity's `Input.GetKeyDownInt` / `Input.GetMouseButtonDown` internal calls through
     Hachimi's interceptor (not `IsTriggeredBackKey`, which Hachimi hooks already) and reports Escape / right mouse
     button as pressed for one frame. Waits up to 1.5 s and returns `{consumed, via}`; not consumed means the request
     was cancelled and never fires later.
   - `scroll {x, y, dy}`: finds the nearest vertical `ScrollRect` under the point and moves its content's
     `anchoredPosition.y` by `dy` UI pixels (positive: the list scrolls down). Runs on the main thread.

   `x, y` are game-client pixels, origin top-left. A point outside the screen is refused, never clamped.

All decisions (the carat guard, dry run, which screen is which) stay in the bot.

## Install (you do this; the bot never touches the game folder)

1. Close the game.
2. Copy `umabot_input.dll` into the game's `hachimi` folder:
   `C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby\hachimi\`
3. Open `hachimi\config.json`. In the `windows` section, add `"hachimi\\umabot_input.dll"` to `load_libraries`, next
   to CarrotBlender. For example:
   `"load_libraries": ["hachimi\\CarrotBlender.dll", "hachimi\\umabot_input.dll"]`
   (keep whatever path form your existing CarrotBlender entry uses).
4. Optional: a different port. Create `hachimi\umabot_input.json` containing `{"port": 18000}`.
5. Start the game. In Hachimi's log you should see `umabot_input: listening on 127.0.0.1:17230` and
   `Application.runInBackground = true`. `%LOCALAPPDATA%\umabot\input_plugin.json` exists while it runs.
6. In `config/umabot.yaml`, `input:` section, set `backend: plugin` (default is `mouse`). Keep
   `plugin_fallback_to_mouse: true` for the first runs.

To remove it: delete the entry from `load_libraries` (and the DLL).

## Safety notes

- With the mouse no longer moving, the failsafe corner and "you moved the mouse" no longer stop the bot. The F8
  (pause) and F9 (stop) keys still work.
- Escape/back and list drags still use the real keyboard and mouse.
- Panics are caught at every entry point and become error replies. A native crash inside the game's own code cannot
  be caught (this crate adds no SEH layer); every pointer is null-checked before use, and a layout that does not look
  right returns an error instead of tapping.

## Build

```
export PATH="$HOME/.cargo/bin:$PATH"     # toolchain stable-x86_64-pc-windows-gnu, no Visual Studio needed
cd plugins/umabot_input
cargo test
cargo build --release                     # target/release/umabot_input.dll
```

Only `serde_json` is used (pure Rust). Source layout: `protocol.rs` (wire format, coordinates), `server.rs` (socket,
auth), `host.rs` (token, info file, config, logging), `mainthread.rs` (run work on the game's main thread),
`unity.rs` (IL2CPP lookups and the UI event dispatch), `lib.rs` (`hachimi_init_v3`).

## Not verified without the game

The unit tests cover the protocol, auth, coordinate conversion, the socket server and the info file. Everything in
`unity.rs` talks to the running game and has only been compiled, not run: see "Live checks" in the design note.
