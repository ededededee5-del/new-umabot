"""Save labelled frames from the game and cut button/anchor templates out of them."""
from __future__ import annotations

import time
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


def _set_entry(path: Path, name: str, values: dict[str, object]) -> None:
    """Write one template's keys into templates.toml as text, leaving every other line as it was (comments, other
    keys, inline tables). A new name is appended; an existing one gets these keys replaced (or added) in place.
    Re-dumping the parsed file lost every comment and broke inline tables (soak 2026-11-18)."""

    def line(key: str, val: object) -> str:
        if isinstance(val, list):
            return f"{key} = [{', '.join(str(v) for v in val)}]"
        return f"{key} = {val}"

    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    head = next((i for i, ln in enumerate(lines) if ln.split("#", 1)[0].strip() == f"[{name}]"), None)
    if head is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines += [f"[{name}]", *(line(k, v) for k, v in values.items()), ""]
    else:
        end = next((i for i in range(head + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        todo = dict(values)
        for i in range(head + 1, end):
            key = lines[i].split("=", 1)[0].strip()
            if key in todo:
                comment = lines[i].split("#", 1)[1] if "#" in lines[i] else None
                lines[i] = line(key, todo.pop(key)) + (f"  #{comment}" if comment is not None else "")
        while end > head + 1 and not lines[end - 1].strip():
            end -= 1
        lines[end:end] = [line(k, v) for k, v in todo.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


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
    values = {"box": [x, y, w, h], "threshold": threshold, "search": [sx, sy, ex - sx, ey - sy]}
    _set_entry(lib_dir / "templates.toml", name, values)


def capture_loop(capturer, label: str, out_dir: Path, count: int = 1, every: float = 1.0) -> list[Path]:
    paths = []
    for i in range(count):
        paths.append(save_frame(capturer.frame(), label, out_dir))
        if i + 1 < count:
            time.sleep(every)
    return paths
