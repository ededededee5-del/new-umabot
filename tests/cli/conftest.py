"""E12 (2026-12-13): the PC hygiene probe (powercfg, registry, windows) is replaced by an all-unknown reading, so the
loop and checkup tests see no machine findings and run no `powercfg` (`@pytest.mark.real_hygiene` keeps the real one).

E10 (2026-12-13): no test here may read the owner's git-ignored `config/notify.local.yaml` (a test run would ping
their phone): the phone channels' file points at a path that doesn't exist.

E9 (2026-12-13): live commands need the owner's one-run approval token (umabot/supervisor/approval.py). The tests in
this folder that predate the gate are about other things (the lock, the loop, recovery), so the gate is bypassed for
them; `tests/cli/test_live_approval.py` and `tests/supervisor/test_approval.py` test the real gate
(`@pytest.mark.real_approval`)."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _live_approved(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("real_approval") is not None:
        return
    from umabot.cli import main as cli

    monkeypatch.setattr(cli, "require_live_approval", lambda: None)


@pytest.fixture(autouse=True)
def _no_phone(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory) -> None:
    from umabot.supervisor import notify

    monkeypatch.setattr(notify, "SECRETS_PATH", tmp_path_factory.getbasetemp() / "no-notify.local.yaml")


@pytest.fixture(autouse=True)
def _no_hygiene_probe(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("real_hygiene") is not None:
        return
    from umabot.supervisor import hygiene

    monkeypatch.setattr(hygiene, "probe", lambda *a, **k: hygiene.HygieneStatus())
