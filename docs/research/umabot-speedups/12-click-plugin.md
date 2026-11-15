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
