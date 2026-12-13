import json
import os
import subprocess
from pathlib import Path

import pytest

from umabot.core.config import ConfigError, NotifyConfig, load_config
from umabot.supervisor.notify import (
    TOAST_PS,
    DiscordWebhook,
    Level,
    LogNotifier,
    Notifiers,
    WindowsToast,
    build_notifiers,
)


class Rec:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[tuple[str, str, Level]] = []
        self.fail = fail

    def notify(self, title: str, body: str, level: Level) -> None:
        self.calls.append((title, body, level))
        if self.fail:
            raise RuntimeError("boom")


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t


def test_toast_text_only_in_env() -> None:
    calls: list[tuple[list[str], dict[str, str]]] = []
    WindowsToast(run=lambda argv, env: calls.append((argv, env)) or 0).notify("Paused", '<b>"x"</b>', "pause")
    argv, env = calls[0]
    assert "<b>" not in " ".join(argv) and env["UMABOT_TOAST_BODY"] == '<b>"x"</b>'
    assert env["UMABOT_TOAST_TITLE"] == "Paused"
    assert argv[:4] == ["powershell", "-NoProfile", "-NonInteractive", "-Command"] and argv[4] == TOAST_PS


def test_toast_script_is_fixed_and_escapes_its_text() -> None:
    assert "$env:UMABOT_TOAST_TITLE" in TOAST_PS and "$env:UMABOT_TOAST_BODY" in TOAST_PS
    assert TOAST_PS.count("[System.Security.SecurityElement]::Escape(") == 2
    assert "WindowsPowerShell\\v1.0\\powershell.exe" in TOAST_PS  # Windows PowerShell's app id


def test_toast_drops_characters_an_environment_cannot_hold() -> None:
    calls: list[dict[str, str]] = []
    WindowsToast(run=lambda argv, env: calls.append(env) or 0).notify("a\x00b", "c" * 5000, "info")
    assert calls[0]["UMABOT_TOAST_TITLE"] == "ab" and len(calls[0]["UMABOT_TOAST_BODY"]) <= 1000


def test_toast_drops_terminal_colours_and_other_characters_xml_cannot_hold() -> None:
    # soak 2026-11-18: a body with the OCR library's colour code (ESC "[32m[INFO] ...") made the toast's LoadXml
    # fail (0xC00CE508): "windows toast failed: powershell exit 1", and the owner got no notification
    calls: list[dict[str, str]] = []
    body = "\x1b[32m[INFO] model\x1b[0m | bot: exit PAUSED\x07 (3)\tnext\nline"
    WindowsToast(run=lambda argv, env: calls.append(env) or 0).notify("Paused\x1b", body, "pause")
    assert calls[0]["UMABOT_TOAST_TITLE"] == "Paused"
    assert calls[0]["UMABOT_TOAST_BODY"] == "[INFO] model | bot: exit PAUSED (3)\tnext\nline"


def test_toast_failure_is_logged_not_raised() -> None:
    lines: list[str] = []

    def broken(argv: list[str], env: dict[str, str]) -> int:
        raise FileNotFoundError("powershell")

    WindowsToast(run=broken, log=lines.append).notify("t", "b", "info")
    WindowsToast(run=lambda argv, env: 1, log=lines.append).notify("t", "b", "info")
    assert len(lines) == 2 and all("toast" in ln for ln in lines)


@pytest.mark.slow
def test_toast_script_parses_in_windows_powershell() -> None:  # parse only: nothing is shown
    check = "$null = [ScriptBlock]::Create($env:UMABOT_TOAST_SCRIPT); 'parsed'"
    out = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", check],
        env={**os.environ, "UMABOT_TOAST_SCRIPT": TOAST_PS},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert out.returncode == 0 and "parsed" in out.stdout, out.stderr


def test_discord_posts_json_cut_to_2000() -> None:
    posts: list[tuple[str, bytes, float]] = []
    url = "https://discord.com/api/webhooks/1/abc"
    DiscordWebhook(url, post=lambda u, d, t: posts.append((u, d, t)) or 204).notify("Paused", "x" * 3000, "pause")
    u, data, timeout = posts[0]
    body = json.loads(data)
    assert u == url and timeout == 10.0
    assert body["content"].startswith("**Paused**\nxxx") and len(body["content"]) == 2000
    assert body["allowed_mentions"] == {"parse": []}  # text read off the screen can't ping anyone


def test_discord_failure_is_logged_not_raised() -> None:
    lines: list[str] = []

    def down(u: str, d: bytes, t: float) -> int:
        raise OSError("network down")

    DiscordWebhook("https://discord.com/api/webhooks/1/a", post=down, log=lines.append).notify("t", "b", "info")
    DiscordWebhook("https://discord.com/api/webhooks/1/a", post=lambda u, d, t: 500, log=lines.append).notify(
        "t", "b", "info"
    )
    assert len(lines) == 2


@pytest.mark.parametrize(
    "url", ["http://example.com/x", "https://example.com/api/webhooks/1", "http://discord.com/api/webhooks/1/a"]
)
def test_discord_url_must_be_a_webhook(tmp_path: Path, url: str) -> None:
    p = tmp_path / "c.yaml"
    p.write_text(f"notify:\n  discord_webhook: {url}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="discord_webhook"):
        load_config(p)


def test_discord_webhook_urls_accepted() -> None:
    for url in ("", "https://discord.com/api/webhooks/1/a", "https://discordapp.com/api/webhooks/1/a"):
        assert NotifyConfig(discord_webhook=url).discord_webhook == url


def test_log_notifier_appends_json_lines(tmp_path: Path) -> None:
    path = tmp_path / "run" / "notifications.jsonl"
    n = LogNotifier(path, clock=lambda: 12.5)
    n.notify("Paused", "carat dialog", "pause")
    n.notify("Restarted", "hang", "warning")
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()]
    assert rows == [
        {"t": 12.5, "level": "pause", "title": "Paused", "body": "carat dialog"},
        {"t": 12.5, "level": "warning", "title": "Restarted", "body": "hang"},
    ]


def test_same_message_not_repeated_within_600s() -> None:
    rec, clk = Rec(), FakeClock()
    n = Notifiers([rec], clock=clk.now)
    n.notify("Paused", "x", "pause")
    clk.t = 599.0
    n.notify("Paused", "x", "pause")
    n.notify("Paused", "y", "pause")  # different text: sent
    clk.t = 600.0
    n.notify("Paused", "x", "pause")
    assert [c[1] for c in rec.calls] == ["x", "y", "x"]


def test_one_failing_notifier_does_not_stop_others() -> None:
    bad, good = Rec(fail=True), Rec()
    lines: list[str] = []
    Notifiers([bad, good], log=lines.append).notify("t", "b", "warning")
    assert good.calls == [("t", "b", "warning")] and len(lines) == 1


def test_build_notifiers_from_config(tmp_path: Path) -> None:
    n = build_notifiers(NotifyConfig(windows=False), tmp_path)
    assert [type(i) for i in n.items] == [LogNotifier]
    n = build_notifiers(NotifyConfig(discord_webhook="https://discord.com/api/webhooks/1/a"), tmp_path)
    assert {type(i) for i in n.items} == {LogNotifier, WindowsToast, DiscordWebhook}
    assert n.repeat_after_s == 600.0


# --- E10: phone alerts (the webhook only from a git-ignored file; fake senders only) ---------------------------------

ROOT = Path(__file__).resolve().parents[2]


def test_secrets_come_from_the_local_file(tmp_path: Path) -> None:
    from umabot.supervisor.notify import load_notify_secrets

    p = tmp_path / "notify.local.yaml"
    p.write_text(
        "discord_webhook: https://discord.com/api/webhooks/1/abc\nntfy_url: https://ntfy.sh/my-topic\n",
        encoding="utf-8",
    )
    s = load_notify_secrets(p)
    assert s.discord_webhook == "https://discord.com/api/webhooks/1/abc" and s.ntfy_url == "https://ntfy.sh/my-topic"


def test_no_local_file_means_no_phone_channel(tmp_path: Path) -> None:
    from umabot.supervisor.notify import load_notify_secrets

    s = load_notify_secrets(tmp_path / "missing.yaml")
    assert s.discord_webhook == "" and s.ntfy_url == ""


@pytest.mark.parametrize(
    "text",
    [
        "discord_webhook: https://example.com/api/webhooks/1/a\n",
        "ntfy_url: http://ntfy.sh/topic\n",
        "ntfy_url: https://ntfy.sh/\n",
        "unknown_key: 1\n",
        "- not a mapping\n",
    ],
)
def test_a_bad_local_file_is_refused(tmp_path: Path, text: str) -> None:
    from umabot.supervisor.notify import load_notify_secrets

    p = tmp_path / "notify.local.yaml"
    p.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_notify_secrets(p)


def test_build_notifiers_adds_the_phone_channels_from_the_local_file(tmp_path: Path) -> None:
    from umabot.supervisor.notify import NotifySecrets, NtfyNotifier

    secrets = NotifySecrets(discord_webhook="https://discord.com/api/webhooks/1/a", ntfy_url="https://ntfy.sh/t")
    n = build_notifiers(NotifyConfig(windows=False), tmp_path, secrets=secrets)
    assert {type(i) for i in n.items} == {LogNotifier, DiscordWebhook, NtfyNotifier}


def test_build_notifiers_reads_the_local_file_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from umabot.supervisor import notify as notify_mod

    p = tmp_path / "notify.local.yaml"
    p.write_text("ntfy_url: https://ntfy.sh/t\n", encoding="utf-8")
    monkeypatch.setattr(notify_mod, "SECRETS_PATH", p)
    n = build_notifiers(NotifyConfig(windows=False), tmp_path)
    assert {type(i) for i in n.items} == {LogNotifier, notify_mod.NtfyNotifier}


def test_ntfy_posts_the_text_with_a_title_and_priority() -> None:
    from umabot.supervisor.notify import NtfyNotifier

    posts: list[tuple[str, bytes, dict[str, str]]] = []
    NtfyNotifier("https://ntfy.sh/t", post=lambda u, d, h, t: posts.append((u, d, h)) or 200).notify(
        "Umabot paused", "restart budget spent\nframe: C:/x.png", "pause"
    )
    url, data, headers = posts[0]
    assert url == "https://ntfy.sh/t" and data.decode("utf-8").startswith("restart budget spent")
    assert headers["Title"] == "Umabot paused" and headers["Priority"] == "high"


def test_ntfy_headers_stay_ascii() -> None:
    from umabot.supervisor.notify import NtfyNotifier

    posts: list[dict[str, str]] = []
    NtfyNotifier("https://ntfy.sh/t", post=lambda u, d, h, t: posts.append(h) or 200).notify(
        "[El☆Número 1] El Condor Pasa", "b", "info"
    )
    posts[0]["Title"].encode("ascii")  # an HTTP header can't carry ☆ or ú
    assert posts[0]["Priority"] == "low"


def test_ntfy_failure_is_logged_not_raised() -> None:
    from umabot.supervisor.notify import NtfyNotifier

    lines: list[str] = []

    def down(u: str, d: bytes, h: dict[str, str], t: float) -> int:
        raise OSError("network down")

    NtfyNotifier("https://ntfy.sh/t", post=down, log=lines.append).notify("t", "b", "warning")
    NtfyNotifier("https://ntfy.sh/t", post=lambda u, d, h, t: 500, log=lines.append).notify("t", "b", "warning")
    assert len(lines) == 2


def test_discord_attaches_the_paused_frame(tmp_path: Path) -> None:
    frame = tmp_path / "pause.png"
    frame.write_bytes(b"\x89PNG fake")
    files: list[tuple[bytes, str, bytes]] = []
    posts: list[bytes] = []
    hook = DiscordWebhook(
        "https://discord.com/api/webhooks/1/a",
        post=lambda u, d, t: posts.append(d) or 204,
        post_file=lambda u, d, name, blob, t: files.append((d, name, blob)) or 200,
    )
    hook.notify("Umabot paused", f"restart budget spent\nframe: {frame}", "pause")
    assert posts == [] and len(files) == 1
    payload, name, blob = files[0]
    assert name == "pause.png" and blob == b"\x89PNG fake"
    assert json.loads(payload)["content"].startswith("**Umabot paused**")


def test_discord_without_a_frame_file_posts_text(tmp_path: Path) -> None:
    files: list[object] = []
    posts: list[bytes] = []
    hook = DiscordWebhook(
        "https://discord.com/api/webhooks/1/a",
        post=lambda u, d, t: posts.append(d) or 204,
        post_file=lambda u, d, name, blob, t: files.append(name) or 200,
    )
    hook.notify("Umabot paused", f"x\nframe: {tmp_path / 'gone.png'}", "pause")
    assert files == [] and len(posts) == 1


def test_no_tracked_config_holds_a_webhook_url() -> None:
    """Never commit a URL: the tracked configs keep discord_webhook empty; the URL lives in the git-ignored
    config/notify.local.yaml."""
    for p in (ROOT / "config").rglob("*.yaml"):
        if p.name in {"notify.local.yaml", "app_live.yaml", "app_dry.yaml"}:
            continue  # git-ignored
        text = p.read_text(encoding="utf-8")
        assert "discord.com/api/webhooks/" not in text.replace("https://discord.com/api/webhooks/...", ""), p
        assert "ntfy.sh/" not in text, p


def test_the_local_secrets_file_is_git_ignored() -> None:
    assert "config/notify.local.yaml" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_a_webhook_in_the_tracked_config_still_works_but_warns(tmp_path: Path) -> None:
    lines: list[str] = []
    from umabot.supervisor.notify import NotifySecrets

    n = build_notifiers(
        NotifyConfig(windows=False, discord_webhook="https://discord.com/api/webhooks/1/a"),
        tmp_path,
        log=lines.append,
        secrets=NotifySecrets(),
    )
    assert DiscordWebhook in {type(i) for i in n.items}
    assert any("notify.local.yaml" in line for line in lines)
