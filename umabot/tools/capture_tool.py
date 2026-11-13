"""Save labelled frames from the game and cut button/anchor templates out of them."""
from __future__ import annotations

import time
import tomllib
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from umabot.platform.geometry import REF_H, REF_W


def save_frame(frame: np.ndarray, label: str, out_dir: Path) -> Path:
    d = Path(out_dir) / label
    d.mkdir(parents=True, exist_ok=True)
    p = d / (datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3] + ".png")
    if not cv2.imwrite(str(p), frame):
        raise OSError(f"could not write {p}")
    return p


def _write_toml(path: Path, data: dict[str, dict]) -> None:
    lines = []
    for name in sorted(data):
        lines.append(f"[{name}]")
        for key, val in data[name].items():
            if isinstance(val, list):
                lines.append(f"{key} = [{', '.join(str(v) for v in val)}]")
            elif isinstance(val, str):
                lines.append(f'{key} = "{val}"')
            else:
                lines.append(f"{key} = {val}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def cut_template(frame_path: Path, name: str, box: tuple[int, int, int, int], lib_dir: Path,
                 threshold: float = 0.85, search_pad: int = 40) -> None:
    frame = cv2.imread(str(frame_path))
    if frame is None:
        raise FileNotFoundError(frame_path)
    x, y, w, h = box
    lib_dir = Path(lib_dir)
    lib_dir.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(lib_dir / f"{name}.png"), frame[y:y + h, x:x + w])
    sx, sy = max(0, x - search_pad), max(0, y - search_pad)
    ex, ey = min(REF_W, x + w + search_pad), min(REF_H, y + h + search_pad)
    toml_path = lib_dir / "templates.toml"
    data = tomllib.loads(toml_path.read_text(encoding="utf-8")) if toml_path.exists() else {}
    data[name] = {"box": [x, y, w, h], "threshold": threshold, "search": [sx, sy, ex - sx, ey - sy]}
    _write_toml(toml_path, data)


def capture_loop(capturer, label: str, out_dir: Path, count: int = 1, every: float = 1.0) -> list[Path]:
    paths = []
    for i in range(count):
        paths.append(save_frame(capturer.frame(), label, out_dir))
        if i + 1 < count:
            time.sleep(every)
    return paths
