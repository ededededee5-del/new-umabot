"""CM-mode careers (CM23 C4): the trainee plan, the shop's CM values, the scorer overrides and the live wiring."""

from __future__ import annotations

from pathlib import Path

import pytest

from umabot.core.config import CareerConfig
from umabot.data.skills import load_catalogue
from umabot.meta.cm.mode import (
    CM_LENGTH,
    CM_PRIORITY,
    CM_SCORER,
    CMModeError,
    cm_career,
    cm_skill_values,
    cm_trainee_plan,
    slot_index,
)
from umabot.meta.cm.plan import load_plan
from umabot.policy.scenarios import load_scenario
from umabot.policy.skills.pick import CM_OFF_LIST, Offer, plan_skills, skill_value
from umabot.policy.trainees.plan import find_plan, load_plans

ROOT = Path(__file__).resolve().parents[2]
CM23 = ROOT / "config" / "cm" / "cm23.yaml"
PLAN = load_plan(CM23)
KITASAN = find_plan(load_plans(), "[Gilded Shrine to Glory] Kitasan Black")
CAT = load_catalogue()


def test_slot_is_the_first_naming_her_or_the_one_given() -> None:
    assert slot_index(PLAN, KITASAN.card) == 0
    with pytest.raises(CMModeError, match="not a candidate for CM23 slot 2"):
        slot_index(PLAN, KITASAN.card, 1)
    with pytest.raises(CMModeError, match="slots 1-3, not 4"):
        slot_index(PLAN, KITASAN.card, 3)
    with pytest.raises(CMModeError, match="in no slot"):
        slot_index(PLAN, "[Hot☆Summer Night] Maruzensky-not-a-card")


def test_cm_plan_takes_the_slots_targets_and_skill_list() -> None:
    cm = cm_trainee_plan(KITASAN, PLAN)
    assert cm.targets == {"speed": 1500, "stamina": 750, "power": 1200, "guts": 800, "wit": 1100}
    assert cm.card == KITASAN.card and cm.career_goals == KITASAN.career_goals  # the career itself is unchanged
    values = dict(cm.cm_skills)
    assert values["Angling and Scheming"] == pytest.approx(CM_LENGTH * 2.63 + CM_PRIORITY[1])
    assert values["Groundwork"] == pytest.approx(CM_PRIORITY[2])  # 0 L in gain.ts, the guides' pick: the floor
    assert set(cm.skills_buy) == set(values) and not set(cm.skills_skip) & set(values)
    assert next(n for n, _ in cm_skill_values(PLAN, 0)) == "Angling and Scheming"  # best first


def test_shop_values_listed_skills_by_cm_value_and_others_only_with_leftovers() -> None:
    cm = cm_trainee_plan(KITASAN, PLAN)
    taking = CAT.buyable("Taking the Lead")
    firm = CAT.buyable("Firm Conditions ○")  # not on the CM list
    assert taking is not None and firm is not None
    assert skill_value(taking, cm, set(), CAT) == pytest.approx(dict(cm.cm_skills)["Taking the Lead"])
    rating = skill_value(firm, KITASAN, set(), CAT)
    assert rating is not None and skill_value(firm, cm, set(), CAT) == pytest.approx(rating * CM_OFF_LIST)
    # with points for only one: the rating career and the CM career buy differently
    offers = [Offer("Firm Conditions ○", 110), Offer("Corner Adept ○", 110)]
    assert set(plan_skills(offers, set(), 110, cm, CAT)) == {"Corner Adept ○"}


def test_cm_scorer_keeps_target_value_all_career_and_weights_stamina() -> None:
    gc = load_scenario("grand_concert", distance="Long", overrides=CM_SCORER)
    rating = load_scenario("grand_concert", distance="Long")
    ob, base = gc.cfg.scorer.old_bot, rating.cfg.scorer.old_bot  # type: ignore[attr-defined]
    assert (ob.rank_from_turn, ob.rank_full_turn) == (78, 78)
    assert ob.stat_weight["stamina"] == 2.0 and ob.stat_weight["speed"] == base.stat_weight["speed"]
    from umabot.policy.value.old_bot import rank_share

    assert all(rank_share(t, ob) == 0 for t in range(1, 79))


def test_overrides_are_refused_outside_grand_concert() -> None:
    with pytest.raises(ValueError, match="Grand Concert only"):
        load_scenario("ura", overrides=CM_SCORER)


def test_cm_career_from_the_config_keys() -> None:
    cfg = CareerConfig(cm_plan=CM23, cm_slot=1)
    cm = cm_career(KITASAN, cfg.cm_plan, cfg.cm_slot)  # type: ignore[arg-type]
    assert cm.cm_skills and cm.targets["power"] == 1200
    with pytest.raises(CMModeError, match="CM plan"):
        cm_career(KITASAN, ROOT / "config" / "cm" / "no-such.yaml")


def test_cli_cm_options_go_over_the_config_and_make_the_plan_a_cm_one() -> None:
    from umabot.cli.main import _cm_plan, _with_cm
    from umabot.core.config import UmabotConfig

    cfg = UmabotConfig()
    assert _with_cm(cfg, None, None) is cfg and _cm_plan(cfg, KITASAN) is KITASAN  # no CM plan: rating careers
    cm_cfg = _with_cm(cfg, Path("config/cm/cm23.yaml"), 1)
    assert (cm_cfg.career.cm_plan, cm_cfg.career.cm_slot) == (Path("config/cm/cm23.yaml"), 1)
    assert _cm_plan(cm_cfg, KITASAN).cm_skills  # a relative path is the repo's
    with pytest.raises(CMModeError):
        _cm_plan(_with_cm(cfg, Path("config/cm/cm23.yaml"), 2), KITASAN)  # slot 2 is a debuffer's
