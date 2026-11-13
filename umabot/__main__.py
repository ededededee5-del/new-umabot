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


def cmd_run(args) -> None:
    from umabot.config import load_settings
    from umabot.platform.hotkeys import Controls
    from umabot.platform.input import make_mouse
    from umabot.runner import Runner
    from umabot.vision.ocr import Ocr
    from umabot.vision.templates import TemplateLibrary

    settings = load_settings()
    w, cap = _window_and_capturer()
    controls = Controls(settings.pause_key, settings.stop_key)
    mouse = make_mouse(settings, live=args.live, window=w, controls=controls)
    if args.live:
        print("--live: milestone 1 has no actions yet; the bot only watches.")
    print(f"Watching the game. {settings.pause_key} = pause, {settings.stop_key} = stop.")
    lib = TemplateLibrary(ROOT / "assets" / "templates")
    runner = Runner(cap, lib, Ocr(), mouse, controls, settings)
    controls.start_listener()
    try:
        reason = runner.run(max_steps=args.steps)
    finally:
        controls.stop_listener()
    print(f"Runner ended: {reason}")


def cmd_app(args) -> None:
    from umabot.app.window import run_app

    run_app()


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

    r = sub.add_parser("run", help="run the bot (dry run unless --live and dry_run = false)")
    mode = r.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    r.add_argument("--steps", type=int, default=None, help="stop after this many screens (default: no limit)")
    r.set_defaults(fn=cmd_run)

    a = sub.add_parser("app", help="open the Umabot desktop app")
    a.set_defaults(fn=cmd_app)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
