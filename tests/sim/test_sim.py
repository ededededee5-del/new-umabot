"""Career simulator: determinism, caps and bounds, formulas, the data it reads, and the new policy playing through the
adapter. The mechanics cases are ported from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9,
tests/test_sim.py)."""

import random

import pytest
from typer.testing import CliRunner

from umabot.cli.main import app
from umabot.core.state import PERF, Mood
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.trainees.goals import goal_turn
from umabot.sim import mechanics as M
from umabot.sim.adapter import PolicyPlayer, bond_colour, play_career
from umabot.sim.career import Career, CareerConfig
from umabot.sim.data import deck_from, plan_deck, races_on, support_card, trainee, training_table
from umabot.sim.deck import value_at
from umabot.sim.mechanics import STATS
from umabot.sim.runner import build_config, compare, format_summary, run_many, summarize

KITASAN = "[Gilded Shrine to Glory] Kitasan Black"


@pytest.fixture(scope="module")
def tr():
    return trainee(KITASAN)


@pytest.fixture(scope="module")
def deck(tr):
    return deck_from([(n, 4) for n in plan_deck(tr.plan.card)], tr.plan.character)


def random_career(tr, deck, seed, n_turns=78):
    """A career driven by random legal actions (no policy): exercises every branch of step()."""
    car = Career(tr, CareerConfig(deck=list(deck)), seed=seed)
    pick = random.Random(seed + 1)
    seen = []
    while not car.done and car.turn <= n_turns:
        car.begin_turn()
        races = car.available_races()
        options = [f"train:{s}" for s in STATS] + ["rest", "recreation", "infirmary"] + (["race"] if races else [])
        a = pick.choice(options)
        car.step(a, pick.choice(races) if a == "race" else None, choose_event=lambda c, ev: pick.randrange(3))
        cards = car.gc.cards()
        for c in cards:
            if c.learnable:
                car.gc.buy(c.index - 1)
                break
        seen.append((car.turn, car.energy, car.max_energy, car.mood, dict(car.display_stats())))
    return car, seen


# ------------------------------------------------------------------ determinism
def test_same_seed_same_career():
    a, pa = play_career(KITASAN, seed=7)
    b, pb = play_career(KITASAN, seed=7)
    assert a == b
    assert pa.trace == pb.trace


def test_different_seeds_differ():
    a, _ = play_career(KITASAN, seed=1)
    b, _ = play_career(KITASAN, seed=2)
    assert (a["stats"], a["rating"]) != (b["stats"], b["rating"])


def test_random_career_deterministic(tr, deck):
    c1, s1 = random_career(tr, deck, 11)
    c2, s2 = random_career(tr, deck, 11)
    assert s1 == s2 and c1.result() == c2.result()


# ------------------------------------------------------------------ caps and bounds
def test_stat_cap_and_soft_cap():
    cap = 1600
    raw = M.to_raw(cap)
    assert M.to_display(M.add_stat(raw - 4, 50, cap)) == cap  # never past the hard cap
    assert M.add_stat(5, -50, cap) == 1  # never below 1
    assert M.add_stat(1199, 6, cap) % 2 == 0  # above 1200 raw values stay even
    assert M.display_delta(1100, 10, cap) == 10
    assert M.display_delta(1300, 10, cap) == 5  # past 1200 a gain shows at half
    for d in (0, 500, 1200, 1201, 1500, 1600):
        assert M.to_display(M.to_raw(d)) == d


def test_career_stats_never_exceed_caps(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck)), seed=3)
    for s in STATS:
        car.stats[s] = M.to_raw(car.caps[s]) - 2
    car.begin_turn()
    for s in STATS:
        car._train(s)
    car.apply_effects({"all": 50})
    assert all(v <= car.caps[s] for s, v in car.display_stats().items())
    assert car.caps == {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wit": 1300}  # GC caps


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_energy_and_mood_bounds(tr, deck, seed):
    _, seen = random_career(tr, deck, seed)
    assert seen
    for _, energy, max_energy, mood, stats in seen:
        assert 0 <= energy <= max_energy <= 120
        assert 1 <= mood <= 5
        assert all(1 <= v <= 1600 for v in stats.values())


def test_rest_restores_and_training_costs_energy(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck)), seed=5)
    car.begin_turn()
    car.energy = 20
    car.step("rest")
    assert car.energy >= 50  # +30..+70, plus random events
    car.begin_turn()
    assert car.preview("speed").energy < 0 and car.preview("wit").energy > 0


# ------------------------------------------------------------------ formulas and data
def test_failure_rate_formula():
    speed1 = training_table()[("speed", 1)].failure_const  # 520 (master.mdb single_mode_training.failure_rate)
    assert speed1 == 520
    assert M.failure_rate(speed1, 100) == 0
    assert M.failure_rate(speed1, 60) == 0  # threshold 52 for speed lv1
    assert M.failure_rate(speed1, 40) == 18  # (40-100)(400-520)/400 = 18
    assert 0 < M.failure_rate(speed1, 40) < M.failure_rate(speed1, 10) <= 99
    wit1 = training_table()[("wit", 1)].failure_const
    assert M.failure_rate(wit1, 25) < M.failure_rate(speed1, 25)
    assert M.failure_rate(speed1, 30, fail_mult=0.5) < M.failure_rate(speed1, 30)


def test_training_gain_uses_the_grand_concert_table(tr):
    car = Career(tr, CareerConfig(deck=[]), seed=1)
    car.begin_turn()
    car.board = {s: [] for s in STATS}
    car.mood = 3
    p = car.preview("speed")
    # GC Speed lv1: +8 Spd / +4 Pow / +4 SP for 19 energy (findings section 2); Kitasan grows Speed 20%
    assert p.raw == {"speed": int(8 * 1.2), "power": 4, "skill_pts": 4}
    assert p.energy == -19


def test_director_and_reporter_add_no_head_bonus(tr):
    """UmaAi calculateTrainingValueSingle: the director and the reporter don't count toward the head-count bonus."""
    car = Career(tr, CareerConfig(deck=[]), seed=1)
    car.begin_turn()
    car.mood = 3
    car.board = {s: [] for s in STATS}
    alone = car.preview("speed").raw["speed"]
    car.board["speed"] = ["director", "reporter"]
    assert car.preview("speed").raw["speed"] == alone


def test_rating_is_stats_unique_and_skills(tr):
    car = Career(tr, CareerConfig(deck=[]), seed=1)
    low = car.rating()
    for s in STATS:
        car.stats[s] = 900
    assert car.rating() > low
    assert car.unique_score() == 3 * 170  # a 3-star trainee starts at unique level 3
    before = car.rating()
    car.skill_pts += 100
    assert car.rating() == before  # unspent points count nothing (the game's rating)
    assert car.result()["rating_proxy"] == before + 2 * car.skill_pts  # the old simulator's proxy


def test_race_place_better_with_score():
    rng = random.Random(1)
    weak = [M.race_place(4000, 18, rng) for _ in range(200)]
    strong = [M.race_place(11000, 18, rng) for _ in range(200)]
    assert sum(strong) / 200 < sum(weak) / 200
    wins = sum(M.race_place(10000, 18, rng, scale=1.0) == 1 for _ in range(2000)) / 2000
    assert wins == pytest.approx(0.9, abs=0.03)  # auto-derby: score 10000 = 1st at P90


def test_goal_race_runs_on_its_day_whatever_the_action(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck)), seed=1)
    while car.goal_race_today() is None:
        car.step("rest")
    assert car.turn == 12  # Junior Make Debut, Junior Late Jun
    car.step("train:speed")
    assert car.debuted and car.stat["race_goal"] == 1 and car.stat["train"] == 0


def test_goals_come_from_the_trainee_plan(tr):
    goals = Career(tr, CareerConfig(deck=[]), seed=1).goals
    kinds = {(g.turn, g.kind) for g in goals}
    assert (12, "race") in kinds and (goal_turn("Classic Late Mar"), "fans") in kinds
    assert {(74, "finale"), (76, "finale"), (78, "finale")} <= kinds
    kikuka = next(g for g in goals if "Kikuka" in g.text)
    assert kikuka.race is not None and kikuka.race.distance == 3000 and kikuka.place == 3


def test_tachyon_gets_the_nhk_mile_cup_only_when_her_mood_after_satsuki_is_normal_or_worse():
    # 94 of 100 simulated careers failed the NHK Mile Cup while the plan listed it next to the Derby; in the game it
    # replaces the Derby (Report: A Clear Gaze) when her mood after the Satsuki Sho is Normal or worse
    tach = trainee("[Tach-nology] Agnes Tachyon")
    for mood, nhk in ((3, True), (4, False)):
        car = Career(tach, CareerConfig(deck=[]), seed=1)
        assert not any("NHK" in g.text for g in car.goals)
        next(g for g in car.goals if g.race is not None and g.race.name == "Satsuki Sho").status = "met"
        car.mood = mood
        car._mood_branch()
        names = [g.race.name for g in car.goals if g.race is not None]
        assert ("NHK Mile Cup" in names) is nhk and ("Tokyo Yushun (Japanese Derby)" in names) is not nhk
        assert [g.turn for g in car.goals] == sorted(g.turn for g in car.goals)


def test_tachyon_branch_is_decided_in_play():
    tach = trainee("[Tach-nology] Agnes Tachyon")
    seen = set()
    for seed in range(12):
        car = Career(tach, CareerConfig(deck=[]), seed=seed)
        for s in STATS:
            car._add(s, 700)  # strong enough to win the debut and place in the spring goals
        car.fans = 20000  # the spring goals' entry fans (resting races nothing)
        while car.turn <= 31:
            car.step("rest")
        assert not car.done and car.stat["race_goal"] == 3  # Debut, Yayoi Sho, Satsuki Sho
        nhk = "Classic Late May: Tokyo Yushun (Japanese Derby) (top 5)" in car.branch_picks
        assert nhk is (car.mood <= 3)  # nothing on turn 32 has moved the mood yet
        seen.add(nhk)
    assert seen == {True, False}


def test_fukukitaru_races_of_destiny_are_drawn_per_career():
    fuku = trainee("[Rising☆Fortune] Matikanefukukitaru")
    first, second = set(), set()
    for seed in range(40):
        names = [g.race.name for g in Career(fuku, CareerConfig(deck=[]), seed=seed).goals if g.race is not None]
        a = [n for n in names if n in ("Yayoi Sho", "Spring Stakes", "Mainichi Hai")]
        b = [n for n in names if n in ("Hakodate Kinen", "Kokura Kinen", "Sapporo Kinen")]
        assert len(a) == 1 and len(b) == 1
        first.add(a[0])
        second.add(b[0])
    assert len(first) == 3 and len(second) == 3


def test_race_calendar_and_fans():
    jc = [r for r in races_on(70) if r.name == "Japan Cup"]
    assert jc and jc[0].grade == "G1" and jc[0].distance == 2400 and jc[0].fans[0] > jc[0].fans[1]


def test_support_card_effects_at_limit_break():
    # [Fire at My Heels] Kitasan Black (30028): friendship 25, mood 30, training 10 (+5 unique), specialty 80 (+20)
    c = support_card(30028, 4)
    assert c.type == "speed" and c.fx["friendship"] == 25 and c.fx["mood_effect"] == 30
    assert c.fx["training_eff"] == 15 and c.fx["specialty"] == 100
    lb0 = support_card(30028, 0)  # level 30: no specialty yet; the unique (level 30) is on
    assert "specialty" not in lb0.fx or lb0.fx["specialty"] == 20
    assert value_at([10, -1, -1, -1, -1, 20, 20, -1, -1, 25, -1], 35) == 21  # interpolated between 30 and 45


def test_deck_refuses_the_trainee_and_repeats():
    with pytest.raises(ValueError, match="six"):
        deck_from([(30028, 4)], "Kitasan Black")
    with pytest.raises(ValueError, match="repeats"):
        deck_from([(30028, 4)] * 6, "Special Week")


# ------------------------------------------------------------------ Grand Concert model
def test_tokens_cap_and_lesson_cards(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck)), seed=2)
    car.gc.grant({"da": 500})
    assert car.gc.wallet["da"] == 200 and car.gc.overflow["da"] == 300
    cards = car.gc.cards()
    assert [c.index for c in cards] == [1, 2, 3]
    assert all(set(c.cost) == set(PERF) and any(c.cost.values()) for c in cards)


def test_songs_read_their_mastery_from_master_mdb(tr):
    car = Career(tr, CareerConfig(deck=[]), seed=1)
    by_name = {s.name: s for s in car.gc.songs}
    assert len(by_name) == 21
    assert by_name["Precious Treasure Box"].effect == {"speed": 26}
    assert by_name["Our Blue Bird Days"].training == {"speed": 2}
    assert by_name["Precious Treasure Box"].bonus == {"friendship": 10}


def test_concert_great_success_pays_more(tr):
    a = Career(tr, CareerConfig(deck=[]), seed=1)
    b = Career(tr, CareerConfig(deck=[]), seed=1)
    for car in (a, b):
        car.turn = 24
    b.gc.interval_songs = 3
    a.gc.concert()
    b.gc.concert()
    assert b.display_stats()["speed"] - a.display_stats()["speed"] == 10 - 3
    assert b.gc.concerts[0]["great"] and not a.gc.concerts[0]["great"]


# ------------------------------------------------------------------ the policy adapter
def test_turn_state_round_trip(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck)), seed=4)
    car.turn = 10
    car.begin_turn()
    player = PolicyPlayer()
    st = player.turn_state(car)
    assert st.turn == 10 and st.energy == car.energy and st.mood == Mood(car.mood)
    assert st.stats == car.display_stats() and st.skill_pts == car.skill_pts
    assert st.concert_in == 14 and st.performance == car.gc.wallet  # lessons are open from turn 5
    assert st.goal_turns_left == 2  # the debut on turn 12
    GrandConcert().scenario_state(st)  # the scenario accepts what the adapter shows (raises Unsure otherwise)


def test_facility_reads_round_trip(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck)), seed=4)
    car.turn = 10
    car.begin_turn()
    player = PolicyPlayer()
    reads = player.facility_reads(car)
    opts = car.options()
    assert list(reads) == list(STATS)
    for s, r in reads.items():
        p = opts[s]
        assert r.level == p.level and r.failure == p.failure
        assert r.gains["sp"] == p.raw.get("skill_pts", 0)
        assert r.performance_gain == p.performance
    st = player.turn_state(car)
    from umabot.policy.memory import CareerMemory

    mem = CareerMemory(career_id="t", trainee=KITASAN, scenario="grand_concert")
    d = player.decide(car, st, mem)
    assert d.chosen.kind in ("train", "rest", "recreation", "rest_recreation", "infirmary")


def test_bond_colours():
    assert [bond_colour(v) for v in (0, 59, 60, 80, 99, 100)] == ["blue", "blue", "green", "orange", "orange", "max"]


def test_policy_plays_a_whole_career_and_uses_every_decider():
    res, player = play_career(KITASAN, seed=2)
    assert res["turn"] >= 12 and res["rating"] > 0
    whats = {w for _, w, _, _ in player.trace}
    assert {"turn", "race_day", "lessons", "event"} <= whats
    assert res["policy"]["lessons"] > 0
    assert any(k.startswith("value:train:") for k in res["policy"]["decisions"])


def test_no_skills_changes_only_the_skills():
    a, _ = play_career(KITASAN, seed=3, buy_skills=True)
    b, _ = play_career(KITASAN, seed=3, buy_skills=False)
    assert a["stats"] == b["stats"]  # buying skills draws no random numbers and changes no turn decision
    assert b["skills_bought"] == [] and b["skill_pts"] >= a["skill_pts"]
    assert a["rating"] >= b["rating"]


# ------------------------------------------------------------------ runner and CLI
def test_config_overrides_change_play():
    seeds = range(1, 6)
    base = run_many(KITASAN, seeds, build_config("A"))
    lazy = run_many(KITASAN, seeds, build_config("B", sets=["gates.rest_floor_energy=60"]))
    assert sum(r["n_rest"] for r in lazy) > sum(r["n_rest"] for r in base)
    c = compare(base, lazy)
    assert c["n"] == 5
    s = summarize(base)
    assert s["n"] == 5 and 0 <= s["s_share"] <= 1 and "rating" in format_summary(s, "x")


def test_sim_knobs_and_unknown_keys():
    cfg = build_config("A", sets=["sim.race_scale=1.5", "scorer.fail_cost=12"])
    assert cfg.sim == {"race_scale": 1.5} and cfg.scenario().cfg.scorer.fail_cost == 12
    with pytest.raises(ValueError):
        build_config("A", sets=["scorer.no_such_key=1"])


def test_sim_cli_summary_and_compare():
    r = CliRunner().invoke(app, ["sim", "--trainee", "Gilded Shrine", "--careers", "2", "--compare-no-skills"])
    assert r.exit_code == 0, r.output
    assert "A Gilded Shrine" in r.output and "B - A on 2 shared seeds" in r.output


def test_sim_turn_buys_energy_lesson_instead_of_resting() -> None:
    # KB U4: with kb.energy_lessons on, a Rest from Year 2 becomes an energy lesson plus a new decision
    from umabot.policy.scenarios.grand_concert.config import GCConfig
    from umabot.policy.scenarios.kb import EnergyLessonsConfig

    cfg = GCConfig.load()
    on = GrandConcert(
        cfg=cfg.model_copy(
            update={"kb": cfg.kb.model_copy(update={"energy_lessons": EnergyLessonsConfig(enabled=True)})}
        )
    )
    seen = 0
    for seed in range(1, 41):  # rests are rare (about 2 a career), more so since KB U3
        _, player = play_career(KITASAN, seed=seed, scenario=on)
        detours = [t for t in player.trace if t[1] == "energy_lesson"]
        assert all(turn >= 25 for turn, *_ in detours)
        seen += len(detours)
    assert seen > 0


def test_akikawa_bonds_name_the_facilities_the_director_is_on(tr, deck):
    # KB U5: the decider's Akikawa term reads her bond on the facilities she's on (live: the packets, partner 102)
    car = Career(tr, CareerConfig(deck=list(deck)), seed=3)
    player = PolicyPlayer()
    seen = 0
    for _ in range(30):
        car.begin_turn()
        got = player.akikawa_bonds(car)
        seen += len(got)
        want = {
            s: car.noncard_bond["director"]
            for s, p in car.options().items()
            if any(w == "director" for w, _ in p.supports)
        }
        assert got == want
        car.step("train:speed", choose_event=lambda c, ev: 0)
    assert seen > 0  # she does show up


# ------------------------------------------------------------------ choice events (sim.choice_events, off by default)


def test_choice_events_off_leaves_the_career_as_it_was(tr, deck):
    """The switch off draws no extra random numbers: the same seed plays the same career as before it existed."""
    a = Career(tr, CareerConfig(deck=list(deck)), seed=11)
    b = Career(tr, CareerConfig(deck=list(deck), choice_events=False), seed=11)
    for car in (a, b):
        while not car.done:
            car.begin_turn()
            car.step("train:speed", choose_event=lambda c, ev: 0)
    assert a.result() == b.result()


def test_choice_events_play_the_cards_own_events_through_the_chooser(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck), choice_events=True), seed=4)
    seen = []

    def choose(c, ev):
        seen.append(ev)
        return len(ev.choices) - 1  # the bottom choice: a policy's pick, not the default

    while not car.done:
        car.begin_turn()
        car.step("train:wit", choose_event=choose)
    support = [ev for ev in seen if ev.card is not None]
    assert len(support) >= 10  # EVENT_PROB 0.35 over ~72 turns
    assert any(len(ev.choices) >= 2 for ev in support)
    names = {deck[ev.card].name for ev in support}
    assert names  # each comes from a deck card's own events
    assert any("mood" in eff for ev in support for _, eff in ev.choices) or any(
        "energy" in eff for ev in support for _, eff in ev.choices
    )


def test_a_choice_event_applies_the_picked_choice_with_the_cards_event_bonus(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck), choice_events=True), seed=4)
    car.begin_turn()
    before_speed, before_sp = car.stats["speed"], car.skill_pts
    ev = car.choice_event_from(0, title="test", choices=[("a", {"speed": 10, "skill_pts": 10}), ("b", {"energy": 5})])
    car.play_choice_event(ev, lambda c, e: 0)
    mult = 1 + deck[0].get("event_eff") / 100.0
    assert car.stats["speed"] - before_speed == int(10 * mult)
    assert car.skill_pts - before_sp == int(10 * mult)


def test_the_adapter_shows_hints_and_bond_to_the_chooser():
    from umabot.sim.career import PendingEvent

    read = PolicyPlayer(GrandConcert(), True).event_read(PendingEvent("x", [("a", {"hint": 1, "bond": 5, "mood": 1})]))
    kinds = {e.kind for e in read.choices[0].effects}
    assert kinds == {"hint", "bond", "mood"}


def test_choice_events_add_the_trainees_own_events_once_each(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck), choice_events=True, trainee_event_prob=0.5), seed=7)
    seen = []

    def choose(c, ev):
        seen.append(ev)
        return 0

    while not car.done:
        car.begin_turn()
        car.step("train:wit", choose_event=choose)
    mine = [ev.title for ev in seen if ev.card is None and ev.trainee]
    pool = {e.title for e in car.trainee_events()}
    assert len(mine) >= 5 and set(mine) <= pool
    assert len(mine) == len(set(mine))  # never the same story event twice


def test_the_trainee_pool_is_her_outfit_and_her_character(tr):
    car = Career(tr, CareerConfig(choice_events=True), seed=1)
    owners = {e.owner for e in car.trainee_events()}
    assert owners and owners <= {tr.plan.card, tr.plan.character}


def test_no_trainee_events_without_the_switch(tr, deck):
    car = Career(tr, CareerConfig(deck=list(deck), trainee_event_prob=1.0), seed=7)
    seen = []
    while not car.done:
        car.begin_turn()
        car.step("train:wit", choose_event=lambda c, ev: seen.append(ev) or 0)
    assert not [ev for ev in seen if ev.trainee]
