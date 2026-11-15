from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from umabot.navigation.graph import Back, Drag, Edge, GraphError, ScreenGraph, Tap, Wait
from umabot.perception.classify.screens import Screen

SMALL_PATH = Path(__file__).with_name("graph_small.yaml")
SMALL = (
    Screen.CAREER_TURN,
    Screen.TRAINING_PREVIEW,
    Screen.SKILL_LIST,
    Screen.LOADING,
    Screen.EVENT_CHOICE,
    Screen.DIALOG,
)
TEMPLATES = {"training_button", "back_button", "skills_button", "choice_row", "rest_button"}
COMMIT_BACK = SMALL_PATH.read_text(encoding="utf-8").replace(
    "    back: {}\n    to: [career_turn]\n    timeout_s: 10\n",
    "    back: {}\n    to: [career_turn]\n    timeout_s: 10\n    commit: true\n",
)


def small() -> ScreenGraph:
    return ScreenGraph.load(SMALL_PATH, TEMPLATES, screens=SMALL)


def write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "graph.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def variant(tmp_path: Path, change: Callable[[dict[str, Any]], None]) -> Path:
    data = yaml.safe_load(SMALL_PATH.read_text(encoding="utf-8"))
    change(data)
    return write(tmp_path, yaml.safe_dump(data, sort_keys=False))


def edge_of(data: dict[str, Any], edge_id: str) -> dict[str, Any]:
    return next(e for e in data["edges"] if e["id"] == edge_id)


def ids(edges: list[Edge] | None) -> list[str] | None:
    return None if edges is None else [e.id for e in edges]


def test_load_small_graph() -> None:
    g = small()
    assert len(g.edges) == 8 and g.needs_policy == frozenset({Screen.EVENT_CHOICE})
    assert g.edge("open_training") == Edge(
        id="open_training",
        src=Screen.CAREER_TURN,
        action=Tap(template="training_button"),
        dst=(Screen.TRAINING_PREVIEW,),
        timeout_s=10.0,
    )
    train = g.edge("train")
    assert train.action == Tap(facility="selected") and train.commit and train.guard == "facility_selected"
    assert train.retries == 1 and not train.confirm and not train.change
    assert g.edge("choose_top").action == Tap(template="choice_row", pick="top")
    assert g.edge("back_skills").action == Back() and g.edge("boot_wait").action == Wait()
    assert g.edge("rest").opens == "rest_confirm"
    assert ids(g.edges_from(Screen.CAREER_TURN)) == ["open_training", "open_skills", "rest"]


def test_unknown_edge_id_is_a_key_error() -> None:
    with pytest.raises(KeyError, match="nope"):
        small().edge("nope")


def test_path_skips_commit_edges() -> None:
    g = small()
    assert [e.id for e in g.path(Screen.TRAINING_PREVIEW, Screen.SKILL_LIST)] == ["back_training", "open_skills"]  # type: ignore[union-attr]


def test_path_to_itself_is_empty() -> None:
    assert small().path(Screen.SKILL_LIST, Screen.SKILL_LIST) == []


def test_path_none_when_only_commit() -> None:
    assert small().path(Screen.EVENT_CHOICE, Screen.CAREER_TURN) is None


def test_path_prefers_file_order(tmp_path: Path) -> None:
    def twin(data: dict[str, Any]) -> None:
        data["edges"].insert(3, {**edge_of(data, "open_skills"), "id": "open_skills_first"})

    g = ScreenGraph.load(variant(tmp_path, twin), screens=SMALL)
    assert ids(g.path(Screen.TRAINING_PREVIEW, Screen.SKILL_LIST)) == ["back_training", "open_skills_first"]


def test_path_reaches_every_destination_of_an_edge(tmp_path: Path) -> None:
    def multi(data: dict[str, Any]) -> None:  # one advance can land on several screens; a change self-loop is skipped
        data["edges"].append(
            {
                "id": "advance",
                "from": "skill_list",
                "tap": {"at": [555, 880]},
                "to": ["skill_list", "loading"],
                "timeout_s": 10,
                "change": True,
            }
        )

    g = ScreenGraph.load(variant(tmp_path, multi), screens=SMALL)
    assert ids(g.path(Screen.SKILL_LIST, Screen.LOADING)) == ["advance"]


def test_between_lists_every_edge_to_dst() -> None:
    g = small()
    assert ids(g.between(Screen.TRAINING_PREVIEW, Screen.CAREER_TURN)) == ["back_training", "train"]
    assert ids(g.between(Screen.CAREER_TURN, Screen.LOADING)) == []


def test_rejects_commit_back_edge(tmp_path: Path) -> None:
    with pytest.raises(GraphError, match="commit"):
        ScreenGraph.load(write(tmp_path, COMMIT_BACK), screens=SMALL)


def test_rejects_duplicate_id(tmp_path: Path) -> None:
    def dup(data: dict[str, Any]) -> None:
        data["edges"].append(dict(edge_of(data, "open_skills")))

    with pytest.raises(GraphError, match=r"duplicate.*open_skills"):
        ScreenGraph.load(variant(tmp_path, dup), screens=SMALL)


def test_rejects_unknown_template() -> None:
    with pytest.raises(GraphError, match=r"open_skills.*skills_button"):
        ScreenGraph.load(SMALL_PATH, TEMPLATES - {"skills_button"}, screens=SMALL)


def test_rejects_tap_timeout_over_30(tmp_path: Path) -> None:
    def slow(data: dict[str, Any]) -> None:
        edge_of(data, "open_skills")["timeout_s"] = 31

    with pytest.raises(GraphError, match=r"open_skills.*timeout"):
        ScreenGraph.load(variant(tmp_path, slow), screens=SMALL)


def test_wait_edges_may_take_120s_but_no_more(tmp_path: Path) -> None:
    def slower(data: dict[str, Any]) -> None:
        edge_of(data, "boot_wait")["timeout_s"] = 121

    assert small().edge("boot_wait").timeout_s == 120.0
    with pytest.raises(GraphError, match=r"boot_wait.*timeout"):
        ScreenGraph.load(variant(tmp_path, slower), screens=SMALL)


def test_rejects_screen_without_edges(tmp_path: Path) -> None:
    def drop(data: dict[str, Any]) -> None:
        data["edges"] = [e for e in data["edges"] if e["id"] != "back_skills"]

    with pytest.raises(GraphError, match="skill_list"):
        ScreenGraph.load(variant(tmp_path, drop), screens=SMALL)


def test_rejects_no_way_home(tmp_path: Path) -> None:
    def dead_end(data: dict[str, Any]) -> None:  # skill_list's only way out leads into a dialog
        edge_of(data, "back_skills")["to"] = ["dialog"]

    with pytest.raises(GraphError, match=r"skill_list.*career_turn"):
        ScreenGraph.load(variant(tmp_path, dead_end), screens=SMALL)


def test_loading_needs_wait_edge(tmp_path: Path) -> None:
    def tap_out(data: dict[str, Any]) -> None:
        e = edge_of(data, "boot_wait")
        del e["wait"]
        e["tap"] = {"at": [555, 700]}
        e["timeout_s"] = 30

    with pytest.raises(GraphError, match=r"loading.*wait"):
        ScreenGraph.load(variant(tmp_path, tap_out), screens=SMALL)


@pytest.mark.parametrize(
    ("edge_id", "change", "match"),
    [
        ("open_skills", {"from": "skills"}, "unknown screen"),
        ("open_skills", {"to": ["nowhere"]}, "unknown screen"),
        ("open_skills", {"to": []}, "empty"),
        ("open_skills", {"retries": 3}, "retries"),
        ("open_skills", {"retries": -1}, "retries"),
        ("open_skills", {"timeout_s": 0}, "timeout"),
        ("open_skills", {"tap": {"template": "skills_button", "at": [1, 2]}}, "one target"),
        ("open_skills", {"tap": {}}, "one target"),
        ("open_skills", {"tap": {"facility": "charm"}}, "facility"),
        ("open_skills", {"tap": {"at": [2000, 10]}}, "reference"),
        ("open_skills", {"guard": "lucky"}, "guard"),
        ("back_skills", {"confirm": True}, "confirm"),
        ("boot_wait", {"commit": True}, "commit"),
        ("open_skills", {"back": {}}, "one action"),
        ("open_skills", {"colour": "red"}, "colour"),
        ("open_skills", {"from": "unknown"}, "label"),
        ("open_skills", {"from": "dialog"}, "registry"),
        ("open_skills", {"to": ["transition"]}, "label"),
    ],
)
def test_rejects_bad_edge(tmp_path: Path, edge_id: str, change: dict[str, Any], match: str) -> None:
    def bad(data: dict[str, Any]) -> None:
        edge_of(data, edge_id).update(change)

    with pytest.raises(GraphError, match=match) as err:
        ScreenGraph.load(variant(tmp_path, bad), screens=SMALL)
    assert edge_id in str(err.value)


SELECT_SPEED = {
    "id": "select_speed",
    "from": "training_preview",
    "tap": {"facility": "speed"},
    "to": ["training_preview"],
    "timeout_s": 10,
    "change": True,
    "guard": "facility_not_selected",
    "arg": "speed",
}


def test_select_edge_loads(tmp_path: Path) -> None:
    g = ScreenGraph.load(variant(tmp_path, lambda d: d["edges"].append(dict(SELECT_SPEED))), screens=SMALL)
    assert g.edge("select_speed").action == Tap(facility="speed") and g.edge("select_speed").arg == "speed"


@pytest.mark.parametrize(
    ("edge_id", "change", "match"),
    [
        ("select_speed", {"guard": None}, "facility_not_selected"),  # a select without its guard could train
        ("select_speed", {"guard": "facility_selected"}, "facility_not_selected"),
        ("select_speed", {"arg": "wit"}, "arg"),
        ("select_speed", {"arg": None}, "arg"),
        ("select_speed", {"commit": True}, "facility_not_selected|commit"),
        ("train", {"commit": False}, "commit"),  # tapping the selected facility trains: always a commit
        ("train", {"guard": None}, "facility_selected"),
        ("open_skills", {"guard": "facility_selected"}, "facility"),
        ("open_skills", {"guard": "facility_not_selected"}, "facility"),
    ],
)
def test_facility_taps_follow_the_guard_rules(tmp_path: Path, edge_id: str, change: dict[str, Any], match: str) -> None:
    def bad(data: dict[str, Any]) -> None:
        data["edges"].append(dict(SELECT_SPEED))
        e = edge_of(data, edge_id)
        for k, v in change.items():
            if v is None:
                e.pop(k, None)
            else:
                e[k] = v

    with pytest.raises(GraphError, match=match) as err:
        ScreenGraph.load(variant(tmp_path, bad), screens=SMALL)
    assert edge_id in str(err.value)


def test_rejects_unknown_top_level_key(tmp_path: Path) -> None:
    def extra(data: dict[str, Any]) -> None:
        data["nodes"] = []

    with pytest.raises(GraphError, match="nodes"):
        ScreenGraph.load(variant(tmp_path, extra), screens=SMALL)


def test_rejects_unknown_needs_policy_screen(tmp_path: Path) -> None:
    def typo(data: dict[str, Any]) -> None:
        data["needs_policy"] = ["event_choise"]

    with pytest.raises(GraphError, match="event_choise"):
        ScreenGraph.load(variant(tmp_path, typo), screens=SMALL)


def test_rejects_non_mapping_file(tmp_path: Path) -> None:
    with pytest.raises(GraphError):
        ScreenGraph.load(write(tmp_path, "- just a list\n"), screens=SMALL)


def test_tap_needs_exactly_one_target_in_code_too() -> None:
    with pytest.raises(ValueError, match="one target"):
        Tap(template="ok_button", at=(1, 2))


def test_change_region_needs_a_change_edge_inside_the_frame(tmp_path: Path) -> None:
    def no_change(data: dict[str, Any]) -> None:
        edge_of(data, "open_skills")["change_region"] = [264, 790, 580, 160]

    with pytest.raises(GraphError, match=r"open_skills.*change_region needs change"):
        ScreenGraph.load(variant(tmp_path, no_change), screens=SMALL)

    def outside(data: dict[str, Any]) -> None:
        e = edge_of(data, "open_skills")
        e["change"], e["change_region"] = True, [1800, 1000, 200, 100]

    with pytest.raises(GraphError, match=r"open_skills.*outside"):
        ScreenGraph.load(variant(tmp_path, outside), screens=SMALL)


# --- Task 7 (M4.1): indexed taps and on_unknown ---------------------------------------------------------------------


def test_index_needs_a_template() -> None:
    with pytest.raises(ValueError, match="index needs a template"):
        Tap(at=(1, 2), index=2)
    with pytest.raises(ValueError, match="index needs a template"):
        Tap(facility="speed", index=2)
    assert Tap(template="choice_row", index=2).index == 2 and Tap(template="choice_row").index is None


def test_index_and_top_rejected() -> None:
    with pytest.raises(ValueError, match="index"):
        Tap(template="choice_row", pick="top", index=2)


@pytest.mark.parametrize("bad", [0, 6, -1])
def test_index_is_one_to_five(bad: int) -> None:
    with pytest.raises(ValueError, match="index"):
        Tap(template="choice_row", index=bad)


def test_index_in_a_graph_file_names_the_edge(tmp_path: Path) -> None:
    def bad(data: dict[str, Any]) -> None:
        edge_of(data, "choose_top")["tap"] = {"template": "choice_row", "pick": "top", "index": 2}

    with pytest.raises(GraphError, match=r"choose_top.*index"):
        ScreenGraph.load(variant(tmp_path, bad), TEMPLATES, screens=SMALL)

    def good(data: dict[str, Any]) -> None:
        edge_of(data, "choose_top")["tap"] = {"template": "choice_row", "index": 2}

    g = ScreenGraph.load(variant(tmp_path, good), TEMPLATES, screens=SMALL)
    assert g.edge("choose_top").action == Tap(template="choice_row", index=2)


# --- career start: a tap beside a row's anchor (the Borrow Card list), the no-career guard ---------------------------


def test_offset_moves_a_template_tap_and_needs_a_template() -> None:
    assert Tap(template="choice_row", index=2, offset=(111, -46)).offset == (111, -46)
    assert Tap(template="choice_row").offset == (0, 0)
    with pytest.raises(ValueError, match="offset needs a template"):
        Tap(at=(10, 10), offset=(5, 5))


def test_career_idle_is_a_known_guard(tmp_path: Path) -> None:
    def guarded(data: dict[str, Any]) -> None:
        edge_of(data, "open_training")["guard"] = "career_idle"

    g = ScreenGraph.load(variant(tmp_path, guarded), TEMPLATES, screens=SMALL)
    assert g.edge("open_training").guard == "career_idle"


def test_on_unknown_recover_is_default(tmp_path: Path) -> None:
    g = small()
    assert all(e.on_unknown == "recover" for e in g.edges)

    def pause(data: dict[str, Any]) -> None:
        edge_of(data, "open_skills")["on_unknown"] = "pause"

    paused = ScreenGraph.load(variant(tmp_path, pause), TEMPLATES, screens=SMALL)
    assert paused.edge("open_skills").on_unknown == "pause"

    def bad(data: dict[str, Any]) -> None:
        edge_of(data, "open_skills")["on_unknown"] = "ignore"

    with pytest.raises(GraphError, match=r"open_skills.*on_unknown"):
        ScreenGraph.load(variant(tmp_path, bad), TEMPLATES, screens=SMALL)


def _scroll(drag: object) -> Callable[[dict[str, Any]], None]:
    def change(data: dict[str, Any]) -> None:
        data["edges"].append(
            {"id": "scroll", "from": "skill_list", "drag": drag, "to": ["skill_list"], "timeout_s": 15, "change": True}
        )

    return change


def test_drag_edge_loads(tmp_path: Path) -> None:  # M4.3: the skill list's scroll
    g = ScreenGraph.load(variant(tmp_path, _scroll({"from": [520, 760], "to": [520, 470]})), TEMPLATES, screens=SMALL)
    assert g.edge("scroll").action == Drag(start=(520, 760), end=(520, 470))
    assert g.path(Screen.SKILL_LIST, Screen.CAREER_TURN) is not None  # a self-loop leads nowhere new


@pytest.mark.parametrize(
    ("drag", "match"),
    [
        ({"from": [520, 760], "to": [520, 700]}, "at least"),  # too short: could land as a tap
        ({"from": [520, 760], "to": [520, 1100]}, "outside"),
        ({"from": [520, 760]}, "exactly from and to"),
        ({"from": [520, 760], "to": [520, 470], "speed": 3}, "exactly from and to"),
    ],
)
def test_rejects_bad_drag(tmp_path: Path, drag: dict[str, Any], match: str) -> None:
    with pytest.raises(GraphError, match=rf"scroll.*{match}"):
        ScreenGraph.load(variant(tmp_path, _scroll(drag)), TEMPLATES, screens=SMALL)


def test_a_drag_never_commits(tmp_path: Path) -> None:
    def change(data: dict[str, Any]) -> None:
        _scroll({"from": [520, 760], "to": [520, 470]})(data)
        data["edges"][-1]["commit"] = True

    with pytest.raises(GraphError, match=r"scroll.*commit"):
        ScreenGraph.load(variant(tmp_path, change), TEMPLATES, screens=SMALL)


def test_change_diff_overrides_the_region_bar_and_needs_a_region() -> None:
    # live 2026-11-14: a one-digit Skill Points change moved the counter region by ~1, under region_change_diff 3
    from umabot.core.config import ROOT
    from umabot.perception.match.templates import TemplateLibrary

    g = ScreenGraph.load(ROOT / "config" / "graph.yaml", TemplateLibrary(ROOT / "assets" / "templates").names())
    e = g.edge("skill_plus_1")
    assert e.change_region == (700, 335, 140, 35) and e.change_diff == 0.4 and e.retries == 0
