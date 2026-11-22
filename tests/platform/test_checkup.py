"""The machine checkup (roadmap S18): it reads Windows' state and warns; it never changes a setting."""

from __future__ import annotations

from umabot.platform.checkup import MachineStatus, findings, probe

GOOD = MachineStatus(
    on_battery=False, battery_saver=False, power_plan="High performance", game_mode=True, game_priority="normal"
)


def test_a_well_set_machine_has_no_findings() -> None:
    assert findings(GOOD) == []


def test_each_problem_is_named_with_what_to_do() -> None:
    bad = MachineStatus(on_battery=True, battery_saver=True, power_plan="Power saver", game_mode=False,
                        game_priority="below normal")  # fmt: skip
    text = " | ".join(findings(bad))
    for part in ("battery", "Battery saver", "Power saver", "Game Mode", "below normal"):
        assert part in text, (part, text)


def test_unknown_values_are_not_findings() -> None:
    assert findings(MachineStatus(None, None, None, None, None)) == []


def test_a_balanced_plan_is_only_a_hint() -> None:
    got = findings(MachineStatus(False, False, "Balanced", True, "normal"))
    assert len(got) == 1 and "Balanced" in got[0]


def test_probe_reads_without_raising() -> None:
    s = probe(window_title="no such window 0e3f")
    assert isinstance(s, MachineStatus) and s.game_priority is None


def test_hachimi_speed_options_are_reported_when_the_config_is_read() -> None:
    """Roadmap S16: Hachimi Edge's target_fps and ui_animation_scale (hachimi/config.json), reported, never changed."""
    plain = MachineStatus(False, False, "High performance", True, "normal", hachimi={})
    text = " | ".join(findings(plain))
    assert "target_fps" in text and "ui_animation_scale" in text
    tuned = MachineStatus(False, False, "High performance", True, "normal",
                          hachimi={"target_fps": 60, "ui_animation_scale": 1.5})  # fmt: skip
    assert findings(tuned) == []
    vsync = MachineStatus(False, False, "High performance", True, "normal",
                          hachimi={"target_fps": 60, "vsync_count": 1, "ui_animation_scale": 1.5})  # fmt: skip
    assert any("vsync_count" in f for f in findings(vsync))


def test_hachimi_config_reader(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from umabot.platform.checkup import read_hachimi

    (tmp_path / "hachimi").mkdir()
    (tmp_path / "hachimi" / "config.json").write_text('{"target_fps": 60, "other": 1}', encoding="utf-8")
    assert read_hachimi(tmp_path / "UmamusumePrettyDerby.exe") == {"target_fps": 60, "other": 1}
    assert read_hachimi(tmp_path / "nowhere" / "x.exe") is None
