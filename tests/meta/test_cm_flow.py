"""M9 offline: the Champions Meeting screen flow is declared but unverified, so its only answer is pause."""

from __future__ import annotations

from pathlib import Path

import pytest
from rapidfuzz import fuzz

from umabot.meta.cm.flow import CMFlow, FlowError, Pause
from umabot.navigation.dialogs import MATCH_MIN, DialogRegistry
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / "config" / "cm" / "flow.yaml"


@pytest.fixture(scope="module")
def flow() -> CMFlow:
    return CMFlow.load(FLOW)


def test_flow_covers_register_entries_and_rewards(flow: CMFlow) -> None:
    ids = [s.id for s in flow.steps]
    for need in (
        "open_cm",
        "register_team",
        "confirm_registration",
        "enter_round",
        "confirm_entry",
        "race_result",
        "claim_rewards",
    ):
        assert need in ids
    assert ids.index("register_team") < ids.index("enter_round") < ids.index("claim_rewards")


def test_every_step_is_unverified_and_pauses(flow: CMFlow) -> None:
    assert flow.steps
    assert all(not s.verified and s.action == "pause" for s in flow.steps)


@pytest.mark.parametrize("screen", ["cm_top", "cm_team_edit", "home", "something_new"])
def test_runner_answers_pause_with_the_frame_to_capture(flow: CMFlow, screen: str) -> None:
    out = flow.next(screen)
    assert isinstance(out, Pause)
    assert out.capture  # what the PC session must capture to unlock this step
    assert "unverified" in out.reason or "unknown" in out.reason


def test_capture_list_names_every_screen(flow: CMFlow) -> None:
    caps = flow.capture_list()
    assert len(caps) == len({s.screen for s in flow.steps})
    assert any("carat" in c.lower() for c in caps)  # the entry dialog's carat check is called out


def test_a_tapping_step_without_a_frame_is_refused(tmp_path: Path) -> None:
    p = tmp_path / "flow.yaml"
    p.write_text(
        "steps:\n  - {id: x, screen: cm_top, does: tap, capture: a frame, action: tap, verified: false}\n",
        encoding="utf-8",
    )
    with pytest.raises(FlowError, match="unverified"):
        CMFlow.load(p)


def test_a_verified_step_is_refused_until_the_runner_supports_it(tmp_path: Path) -> None:
    p = tmp_path / "flow.yaml"
    p.write_text(
        "steps:\n  - {id: x, screen: cm_top, does: tap, capture: a frame, action: pause, verified: true}\n",
        encoding="utf-8",
    )
    with pytest.raises(FlowError, match="verified"):
        CMFlow.load(p)


def test_cm_dialogs_are_registered_unverified_and_pause() -> None:
    lib = TemplateLibrary(ROOT / "assets" / "templates")
    reg = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", lib.names(), log=lambda s: None)
    cm = [s for s in reg.specs if s.id.startswith("cm_")]
    assert {s.id for s in cm} >= {"cm_register_confirm", "cm_entry_confirm", "cm_league_select", "cm_rewards"}
    assert all(not s.verified and s.action == "pause" and s.kind == "stop" for s in cm)


def test_cm_titles_collide_with_no_other_dialog() -> None:
    # Two entries matching one title read means neither is named, and the navigator Escapes: keep CM titles apart.
    lib = TemplateLibrary(ROOT / "assets" / "templates")
    reg = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", lib.names(), log=lambda s: None)
    titles = [(s.id, t.lower()) for s in reg.specs for t in s.title]
    for cid, ct in ((i, t) for i, t in titles if i.startswith("cm_")):
        for oid, ot in titles:
            if oid != cid:
                assert fuzz.ratio(ct, ot) < MATCH_MIN, (cid, ct, oid, ot)
