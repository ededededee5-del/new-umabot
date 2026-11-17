"""Grand Concert performance tokens valued in rating points (knowledge-base plan Task 6, U1; KB-A 8.3)."""

from __future__ import annotations

import pytest

from tests.policy.states import turn_state
from tests.policy.test_turn_decider import PLAN, RATING, read
from umabot.core.state import STATS, Effect, Mood
from umabot.policy.events.chooser import EventChooser
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.scenarios.kb import KbConfig, TokensConfig
from umabot.policy.value.tokens import token_price, token_value

ON = TokensConfig(enabled=True)


def test_price_falls_from_early_to_late_and_is_zero_after_the_last_concert() -> None:
    assert token_price(1, 72, ON) == pytest.approx(2.4)
    assert token_price(72, 72, ON) == pytest.approx(1.2)
    assert token_price(36, 72, ON) == pytest.approx(2.4 - 1.2 * 35 / 71)
    assert token_price(73, 72, ON) == 0.0


def test_visual_and_the_scarcest_type_count_more() -> None:
    wallet = {"da": 100, "pa": 100, "vo": 20, "vi": 100, "co": 100}
    plain = token_value({"da": 10}, wallet, 1, 72, ON)
    assert plain == pytest.approx(24.0)
    assert token_value({"vi": 10}, wallet, 1, 72, ON) == pytest.approx(24.0 * ON.scarce_mult)
    assert token_value({"vo": 10}, wallet, 1, 72, ON) == pytest.approx(24.0 * ON.scarce_mult)


def test_unknown_wallet_only_visual_is_scarce() -> None:
    assert token_value({"vo": 10}, None, 1, 72, ON) == pytest.approx(24.0)
    assert token_value({"vi": 10}, None, 1, 72, ON) == pytest.approx(24.0 * ON.scarce_mult)


def _decider(tokens: TokensConfig) -> TurnDecider:
    cfg = GCConfig.load().with_old_bot(False)
    cfg = cfg.model_copy(update={"kb": cfg.kb.model_copy(update={"tokens": tokens})})
    gc = GrandConcert(cfg=cfg)
    return TurnDecider(gc, RATING, PLAN, gc.scorer)


def _state(turn: int = 30):  # type: ignore[no-untyped-def]
    return turn_state(turn=turn, stats=dict.fromkeys(STATS, 600), performance=None)


def test_train_terms_has_no_token_term_when_disabled() -> None:
    terms = _decider(TokensConfig()).train_terms(_state(), read("speed", speed=10, perf={"da": 20, "vi": 10}))
    assert "tokens" not in terms


def test_train_terms_adds_tokens_for_a_rainbow_read() -> None:
    terms = _decider(ON).train_terms(_state(1), read("speed", speed=10, perf={"da": 20, "vi": 10}))
    assert terms["tokens"] == pytest.approx(20 * 2.4 + 10 * 2.4 * ON.scarce_mult)


def test_train_terms_after_the_last_concert_has_no_token_value() -> None:
    terms = _decider(ON).train_terms(_state(74), read("speed", speed=10, perf={"da": 20}))
    assert terms.get("tokens", 0.0) == 0.0


def _chooser(tokens: TokensConfig) -> EventChooser:
    gc = GrandConcert(cfg=GCConfig.load().model_copy(update={"kb": KbConfig(tokens=tokens)}))
    return EventChooser(RATING, gc.event_weights(), gc.event_overrides())


def test_event_performance_line_scores_when_enabled() -> None:
    s = turn_state(turn=1, stats=dict.fromkeys(STATS, 600), mood=Mood.GREAT)
    e = Effect(kind="perf", key="da", amount=10)
    assert _chooser(TokensConfig())._effect(e, s) == 0.0
    assert _chooser(ON)._effect(e, s) == pytest.approx(24.0)


def test_an_even_wallet_has_no_scarcest_type() -> None:
    even = dict.fromkeys(("da", "pa", "vo", "vi", "co"), 0)
    assert token_value({"da": 10}, even, 1, 72, ON) == pytest.approx(24.0)
