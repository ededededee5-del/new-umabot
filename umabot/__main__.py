"""Command line: python -m umabot <command>."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _window_and_capturer():
    from umabot.platform.capture import Capturer
    from umabot.platform.window import GameWindow

    w = GameWindow.find()
    if w is None:
        sys.exit("Umamusume window not found. Start the game first.")
    w.focus(settle_s=0.4)
    return w, Capturer(w)


def cmd_capture(args) -> None:
    from umabot.tools.capture_tool import capture_loop

    _, cap = _window_and_capturer()
    for p in capture_loop(cap, args.label, Path(args.out), args.count, args.every):
        print(p)


def cmd_cut_template(args) -> None:
    from umabot.tools.capture_tool import cut_template

    cut_template(Path(args.frame), args.name, (args.x, args.y, args.w, args.h), Path(args.lib), args.threshold)
    print(f"template {args.name} saved to {args.lib}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="umabot")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("capture", help="save frames of the game window")
    c.add_argument("label")
    c.add_argument("--count", type=int, default=1)
    c.add_argument("--every", type=float, default=1.0)
    c.add_argument("--out", default=str(ROOT / "captures"))
    c.set_defaults(fn=cmd_capture)

    t = sub.add_parser("cut-template", help="cut a template from a saved frame")
    t.add_argument("frame")
    t.add_argument("name")
    for k in ("x", "y", "w", "h"):
        t.add_argument(k, type=int)
    t.add_argument("--threshold", type=float, default=0.85)
    t.add_argument("--lib", default=str(ROOT / "assets" / "templates"))
    t.set_defaults(fn=cmd_cut_template)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
