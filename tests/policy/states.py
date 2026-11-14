"""Turn states for the policy and bot tests (a Grand Concert turn, valid against the turn map)."""

from __future__ import annotations

from umabot.core.state import PERF, STATS, Mood, TurnState
from umabot.policy.scenarios.grand_concert import GrandConcert


def turn_state(**kw: object) -> TurnState:
    turn = int(kw.get("turn", 8))  # type: ignore[call-overload]
    gc = GrandConcert()
    nxt = gc.facts.next_concert(turn)
    lessons = gc.facts.turn(turn).lessons and nxt is not None
    base: dict[str, object] = {
        "year": "junior",
        "turn": turn,
        "date_text": "Junior Year Early Jul",
        "goal_text": "Run in Junior Make Debut",  # one the policy parses
        "goal_turns_left": 4,
        "energy": 70,
        "mood": Mood.GOOD,
        "stats": dict.fromkeys(STATS, 100),
        "caps": dict.fromkeys(STATS, 1300),
        "skill_pts": 100,
        "infirmary_active": False,
        "concert_in": nxt - turn if lessons and nxt is not None else None,
        # no points: the turn screen's lesson step (M4.2) only opens Lessons when a lesson is affordable; a test that
        # wants it passes its own `performance`
        "performance": dict.fromkeys(PERF, 0) if lessons else None,
    }
    base.update(kw)
    return TurnState.model_validate(base)
