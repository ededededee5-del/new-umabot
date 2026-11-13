"""Files the owner chooses for the app (backgrounds, icon), copied into the app's own data folder."""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

PICTURE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
ANIMATED_EXT = {".gif", ".webp", ".mp4", ".webm"}
ICON_EXT = {".png", ".jpg", ".jpeg", ".ico"}
MAX_BACKGROUND_BYTES = 200 * 1024 * 1024
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
WEB_DIR = Path(__file__).resolve().parent / "web"


class AssetError(Exception):
    """A chosen file can't be used (wrong type, too big, missing)."""


def data_dir() -> Path:
    override = os.environ.get("UMABOT_DATA_DIR")
    base = Path(override) if override else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Umabot"
    base.mkdir(parents=True, exist_ok=True)
    return base


def user_web_dir() -> Path:
    """Folder inside the page's own served directory for the owner's files (pywebview's server is 127.0.0.1 only)."""
    d = data_dir() / "web_user" if os.environ.get("UMABOT_DATA_DIR") else WEB_DIR / "user"
    d.mkdir(parents=True, exist_ok=True)
    return d


def background_url(path: Path | str | None) -> str | None:
    """URL the page uses for a stored background, or None if it isn't one of ours or is gone."""
    if not path:
        return None
    p = Path(path)
    return f"user/backgrounds/{p.name}" if p.parent == user_web_dir() / "backgrounds" and p.exists() else None


def _check_file(src: Path, allowed: set[str], max_bytes: int | None = None) -> str:
    src = Path(src)
    if not src.is_file():
        raise AssetError(f"File not found: {src.name}")
    ext = src.suffix.lower()
    if ext not in allowed:
        raise AssetError(f"{src.name}: use one of {', '.join(sorted(allowed))}")
    if max_bytes is not None and src.stat().st_size > max_bytes:
        raise AssetError(f"{src.name} is too large (limit {max_bytes // (1024 * 1024)} MB)")
    return ext


def import_background(src: Path, kind: str) -> Path:
    if kind not in ("picture", "gif"):
        raise AssetError(f"Unknown background kind: {kind}")
    ext = _check_file(src, PICTURE_EXT if kind == "picture" else ANIMATED_EXT, MAX_BACKGROUND_BYTES)
    try:
        digest = hashlib.sha1(Path(src).read_bytes()).hexdigest()[:12]
        out_dir = user_web_dir() / "backgrounds"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{digest}{ext}"
        if not out.exists():
            shutil.copyfile(src, out)
    except OSError as e:
        raise AssetError(f"Couldn't copy {Path(src).name}: {e.strerror or e}") from e
    return out


def _square(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    side = max(im.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    return canvas.resize((256, 256), Image.LANCZOS)


def import_icon(src: Path) -> Path:
    _check_file(src, ICON_EXT, 20 * 1024 * 1024)
    try:
        with Image.open(src) as im:
            square = _square(im)
    except (OSError, Image.DecompressionBombError) as e:
        raise AssetError(f"{Path(src).name} is not a readable image") from e
    out_dir = data_dir() / "icons"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "app.ico"
    square.save(out, sizes=ICO_SIZES)
    square.save(user_web_dir() / "icon.png")  # preview for the Settings page
    return out


def _draw_default_icon(accent=(74, 222, 128)) -> Image.Image:
    """Original Umabot mark: a white horseshoe with a leaf, on a dark rounded square."""
    s = 256
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, s - 8, s - 8), radius=56, fill=(17, 17, 19, 255))
    w = 26
    d.arc((60, 52, 196, 188), start=180, end=360, fill=(244, 244, 245, 255), width=w)
    d.line((73, 120, 73, 214), fill=(244, 244, 245, 255), width=w)
    d.line((183, 120, 183, 214), fill=(244, 244, 245, 255), width=w)
    d.polygon([(128, 104), (150, 62), (196, 40), (176, 84)], fill=accent + (255,))
    return im


def default_icon_path() -> Path:
    out = WEB_DIR / "icon.ico"
    if not out.exists():
        WEB_DIR.mkdir(parents=True, exist_ok=True)
        _draw_default_icon().save(out, sizes=ICO_SIZES)
    return out


def create_shortcut(target: str, args: str, icon: Path, workdir: str, name: str = "Umabot") -> Path:
    import win32com.client

    desktop = Path(os.path.join(os.environ["USERPROFILE"], "Desktop"))
    lnk = desktop / f"{name}.lnk"
    sc = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(lnk))
    sc.TargetPath = target
    sc.Arguments = args
    sc.WorkingDirectory = workdir
    sc.IconLocation = str(icon)
    sc.Save()
    return lnk


def apply_window_icon(hwnd: int, icon: Path) -> None:
    import win32con
    import win32gui

    flags = win32con.LR_LOADFROMFILE
    big = win32gui.LoadImage(0, str(icon), win32con.IMAGE_ICON, 256, 256, flags)
    small = win32gui.LoadImage(0, str(icon), win32con.IMAGE_ICON, 32, 32, flags)
    win32gui.SendMessage(hwnd, win32con.WM_SETICON, win32con.ICON_BIG, big)
    win32gui.SendMessage(hwnd, win32con.WM_SETICON, win32con.ICON_SMALL, small)
