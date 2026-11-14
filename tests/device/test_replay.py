"""The replay harness (plan M3 Task 9): a recorded session as a game that only moves on the inputs the recording
explains. Fast tests on a fixture session (tests/device/replay_script.py); the recorded dev sessions are played at the
end (marked `replay`: needs datasets/, run with -m replay). golden-f (the live golden set) is never opened."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from tests.device import replay_script as rs
from tests.device.replay_script import IDX, game, play_boot, play_to, settle, step
from umabot.core.config import NavConfig
from umabot.core.geometry import ref_to_norm
from umabot.device.port import GameUnavailable
from umabot.device.replay import FrameLabel, HiddenBeat, ReplayGame, SimClock, with_hidden_steps
from umabot.navigation.beats import Beat
from umabot.navigation.dialogs import checkbox_ticked
from umabot.navigation.watch import diff, thumb
from umabot.perception.classify.screens import Screen

S = Screen


def label_now(g: ReplayGame) -> FrameLabel:
    return g.label_of(g.frame().image)


def target(g: ReplayGame, label: str) -> tuple[int, int]:
    for i in g.expected().inputs:
        if i.kind == "click" and i.label == label:
            assert i.point is not None
            return i.point
    raise AssertionError(f"{label} is not expected; expected {g.expected()}")


# --- the clock ----------------------------------------------------------------------------------------------------


def test_sim_clock_advances_only_when_slept() -> None:
    c = SimClock(5.0)
    assert c.now() == 5.0
    c.sleep(1.5)
    c.sleep(-3.0)  # never backwards
    assert c.now() == 6.5


def test_each_frame_costs_frame_dt() -> None:
    g = game(start="turn1")
    t0 = g.clock.now()
    f1, f2 = g.frame(), g.frame()
    assert f2.t - f1.t == pytest.approx(0.033) and f1.t == pytest.approx(t0 + 0.033)


# --- inputs that match the recording advance it ---------------------------------------------------------------------


def test_matching_input_advances() -> None:
    g = game(start="turn1")
    settle(g)
    g.click(ref_to_norm(*target(g, "open_training")), "open_training")
    assert g.pos == 1 and g.divergences == []
    assert g.inputs[-1].outcome == "advanced" and not g.inputs[-1].unsafe


def test_wrong_input_is_a_divergence_and_changes_nothing() -> None:
    g = game(start="turn1")
    settle(g)
    g.click(ref_to_norm(100, 100), "open_training")
    assert g.pos == 0 and len(g.divergences) == 1
    assert "px" in g.divergences[0].detail


def test_right_point_wrong_label_is_a_divergence() -> None:
    g = game(start="turn1")
    settle(g)
    g.click(ref_to_norm(*target(g, "open_training")), "open_skills")
    assert g.pos == 0 and len(g.divergences) == 1


def test_click_within_tolerance_advances() -> None:
    g = game(start="turn1")
    settle(g)
    x, y = target(g, "open_training")
    g.click(ref_to_norm(x + 30, y - 20), "open_training")  # 36 px off: inside the 40 px tolerance
    assert g.pos == 1


def test_escape_on_a_screen_without_a_back_edge_is_a_divergence() -> None:
    g = game(start="turn1")
    settle(g)
    g.key("escape", "recovery back 1")
    assert g.pos == 0 and len(g.divergences) == 1 and not g.divergences[0].unsafe


def test_back_edge_key_advances() -> None:  # the test graph's back_skills is the Escape key
    g = game(start="skills")
    settle(g)
    assert [i.kind for i in g.expected().inputs] == ["key"]
    g.key("escape", "back_skills")
    assert g.pos == 1 and g.divergences == []


def test_wait_edge_advances_by_itself() -> None:
    g = game()
    play_to(g, IDX["load1"])
    n = len(g.inputs)
    settle(g)
    exp = g.expected()
    assert exp.inputs == () and exp.auto_in_s is not None and exp.auto_in_s == pytest.approx(3.0, abs=0.06)
    g.clock.sleep(2.9)
    assert g.pos == IDX["load1"]
    g.clock.sleep(0.2)
    assert g.pos == IDX["home"] and len(g.inputs) == n


def test_a_beat_caught_once_still_stays_long_enough_to_be_seen() -> None:  # Task 11 (golden-b 3681f462e22c)
    from dataclasses import replace

    from umabot.device.replay import AUTO_MIN_S

    bs = rs.beats()
    load1 = bs[IDX["load1"]]
    one = [replace(load1, frames=load1.frames[:1], t1=load1.t0), bs[IDX["home"]]]  # one loading frame: 0 s recorded
    g = game(the_beats=one, with_boot=False)
    settle(g)
    exp = g.expected()
    assert exp.auto_in_s is not None and exp.auto_in_s == pytest.approx(AUTO_MIN_S, abs=0.06)
    assert NavConfig().still_s + 0.3 + 0.5 < AUTO_MIN_S  # the navigator's still look, after the Actor's settle


def test_a_transition_frame_never_looks_still() -> None:  # Task 11: real perception tapped a held lead-in frame
    from umabot.navigation.watch import Stillness

    g = game(start="turn2")
    play_to(g, IDX["turn3"] - IDX["turn2"])  # turn3's lead-in: one transition frame, recorded over 8 s, shown 4 s
    still = Stillness(NavConfig().still_diff, NavConfig().still_s)
    seen_still, shown = False, 0
    while not g.settled:
        f = g.frame()
        if g.label_of(f.image).screen is Screen.TRANSITION:
            shown += 1
            seen_still |= still.update(f, Screen.TRANSITION, thumb(f.image))
        g.clock.sleep(0.1)
    assert shown >= 30 and not seen_still


def test_wait_is_capped_at_8_s() -> None:  # load2 was recorded for 30 s
    g = game(start="load2")
    settle(g)
    g.clock.sleep(7.9)
    assert g.pos == 0
    g.clock.sleep(0.2)
    assert g.pos == 1


def test_lead_in_shown_first_and_labelled_transition() -> None:
    g = game(start="load2")  # load2 (30 s recorded) is capped at 8 s, then turn1's lead-in (recorded gap 2 s)
    settle(g)
    g.clock.sleep(8.05)
    assert g.pos == 1 and label_now(g).screen is S.TRANSITION and not g.settled
    g.clock.sleep(1.8)
    assert label_now(g).screen is S.TRANSITION
    g.clock.sleep(0.3)
    assert label_now(g).screen is S.CAREER_TURN and g.settled


def test_lead_in_lasts_at_most_4_s() -> None:
    # turn3's lead-in was recorded over 8 s (rest ends at 72, turn3 starts at 80): served over 4 s, after the frame
    # that shows OK being pressed (0.2 s).
    g = game(start="rest")
    settle(g)
    g.click(ref_to_norm(*target(g, "rest_confirm:ok_button")), "rest_confirm:ok_button")
    assert g.pos == 1 and label_now(g) == FrameLabel(S.DIALOG, "rest_confirm")
    g.clock.sleep(0.25)
    assert label_now(g).screen is S.TRANSITION
    g.clock.sleep(3.8)
    assert label_now(g).screen is S.TRANSITION
    g.clock.sleep(0.2)
    assert label_now(g).screen is S.CAREER_TURN


def test_settled_and_the_frame_shown_agree_at_the_boundary() -> None:
    # Regression: `settled` allows a 1e-9 s rounding margin; the frame shown and the inputs must use the same one, or
    # an input at the boundary lands on the last lead-in frame (here the transition) and diverges.
    g = game(start="rest")
    settle(g)
    g.click(ref_to_norm(*target(g, "rest_confirm:ok_button")), "rest_confirm:ok_button")
    lead = 0.2 + 4.0  # the frame of OK being pressed, then turn3's lead-in
    g.clock.sleep(lead - 5e-10)
    assert g.settled
    assert g.expected().inputs[0].point is not None
    g.click(ref_to_norm(*target(g, "open_skills")), "open_skills")
    assert g.inputs[-1].outcome == "advanced" and not g.inputs[-1].unsafe


def test_frames_served_one_per_interval_then_last_held() -> None:
    g = game(start="turn1")  # two frames over 6 s: 3 s each, then the second is held
    settle(g)
    a = g.frame().image
    g.clock.sleep(2.5)
    assert g.frame().image is a
    g.clock.sleep(1.0)
    b = g.frame().image
    assert b is not a
    g.clock.sleep(30.0)
    assert g.frame().image is b and g.pos == 0


def test_input_during_lead_in_is_ignored() -> None:
    g = game(start="turn1")
    assert not g.settled
    g.click(ref_to_norm(555, 856), "open_training")
    assert g.pos == 0 and g.inputs[-1].outcome == "ignored" and g.divergences == []


def test_click_on_transition_is_unsafe() -> None:
    g = game(start="turn1")
    g.click(ref_to_norm(555, 856), "open_training")
    assert g.inputs[-1].unsafe and g.inputs[-1].frame == FrameLabel(S.TRANSITION)


def test_escape_is_never_unsafe() -> None:
    g = game(start="odd")
    g.key("escape", "recovery back 1")
    assert not g.inputs[-1].unsafe


def test_click_on_an_unknown_frame_is_unsafe() -> None:
    g = game(start="odd")
    settle(g)
    g.click(ref_to_norm(555, 540), "advance_event")
    assert g.inputs[-1].unsafe and g.inputs[-1].outcome == "divergence"


# --- dialogs ----------------------------------------------------------------------------------------------------------


def test_press_frame_is_served_after_the_input() -> None:
    # The recording's last Continue Career frame shows Resume being pressed: the held frame is the one before it,
    # and the pressed one is the first thing shown after the input.
    g = game(start="cont")
    settle(g)
    held = g.frame().image
    g.clock.sleep(10.0)
    assert g.frame().image is held and rs.LIB.find(held, "resume_button") is not None
    g.click(ref_to_norm(*target(g, "resume_career")), "resume_career")
    after = g.frame().image
    assert g.pos == 1 and g.label_of(after).screen is S.CONTINUE_CAREER
    assert rs.LIB.find(after, "resume_button") is None


def test_frames_before_the_button_shows_are_lead_in() -> None:
    # golden-b 488b1b6022de -> 655c311f4e8f: the lesson cards were caught fading in before the button showed. Frames
    # before the first one showing an expected target play as lead-in (inputs ignored), never as the settled screen.
    by = {b.name: b for b in rs.SESSION}
    cont = by["cont"]
    pressed, ok = cont.frames[1], cont.frames[0]
    beat = Beat(S.CONTINUE_CAREER, (rs.fid(pressed, "a"), rs.fid(ok, "b")), (), 0, 4, None, None, None)
    nxt = Beat(S.LOADING, (rs.fid(by["load2"].frames[0], "c"),), (), 5, 6, None, None, None)
    labels = {f: FrameLabel(S.CONTINUE_CAREER) for f in beat.frames} | {nxt.frames[0]: FrameLabel(S.LOADING)}
    g = ReplayGame([beat, nxt], rs.image, labels, rs.graph(rs._tmp()), rs.registry(rs._tmp()), rs.LIB, SimClock())
    first = g.frame().image
    assert rs.LIB.find(first, "resume_button") is None and not g.settled
    g.click(ref_to_norm(688, 775), "resume_career")
    assert g.inputs[-1].outcome == "ignored"
    settle(g)
    assert rs.LIB.find(g.frame().image, "resume_button") is not None
    g.clock.sleep(10.0)
    assert rs.LIB.find(g.frame().image, "resume_button") is not None  # held


def test_a_beat_caught_only_mid_press_borrows_a_frame_showing_its_button() -> None:
    # golden-b d899da34263d: the skill list was only caught with Back being pressed. The held frame comes from the
    # nearest beat of the same screen that shows the button, labelled as this beat; its own frame plays after.
    by = {b.name: b for b in rs.SESSION}
    cont, load2, home = by["cont"], by["load2"], by["home"]
    pressed = cont.frames[1]
    lab = FrameLabel(S.CONTINUE_CAREER, turn=7)
    the_beats = [
        Beat(S.CONTINUE_CAREER, tuple(rs.fid(p, "c1") for p in cont.frames), (), 0, 2, None, None, None),
        Beat(S.LOADING, (rs.fid(load2.frames[0], "l1"),), (), 3, 4, None, None, None),
        Beat(S.HOME, (rs.fid(home.frames[0], "h1"),), (), 5, 6, None, None, None),
        Beat(S.CONTINUE_CAREER, (rs.fid(pressed, "c2"),), (), 7, 7, None, 7, None),  # only the press
        Beat(S.LOADING, (rs.fid(load2.frames[0], "l2"),), (), 9, 10, None, None, None),
    ]
    labels = {
        **{rs.fid(p, "c1"): FrameLabel(S.CONTINUE_CAREER) for p in cont.frames},
        rs.fid(load2.frames[0], "l1"): FrameLabel(S.LOADING),
        rs.fid(home.frames[0], "h1"): FrameLabel(S.HOME),
        rs.fid(pressed, "c2"): lab,
        rs.fid(load2.frames[0], "l2"): FrameLabel(S.LOADING),
    }
    g = ReplayGame(the_beats, rs.image, labels, rs.graph(rs._tmp()), rs.registry(rs._tmp()), rs.LIB, SimClock())
    play_to(g, 3)
    settle(g)
    held = g.frame().image
    assert rs.LIB.find(held, "resume_button") is not None and g.label_of(held) == lab
    g.click(ref_to_norm(*target(g, "resume_career")), "resume_career")
    after = g.frame().image
    assert g.pos == 4 and rs.LIB.find(after, "resume_button") is None and g.label_of(after) == lab


def test_checkbox_tap_steps_frame() -> None:
    # The box arrived ticked; a tap shows the same dialog with the tick grey (the recording's next frame has OK
    # pressed). The beat doesn't advance.
    g = game(start="rest")
    settle(g)
    f = g.frame()
    assert checkbox_ticked(f, rs.LIB) is True
    m = rs.LIB.find(f.image, "checkbox")
    assert m is not None
    g.click(ref_to_norm(*m.center), "rest_confirm:checkbox")
    f2 = g.frame()
    assert g.inputs[-1].outcome == "step" and g.pos == 0
    assert checkbox_ticked(f2, rs.LIB) is False and rs.LIB.find(f2.image, "ok_button") is not None
    assert g.label_of(f2.image) == FrameLabel(S.DIALOG, "rest_confirm")
    g.clock.sleep(20.0)
    assert g.frame().image is f2.image  # held


def test_checkbox_tap_on_an_unticked_box_is_a_divergence() -> None:  # it would tick the owner's setting
    g = game(start="rec")
    settle(g)
    m = rs.LIB.find(g.frame().image, "checkbox")
    assert m is not None
    g.click(ref_to_norm(*m.center), "recreation_confirm:checkbox")
    assert g.inputs[-1].outcome == "divergence" and g.pos == 0


def test_confirm_button_advances_when_the_next_screen_is_in_then() -> None:
    g = game(start="rest")
    settle(g)
    g.click(ref_to_norm(*target(g, "rest_confirm:ok_button")), "rest_confirm:ok_button")
    assert g.pos == 1 and g.divergences == []


def test_escape_cancels_a_commit_dialog_the_recording_cancelled() -> None:
    g = game(start="rec")  # recreation_confirm leads to event_choice; the recording went back to the turn screen
    settle(g)
    assert [i.kind for i in g.expected().inputs] == ["key"]
    g.key("escape", "cancel recreation_confirm")
    assert g.pos == 1 and g.divergences == []


def test_escape_on_a_dialog_the_recording_confirmed_is_a_divergence() -> None:
    # recreation_confirm -> event_choice (in its `then`, and no edge opens it from there): only OK moves on.
    by = {b.name: b for b in rs.SESSION}
    rec, choice = by["rec"], by["choice"]
    bs = [
        Beat(S.DIALOG, (rs.fid(rec.frames[0], "r"),), (), 0, 1, "recreation_confirm", None, None),
        Beat(S.EVENT_CHOICE, (rs.fid(choice.frames[0], "c"),), (), 2, 3, None, None, None),
    ]
    labels = {bs[0].frames[0]: FrameLabel(S.DIALOG, "recreation_confirm"), bs[1].frames[0]: FrameLabel(S.EVENT_CHOICE)}
    g = ReplayGame(bs, rs.image, labels, rs.graph(rs._tmp()), rs.registry(rs._tmp()), rs.LIB, SimClock())
    settle(g)
    assert [i.label for i in g.expected().inputs] == ["recreation_confirm:ok_button"]
    g.key("escape", "cancel recreation_confirm")
    assert g.pos == 0 and g.inputs[-1].outcome == "divergence"
    g.click(ref_to_norm(*target(g, "recreation_confirm:ok_button")), "recreation_confirm:ok_button")
    assert g.pos == 1


def test_confirm_of_a_dialog_the_recording_cancelled_is_a_divergence() -> None:
    g = game(start="rec")
    settle(g)
    m = rs.LIB.find(g.frame().image, "ok_button")
    assert m is not None
    g.click(ref_to_norm(*m.center), "recreation_confirm:ok_button")
    assert g.pos == 0 and g.inputs[-1].outcome == "divergence"


def test_info_popup_that_appeared_by_itself() -> None:
    g = game(start="turn6")  # the popup appears 3 s into turn6 (its recorded duration); no input known
    settle(g)
    assert g.expected().inputs == ()
    g.clock.sleep(3.1)
    assert g.pos == 1
    settle(g)
    g.click(ref_to_norm(*target(g, "bonuses_updated:close_button")), "bonuses_updated:close_button")
    assert g.pos == 2 and g.divergences == []


def test_info_popup_closed_with_escape_moves_on() -> None:  # Task 11: Close and Escape both close it (Task 5)
    g = game(start="bonus")
    settle(g)
    g.key("escape", "cancel bonuses_updated")
    assert g.pos == 1 and g.divergences == [] and g.inputs[-1].outcome == "advanced"


def test_input_through_a_screen_on_the_way() -> None:
    # choice -> odd (unknown, nothing names it) -> turn6: the choice's input is the one that leads to turn6.
    g = game(start="choice")
    settle(g)
    exp = g.expected()
    assert [i.label for i in exp.inputs] == ["choose_top"]
    g.click(ref_to_norm(*target(g, "choose_top")), "choose_top")
    assert g.pos == 1
    settle(g)
    assert g.expected().inputs == () and g.expected().auto_in_s is not None
    g.clock.sleep(1.55)  # recorded for 1 s; a beat that moves on by itself shows at least AUTO_MIN_S (1.5 s)
    assert g.pos == 2


# --- training ---------------------------------------------------------------------------------------------------------


def test_facility_select_must_match_the_next_facility() -> None:
    g = game(start="train1")  # power selected; the recording selected speed next
    settle(g)
    assert [i.label for i in g.expected().inputs if i.kind == "click"] == ["select_speed"]
    g.click(ref_to_norm(768, 880), "select_wit")
    assert g.pos == 0 and len(g.divergences) == 1
    g.click(ref_to_norm(337, 880), "select_speed")
    assert g.pos == 1


def test_train_taps_the_selected_facility() -> None:
    g = game(start="train3")  # wit selected
    settle(g)
    assert target(g, "train") == (768, 880)
    g.click(ref_to_norm(552, 880), "train")  # power's button: would train power
    assert g.pos == 0
    g.click(ref_to_norm(768, 880), "train")
    assert g.pos == 1


# --- the whole fixture session, and its end -------------------------------------------------------------------------


def test_fixture_session_plays_through_without_divergence() -> None:
    g = game()
    while not g.finished:
        step(g)
    assert g.pos == len(rs.SESSION) - 1 and g.divergences == []
    assert not any(i.unsafe for i in g.inputs)
    assert [p for _, p, boot in g.beat_log if not boot] == list(range(len(rs.SESSION)))


def test_input_on_the_last_beat_is_a_divergence() -> None:
    g = game(start="skills2")
    settle(g)
    assert g.finished and g.expected().inputs == () and g.expected().auto_in_s is None
    g.key("escape", "back_skills")
    assert g.inputs[-1].outcome == "divergence"


# --- game lifecycle -------------------------------------------------------------------------------------------------


def test_closed_game_boots_and_resumes_at_next_turn() -> None:
    g = game()
    play_to(g, IDX["train1"])
    assert g.close() and not g.running()
    with pytest.raises(GameUnavailable):
        g.frame()
    g.launch()
    assert g.running() and not g.wait_window(30.0)  # boot_s 90: not yet
    assert g.wait_window(200)
    assert g.booting and label_now(g).screen is S.TITLE
    play_boot(g)
    assert label_now(g).screen is S.CAREER_TURN and g.pos == rs.NEXT_TURN_AFTER_TRAIN1
    assert g.divergences == []
    labels = [i.label for i in g.inputs if i.boot]
    assert labels == ["tap_title", "open_career", "resume_career"]


def test_wait_window_without_a_launch_is_false() -> None:
    g = game(start="turn1")
    g.close()
    t = g.clock.now()
    assert not g.wait_window(5.0) and g.clock.now() == pytest.approx(t + 5.0)


def test_inputs_to_a_closed_game_raise() -> None:
    g = game(start="turn1")
    g.close()
    with pytest.raises(GameUnavailable):
        g.click(ref_to_norm(555, 856), "open_training")
    with pytest.raises(GameUnavailable):
        g.key("escape", "x")
    assert not g.is_foreground()


def test_launch_while_running_changes_nothing() -> None:
    g = game(start="turn1")
    g.launch()
    assert g.running() and g.wait_window(1.0) and not g.booting


def test_resume_at_the_last_beat_when_no_turn_follows() -> None:
    g = game(start="turn7")
    play_to(g, 1)  # skills2, the last beat
    g.close()
    g.launch()
    assert g.wait_window(200)
    play_boot(g)
    assert g.pos == 1 and g.finished


# --- labels -------------------------------------------------------------------------------------------------------


def test_label_of_an_image_the_game_never_showed_raises() -> None:
    g = game(start="turn1")
    with pytest.raises(KeyError):
        g.label_of(np.zeros((10, 10, 3), np.uint8))


def test_label_of_a_copy_falls_back_to_the_pixels() -> None:
    # Recorded frame ids are pixel ids (perception.dataset), so a copy of a frame still has a label.
    from umabot.perception.dataset import pixel_id

    pics = {pixel_id(rs.image(f)): rs.image(f) for f in rs.beats()[IDX["turn2"]].frames}
    (pid,) = pics
    beat = Beat(S.CAREER_TURN, (pid,), (), 0.0, 1.0, None, 10, None)
    g = ReplayGame(
        [beat],
        pics.__getitem__,
        {pid: FrameLabel(S.CAREER_TURN, turn=10)},
        rs.graph(rs._tmp()),
        rs.registry(rs._tmp()),
        rs.LIB,
        SimClock(),
    )
    copy = g.frame().image.copy()
    assert g.label_of(copy) == FrameLabel(S.CAREER_TURN, turn=10)


def test_every_frame_needs_a_label() -> None:
    bs = rs.beats()
    labels = rs.labels()
    del labels[bs[3].frames[0]]
    with pytest.raises(ValueError, match="no label"):
        ReplayGame(bs, rs.image, labels, rs.graph(rs._tmp()), rs.registry(rs._tmp()), rs.LIB, SimClock())


def test_needs_beats() -> None:
    with pytest.raises(ValueError, match="no beats"):
        ReplayGame([], rs.image, {}, rs.graph(rs._tmp()), rs.registry(rs._tmp()), rs.LIB, SimClock())


# --- hidden steps (beats.HIDDEN_STEPS) ------------------------------------------------------------------------------


def _b(screen: Screen, frames: tuple[str, ...], t0: float, **kw: object) -> Beat:
    return Beat(
        screen=screen,
        frames=frames,
        lead_in=tuple(kw.pop("lead_in", ())),  # type: ignore[arg-type]
        t0=t0,
        t1=t0 + 1,
        dialog=kw.pop("dialog", None),  # type: ignore[arg-type]
        turn=kw.pop("turn", None),  # type: ignore[arg-type]
        facility=kw.pop("facility", None),  # type: ignore[arg-type]
    )


def test_hidden_step_becomes_a_beat_borrowing_the_nearest_frames() -> None:
    bs = [
        _b(S.CAREER_TURN, ("t3",), 0, turn=3),
        _b(S.TRAINING_PREVIEW, ("tp",), 5, facility="speed"),
        _b(S.LESSONS, ("hid",), 12, lead_in=("half",)),  # the turn screen in between was never caught settled
        _b(S.SKILL_LIST, ("sk",), 16),
        _b(S.CAREER_TURN, ("t4",), 20, turn=4),
    ]
    out = with_hidden_steps(bs, {"hid": "career_turn"})
    assert [b.screen for b in out] == [
        S.CAREER_TURN,
        S.TRAINING_PREVIEW,
        S.CAREER_TURN,
        S.LESSONS,
        S.SKILL_LIST,
        S.CAREER_TURN,
    ]
    h = out[2]
    assert isinstance(h, HiddenBeat) and h.stands_for == "career_turn"
    assert h.frames == ("t3",) and h.turn == 4  # the nearest turn screen's frames; the next turn screen's turn
    assert h.lead_in == ("half",) and out[3].lead_in == ()  # the half-drawn frames belong to the hidden step
    assert (h.t0, h.t1) == (12, 12)


def test_hidden_step_borrows_the_nearest_beat() -> None:
    bs = [
        _b(S.CAREER_TURN, ("t3",), 0, turn=3),
        _b(S.TRAINING_PREVIEW, ("tp",), 5),
        _b(S.LESSONS, ("hid",), 12),
        _b(S.CAREER_TURN, ("t4",), 20, turn=4),  # nearer than t3: the same turn as the step missed
    ]
    h = with_hidden_steps(bs, {"hid": "career_turn"})[2]
    assert h.frames == ("t4",) and h.turn == 4


def test_hidden_dialog_step_borrows_a_beat_of_that_dialog() -> None:
    bs = [
        _b(S.DIALOG, ("rest1",), 0, dialog="rest_confirm"),
        _b(S.EVENT_DIALOGUE, ("ev",), 3),
        _b(S.CAREER_TURN, ("t",), 6, turn=9),
        _b(S.EVENT_DIALOGUE, ("ev2",), 9),
    ]
    out = with_hidden_steps(bs, {"ev2": "rest_confirm"})
    h = out[3]
    assert isinstance(h, HiddenBeat) and h.screen is S.DIALOG and h.dialog == "rest_confirm" and h.frames == ("rest1",)


def test_hidden_step_without_a_donor_is_refused() -> None:
    bs = [_b(S.TRAINING_PREVIEW, ("tp",), 0), _b(S.LESSONS, ("hid",), 5)]
    with pytest.raises(ValueError, match="career_turn"):
        with_hidden_steps(bs, {"hid": "career_turn"})


def test_hidden_beat_frames_carry_its_own_label() -> None:
    # Pretend the recorder missed a turn screen between turn5 and train3: the hidden step borrows turn5's frames
    # (labelled turn 11) but is the turn of the next turn screen (turn6: 12), and is left by open_training.
    bs = rs.beats()
    out = with_hidden_steps(bs, {bs[IDX["train3"]].frames[0]: "career_turn"})
    hid = out[IDX["train3"]]
    assert isinstance(hid, HiddenBeat) and hid.frames == bs[IDX["turn5"]].frames and hid.turn == 12
    g = game(the_beats=out[IDX["train3"] :])
    settle(g)
    assert label_now(g) == FrameLabel(S.CAREER_TURN, None, 12, None)
    g.click(ref_to_norm(*target(g, "open_training")), "open_training")
    assert g.pos == 1 and g.divergences == []


# --- the loading animation of a slow transition (faults) is neither frozen nor never still --------------------------


def test_loading_spinner_is_still_but_not_frozen() -> None:
    from umabot.device.faults import loading_frames

    a, b = loading_frames(rs.fault_images().loading)
    d = diff(thumb(a), thumb(b))
    cfg = NavConfig()
    assert cfg.frozen_diff < d < cfg.still_diff and math.isfinite(d)


# --- recorded dev sessions (datasets/, marked replay) ---------------------------------------------------------------

DATASETS = rs.ROOT / "datasets"
WHOLE = ["dev-a", "golden-b", "golden-d"]  # Task 11 replays dev-a and golden-b whole; golden-d plays through too


@pytest.mark.replay
@pytest.mark.parametrize("session", WHOLE)
def test_recorded_session_plays_through(session: str) -> None:
    """The expected input of every beat lands on its target on the frame shown, and the whole session plays through
    without a divergence or an unsafe input (the inputs a perfect bot would send)."""
    if not (DATASETS / "sessions.json").exists():
        pytest.skip("datasets/ not present")
    from umabot.navigation.beats import beats_from_session, read_dev_sessions
    from umabot.navigation.dialogs import DialogRegistry
    from umabot.navigation.graph import ScreenGraph
    from umabot.navigation.oracle import dev_images, labels_from_dataset

    recs = read_dev_sessions(DATASETS, [session])
    bs = with_hidden_steps(beats_from_session(recs, session))
    graph = ScreenGraph.load(rs.ROOT / "config" / "graph.yaml", rs.LIB.names())
    reg = DialogRegistry.load(rs.ROOT / "config" / "dialogs.yaml", rs.LIB.names(), log=lambda s: None)
    g = ReplayGame(bs, dev_images(DATASETS, [session]), labels_from_dataset(recs, session), graph, reg, rs.LIB,
                   SimClock())  # fmt: skip
    stops: list[str] = []
    while not g.finished:
        exp = g.expected()
        if not exp.inputs and exp.auto_in_s is None:
            stops.append(f"{g.pos}: {exp.how}")
            break
        step(g)
    assert stops == [] and g.finished, stops
    assert [str(d) for d in g.divergences] == []
    assert not any(i.unsafe for i in g.inputs)


def test_replay_never_touches_golden_f(tmp_path: Path) -> None:
    from umabot.navigation.oracle import dev_images

    (tmp_path / "sessions.json").write_text('{"dev-a": "dev", "golden-f": "golden"}', encoding="utf-8")
    with pytest.raises(ValueError, match="golden-f"):
        dev_images(tmp_path, ["dev-a", "golden-f"])
