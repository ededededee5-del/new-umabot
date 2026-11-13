"""Print each template's worst true-match score and best false-match score over the fixtures.

Usage (from the project root): .venv\\Scripts\\python .claude\\skills\\umabot-dev\\scripts\\check_margins.py
Reads EXPECTED (template -> fixture folders it must appear in) from tests/vision/test_templates.py.
A healthy template: true min >= its threshold, false max well below it (aim <= 0.78).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import cv2

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from umabot.vision.templates import TemplateLibrary  # noqa: E402


def expected() -> dict[str, set[str]]:
    tree = ast.parse((ROOT / "tests/vision/test_templates.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "EXPECTED" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("EXPECTED not found in tests/vision/test_templates.py")


def main() -> None:
    lib = TemplateLibrary(ROOT / "assets/templates")
    frames = [(p.parent.name, cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2GRAY))
              for p in sorted((ROOT / "tests/fixtures/screens").glob("*/*.png"))]
    bad = 0
    for name, where in expected().items():
        sx, sy, sw, sh = lib.meta[name]["search"]
        thr = lib.meta[name]["threshold"]
        tpl = lib._image(name)
        pos, neg = [], []
        for folder, gray in frames:
            s = float(cv2.matchTemplate(gray[sy:sy + sh, sx:sx + sw], tpl, cv2.TM_CCOEFF_NORMED).max())
            (pos if folder in where else neg).append(s)
        tmin, fmax = (min(pos) if pos else float("nan")), (max(neg) if neg else 0.0)
        flag = "" if (tmin >= thr and fmax < thr) else "   <-- FAILS"
        if fmax >= 0.78 and not flag:
            flag = "   <-- thin margin"
        bad += bool(flag)
        print(f"{name:24s} thr {thr:.2f}  true min {tmin:.3f}  false max {fmax:.3f}{flag}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
