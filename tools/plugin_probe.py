"""Talk to the umabot_input Hachimi plugin by hand (live checks).

    python tools/plugin_probe.py ping
    python tools/plugin_probe.py hit 960 540      # what UI object is under this game-client pixel; taps nothing
    python tools/plugin_probe.py tap 960 540      # taps it (pointerDown/Up/Click): the owner runs this
    python tools/plugin_probe.py back             # Escape / right mouse button for one frame (the game's back)
    python tools/plugin_probe.py scroll 700 800 300   # scroll the list under the point by 300 UI px (positive =
                                                      # content moves up, the list scrolls down)

x, y are plugin client pixels (the UI surface: 1440x1920 in the Steam client), origin top-left. Never run `tap` on a
screen with a carat cost. `back` closes the current screen or dialog: it can cancel a dialog, never confirm one.
"""

from __future__ import annotations

import json
import sys

from umabot.device.steam.plugin_input import PluginLink, PluginRefused, PluginUnavailable

ARGC = {"ping": 0, "back": 0, "hit": 2, "tap": 2, "scroll": 3}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ARGC or len(argv) - 1 != ARGC[argv[0]]:
        print(__doc__)
        return 2
    cmd, nums = argv[0], argv[1:]
    try:
        values = [float(v) for v in nums]
    except ValueError:
        print(__doc__)
        return 2
    fields = dict(zip(("x", "y", "dy"), values, strict=False))
    link = PluginLink()
    try:
        ping = link.open()
        if cmd == "ping":
            print(json.dumps(ping, indent=2))
            return 0
        reply = link.request(cmd, **fields)
    except (PluginUnavailable, PluginRefused) as e:
        print(f"plugin: {e}")
        return 1
    finally:
        link.close()
    print(json.dumps(reply, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
