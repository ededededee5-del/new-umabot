"""Talk to the umabot_input Hachimi plugin by hand (live checks).

    python tools/plugin_probe.py ping
    python tools/plugin_probe.py hit 960 540      # what UI object is under this game-client pixel; taps nothing
    python tools/plugin_probe.py tap 960 540      # taps it (pointerDown/Up/Click): the owner runs this

x, y are game-client pixels, origin top-left. Never run `tap` on a screen with a carat cost.
"""

from __future__ import annotations

import json
import sys

from umabot.device.steam.plugin_input import PluginLink, PluginRefused, PluginUnavailable


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"ping", "hit", "tap"} or (argv[0] != "ping" and len(argv) != 3):
        print(__doc__)
        return 2
    link = PluginLink()
    try:
        ping = link.open()
        if argv[0] == "ping":
            print(json.dumps(ping, indent=2))
            return 0
        reply = link.request(argv[0], x=float(argv[1]), y=float(argv[2]))
    except (PluginUnavailable, PluginRefused) as e:
        print(f"plugin: {e}")
        return 1
    finally:
        link.close()
    print(json.dumps(reply, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
