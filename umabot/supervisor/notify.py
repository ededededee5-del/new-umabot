"""Tell the owner (design §7 call 2; plan M3, call 9): a Windows toast, `<run>/notifications.jsonl`, and the phone
channels (E10): a Discord webhook and/or an ntfy topic, only when the owner puts their URL in the git-ignored
`config/notify.local.yaml` (never in git; a webhook still found in the tracked config works, with a warning to move
it). A pause notification's `frame: <path>` line is sent to Discord as the picture itself.

The toast runs one fixed PowerShell script (`TOAST_PS`). Title and body never touch a command line: they travel in
environment variables and are XML-escaped inside the script, so text read off the screen can't inject anything.
No notifier ever raises: a failed notification is logged and the bot carries on.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import yaml

from umabot.core.config import DISCORD_WEBHOOK_PREFIXES, ROOT, NotifyConfig

Level = Literal["info", "warning", "pause"]
ENV_TITLE, ENV_BODY = "UMABOT_TOAST_TITLE", "UMABOT_TOAST_BODY"
TOAST_MAX_CHARS = 1000  # per field: a toast shows far less, and an environment variable has a size limit
DISCORD_MAX_CHARS = 2000  # Discord's message limit
DISCORD_MAX_FILE = 8 * 1024 * 1024  # Discord's attachment limit without boosts
NTFY_MAX_CHARS = 4000  # ntfy's message limit is 4,096 bytes
SECRETS_PATH = ROOT / "config" / "notify.local.yaml"  # git-ignored: the phone channels' URLs (E10)
NTFY_PRIORITY: dict[str, str] = {"pause": "high", "warning": "default", "info": "low"}
_FRAME = re.compile(r"^frame: (?P<path>.+)$", re.MULTILINE)
_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"  # Windows PowerShell
# Single quotes only, one statement per line: nothing here depends on how the command line is quoted.
TOAST_PS = "\n".join(
    [
        "$ErrorActionPreference = 'Stop'",
        "$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
        "ContentType = WindowsRuntime]",
        "$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]",
        "$title = [System.Security.SecurityElement]::Escape($env:UMABOT_TOAST_TITLE)",
        "$body = [System.Security.SecurityElement]::Escape($env:UMABOT_TOAST_BODY)",
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument",
        "$xml.LoadXml('<toast><visual><binding template=''ToastGeneric''><text>' + $title + '</text><text>' + $body"
        " + '</text></binding></visual></toast>')",
        "$toast = New-Object Windows.UI.Notifications.ToastNotification $xml",
        f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{_APP_ID}').Show($toast)",
    ]
)


class Notifier(Protocol):
    def notify(self, title: str, body: str, level: Level) -> None: ...


def run_powershell(argv: list[str], env: dict[str, str]) -> int:
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    done = subprocess.run(
        argv, env={**os.environ, **env}, capture_output=True, timeout=30, check=False, creationflags=no_window
    )
    return done.returncode


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")  # a terminal colour or cursor code
_NOT_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # XML 1.0 takes no control character but tab, LF and CR


def _env_text(s: str) -> str:
    """Text a toast can show: no terminal codes and nothing XML refuses (soak 2026-11-18: an OCR library's colour code
    in a body made the script's LoadXml fail, so that notification never showed), and no longer than the limit."""
    return _NOT_XML.sub("", _ANSI.sub("", s))[:TOAST_MAX_CHARS]


class WindowsToast:
    def __init__(
        self,
        run: Callable[[list[str], dict[str, str]], int] = run_powershell,
        log: Callable[[str], None] = print,
    ) -> None:
        self.run = run
        self.log = log

    def notify(self, title: str, body: str, level: Level) -> None:
        argv = ["powershell", "-NoProfile", "-NonInteractive", "-Command", TOAST_PS]
        try:
            code = self.run(argv, {ENV_TITLE: _env_text(title), ENV_BODY: _env_text(body)})
        except Exception as e:  # powershell missing, timed out, ...
            self.log(f"windows toast failed: {e}")
            return
        if code != 0:
            self.log(f"windows toast failed: powershell exit {code}")


def post_json(url: str, data: bytes, timeout_s: float) -> int:
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # the URL is the owner's https webhook (config)
        return int(resp.status)


def post_multipart(url: str, payload: bytes, filename: str, blob: bytes, timeout_s: float) -> int:
    """A Discord webhook post with one file: `payload_json` and `files[0]` as multipart/form-data."""
    boundary = "umabot" + os.urandom(12).hex()
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "frame.png"
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
        "Content-Type: application/json\r\n\r\n".encode(),
        payload,
        f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="files[0]"; filename="{safe}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n".encode(),
        blob,
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    req = urllib.request.Request(url, data=b"".join(parts), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # the owner's https webhook (notify.local.yaml)
        return int(resp.status)


def post_headers(url: str, data: bytes, headers: dict[str, str], timeout_s: float) -> int:
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # the owner's https ntfy topic (notify.local.yaml)
        return int(resp.status)


def frame_in(body: str) -> Path | None:
    """The saved frame a pause notification names (`frame: <path>`), when that file exists and is small enough."""
    m = _FRAME.search(body)
    if m is None:
        return None
    path = Path(m.group("path").strip())
    try:
        return path if path.is_file() and path.stat().st_size <= DISCORD_MAX_FILE else None
    except OSError:
        return None


class DiscordWebhook:
    def __init__(
        self,
        url: str,
        post: Callable[[str, bytes, float], int] = post_json,
        timeout_s: float = 10.0,
        log: Callable[[str], None] = print,
        post_file: Callable[[str, bytes, str, bytes, float], int] = post_multipart,
    ) -> None:
        self.url = url
        self.post = post
        self.post_file = post_file
        self.timeout_s = timeout_s
        self.log = log

    def notify(self, title: str, body: str, level: Level) -> None:
        content = f"**{title}**\n{body}"[:DISCORD_MAX_CHARS]
        data = json.dumps({"content": content, "allowed_mentions": {"parse": []}}).encode("utf-8")
        frame = frame_in(body)
        try:
            if frame is not None:
                code = self.post_file(self.url, data, frame.name, frame.read_bytes(), self.timeout_s)
            else:
                code = self.post(self.url, data, self.timeout_s)
        except Exception as e:
            self.log(f"discord webhook failed: {e}")
            return
        if not 200 <= code < 300:
            self.log(f"discord webhook failed: HTTP {code}")


def _ascii(s: str) -> str:
    """Header-safe text: an HTTP header carries latin-1 at best; ntfy titles go plain ASCII (accents dropped)."""
    import unicodedata

    flat = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[\x00-\x1f\x7f]", " ", flat).strip()[:200] or "Umabot"


class NtfyNotifier:
    """ntfy (https://ntfy.sh or the owner's own server): the body as the message, the title and a priority (a pause
    is high, so it rings on the phone at night) in headers."""

    def __init__(
        self,
        url: str,
        post: Callable[[str, bytes, dict[str, str], float], int] = post_headers,
        timeout_s: float = 10.0,
        log: Callable[[str], None] = print,
    ) -> None:
        self.url = url
        self.post = post
        self.timeout_s = timeout_s
        self.log = log

    def notify(self, title: str, body: str, level: Level) -> None:
        headers = {"Title": _ascii(title), "Priority": NTFY_PRIORITY.get(level, "default"), "Tags": f"umabot,{level}"}
        data = _NOT_XML.sub("", _ANSI.sub("", body)).encode("utf-8")[:NTFY_MAX_CHARS]
        try:
            code = self.post(self.url, data, headers, self.timeout_s)
        except Exception as e:
            self.log(f"ntfy failed: {e}")
            return
        if not 200 <= code < 300:
            self.log(f"ntfy failed: HTTP {code}")


@dataclass(frozen=True)
class NotifySecrets:
    discord_webhook: str = ""
    ntfy_url: str = ""


def load_notify_secrets(path: Path | None = None) -> NotifySecrets:
    """The phone channels' URLs from the git-ignored local file; empty when it doesn't exist. Raises ValueError on a
    file that is there but wrong (a typo must not silently turn the phone alerts off)."""
    path = SECRETS_PATH if path is None else path
    if not path.exists():
        return NotifySecrets()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: expected keys discord_webhook and/or ntfy_url")
    unknown = set(raw) - {"discord_webhook", "ntfy_url"}
    if unknown:
        raise ValueError(f"{path}: unknown keys {sorted(unknown)} (only discord_webhook and ntfy_url)")
    hook = str(raw.get("discord_webhook") or "").strip()
    ntfy = str(raw.get("ntfy_url") or "").strip()
    if hook and not hook.startswith(DISCORD_WEBHOOK_PREFIXES):
        raise ValueError(f"{path}: discord_webhook must start with {' or '.join(DISCORD_WEBHOOK_PREFIXES)}")
    if ntfy and not re.fullmatch(r"https://[^/\s]+/[^/\s]+", ntfy):
        raise ValueError(f"{path}: ntfy_url must be https://<server>/<topic>")
    return NotifySecrets(discord_webhook=hook, ntfy_url=ntfy)


class LogNotifier:
    """`<run>/notifications.jsonl`: what the desktop app reads (M10)."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self.path = path
        self.clock = clock

    def notify(self, title: str, body: str, level: Level) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"t": self.clock(), "level": level, "title": title, "body": body})
        with self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")


class Notifiers:
    """Fans out to every notifier; the same (title, body) at most once per `repeat_after_s`."""

    def __init__(
        self,
        items: Sequence[Notifier],
        clock: Callable[[], float] = time.monotonic,
        repeat_after_s: float = 600.0,
        log: Callable[[str], None] = print,
    ) -> None:
        self.items = list(items)
        self.clock = clock
        self.repeat_after_s = repeat_after_s
        self.log = log
        self._sent: dict[tuple[str, str], float] = {}

    def notify(self, title: str, body: str, level: Level) -> None:
        now = self.clock()
        last = self._sent.get((title, body))
        if last is not None and now - last < self.repeat_after_s:
            return
        self._sent[(title, body)] = now
        for n in self.items:
            try:
                n.notify(title, body, level)
            except Exception as e:
                self.log(f"notification through {type(n).__name__} failed: {e}")


def build_notifiers(
    cfg: NotifyConfig, run_dir: Path, log: Callable[[str], None] = print, secrets: NotifySecrets | None = None
) -> Notifiers:
    """The run's notifiers. `secrets` defaults to `config/notify.local.yaml`; a bad local file is logged and the phone
    channels stay off (the bot still runs, with toasts and the log)."""
    items: list[Notifier] = [LogNotifier(run_dir / "notifications.jsonl")]
    if cfg.windows:
        items.append(WindowsToast(log=log))
    if secrets is None:
        try:
            secrets = load_notify_secrets()
        except (OSError, ValueError, yaml.YAMLError) as e:
            log(f"phone alerts off: {e}")
            secrets = NotifySecrets()
    hook = secrets.discord_webhook
    if cfg.discord_webhook:
        log("notify.discord_webhook is in a tracked config: move it to config/notify.local.yaml (git-ignored)")
        hook = hook or cfg.discord_webhook
    if hook:
        items.append(DiscordWebhook(hook, log=log))
    if secrets.ntfy_url:
        items.append(NtfyNotifier(secrets.ntfy_url, log=log))
    return Notifiers(items, repeat_after_s=cfg.repeat_after_s, log=log)
