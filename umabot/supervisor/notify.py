"""Tell the owner (design §7 call 2; plan M3, call 9): a Windows toast, `<run>/notifications.jsonl`, and a Discord
webhook only when the owner pastes its URL into the config.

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
from pathlib import Path
from typing import Literal, Protocol

from umabot.core.config import NotifyConfig

Level = Literal["info", "warning", "pause"]
ENV_TITLE, ENV_BODY = "UMABOT_TOAST_TITLE", "UMABOT_TOAST_BODY"
TOAST_MAX_CHARS = 1000  # per field: a toast shows far less, and an environment variable has a size limit
DISCORD_MAX_CHARS = 2000  # Discord's message limit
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


class DiscordWebhook:
    def __init__(
        self,
        url: str,
        post: Callable[[str, bytes, float], int] = post_json,
        timeout_s: float = 10.0,
        log: Callable[[str], None] = print,
    ) -> None:
        self.url = url
        self.post = post
        self.timeout_s = timeout_s
        self.log = log

    def notify(self, title: str, body: str, level: Level) -> None:
        content = f"**{title}**\n{body}"[:DISCORD_MAX_CHARS]
        data = json.dumps({"content": content, "allowed_mentions": {"parse": []}}).encode("utf-8")
        try:
            code = self.post(self.url, data, self.timeout_s)
        except Exception as e:
            self.log(f"discord webhook failed: {e}")
            return
        if not 200 <= code < 300:
            self.log(f"discord webhook failed: HTTP {code}")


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


def build_notifiers(cfg: NotifyConfig, run_dir: Path, log: Callable[[str], None] = print) -> Notifiers:
    items: list[Notifier] = [LogNotifier(run_dir / "notifications.jsonl")]
    if cfg.windows:
        items.append(WindowsToast(log=log))
    if cfg.discord_webhook:
        items.append(DiscordWebhook(cfg.discord_webhook, log=log))
    return Notifiers(items, repeat_after_s=cfg.repeat_after_s, log=log)
