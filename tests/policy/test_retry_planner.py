"""The lost-goal-race retry (ported from the owner's old UmaBot, uma_bot/game/decide/races.py `race_result`): retry
only a lost goal race, only with an alarm clock; anything that could cost carats is refused (Escape + pause)."""

from __future__ import annotations

import pytest

from umabot.policy.planner.retry import (
    MAX_RETRIES_PER_RACE,
    RETRY_RULE,
    RetryOffer,
    parse_offer,
    retry_choice,
)

CLOCK = "Use an Alarm Clock to try again"  # the old bot's test text (tests/test_ported_old_tree.py)


# --- reading the offer (old reader.py read_race_result, lines 1645-1660) -------------------------------------------


def test_alarm_clock_text_is_a_free_retry() -> None:
    offer = parse_offer(CLOCK, try_again=True)
    assert offer == RetryOffer(try_again=True, alarm_clock=True, carat_cost=0, mentions_carats=False)


def test_a_carat_price_is_read() -> None:
    offer = parse_offer("Retry for 50 Carats", try_again=True)
    assert offer.carat_cost == 50 and offer.mentions_carats


def test_ten_carat_purchase_when_out_of_clocks() -> None:
    # uma-auto-plus HOW_IT_WORKS.md 7.4 (GPL: the idea only): with no clock left the game offers one for 10 carats
    offer = parse_offer("You have no Alarm Clocks. Purchase one for 10 Carats?", try_again=True)
    assert offer.carat_cost == 10 and not offer.alarm_clock


def test_carats_named_without_a_price_still_count() -> None:
    offer = parse_offer("Try again? Use an alarm clock or carats", try_again=True)
    assert offer.mentions_carats and offer.carat_cost is None and not offer.alarm_clock


def test_no_words_no_cost() -> None:
    offer = parse_offer("", try_again=True)
    assert offer.carat_cost is None and not offer.alarm_clock and not offer.mentions_carats


def test_ocr_spacing_and_case_do_not_hide_carats() -> None:
    assert parse_offer("PURCHASE CA RATS", try_again=True).mentions_carats


# --- the choice (old decide/races.py race_result, lines 87-121) -----------------------------------------------------


def test_lost_goal_race_with_a_clock_is_retried() -> None:
    c = retry_choice(parse_offer(CLOCK, try_again=True), goal_race=True, goal_met=False)
    assert c.action == "retry" and c.rule == RETRY_RULE


def test_the_try_again_words_say_the_goal_failed() -> None:
    # the game only offers Try Again after a lost goal race (old bot, live 2026-11-03: 7th in the Spring Stakes)
    c = retry_choice(parse_offer(CLOCK, try_again=True), goal_race=None, goal_met=None)
    assert c.action == "retry"


@pytest.mark.parametrize("text", ["Retry for 50 Carats", "Purchase an Alarm Clock for 10 carats?", "Purchase Carats"])
def test_anything_about_carats_is_escaped_and_paused(text: str) -> None:
    c = retry_choice(parse_offer(text, try_again=True), goal_race=True, goal_met=False)
    assert c.action == "escape_pause" and "carat" in c.reason


def test_carats_win_over_a_clock_on_the_same_dialog() -> None:
    c = retry_choice(parse_offer("Use an Alarm Clock or 50 Carats", try_again=True), goal_race=True, goal_met=False)
    assert c.action == "escape_pause"


def test_cost_unread_and_no_clock_pauses() -> None:
    c = retry_choice(parse_offer("Try again?", try_again=True), goal_race=True, goal_met=False)
    assert c.action == "pause" and "cost" in c.reason


def test_outcome_unread_with_a_retry_offered_never_goes_on() -> None:
    # never Next past a possibly lost goal race (old line 116-117)
    c = retry_choice(parse_offer("", try_again=True), goal_race=None, goal_met=None)
    assert c.action == "pause"


def test_a_met_goal_goes_on() -> None:
    c = retry_choice(parse_offer(CLOCK, try_again=True), goal_race=True, goal_met=True)
    assert c.action == "next"


def test_optional_races_are_not_retried() -> None:
    # old rules_base: retry_optional_races False (only the owner turns it on)
    c = retry_choice(parse_offer(CLOCK, try_again=True), goal_race=False, goal_met=None, placing=5)
    assert c.action == "next"


def test_optional_retry_when_switched_on_and_placed_badly() -> None:
    offer = parse_offer(CLOCK, try_again=True)
    assert retry_choice(offer, goal_race=False, goal_met=None, placing=2, retry_optional=True).action == "retry"
    assert retry_choice(offer, goal_race=False, goal_met=None, placing=1, retry_optional=True).action == "next"


def test_no_retry_button_goes_on() -> None:
    c = retry_choice(parse_offer("", try_again=False), goal_race=False, goal_met=None, placing=3)
    assert c.action == "next"


def test_a_lost_goal_with_no_retry_button_pauses() -> None:
    # the career is about to end and the bot can't see a way to retry: the owner decides
    c = retry_choice(parse_offer("", try_again=False), goal_race=True, goal_met=False)
    assert c.action == "pause"


def test_retries_are_capped_per_race() -> None:
    offer = parse_offer(CLOCK, try_again=True)
    ok = retry_choice(offer, goal_race=True, goal_met=False, retries=MAX_RETRIES_PER_RACE - 1)
    assert ok.action == "retry"
    capped = retry_choice(offer, goal_race=True, goal_met=False, retries=MAX_RETRIES_PER_RACE)
    assert capped.action == "pause" and str(MAX_RETRIES_PER_RACE) in capped.reason


# --- the game's own count: "You can try again N more time(s)." (3 a career, live 2026-11-16, career 718348) ----------

OFFER = "Use an alarm clock to give your trainee another chance? You can try again {n} more time(s)."


@pytest.mark.parametrize("n", [3, 2, 1])
def test_the_tries_left_are_read(n: int) -> None:
    assert parse_offer(OFFER.format(n=n), try_again=True).tries_left == n


@pytest.mark.parametrize(
    "text",
    [
        "You can try again 2 more times.",
        "you can try again 2 more time (s)",
        "YOU CAN TRY AGAIN  2  MORE TIME(S)",
        "You can try again 2more time(s).",
    ],
)
def test_ocr_variants_of_the_count_are_read(text: str) -> None:
    assert parse_offer(text, try_again=True).tries_left == 2


def test_no_count_in_the_words_is_unread() -> None:
    assert parse_offer(CLOCK, try_again=True).tries_left is None


def test_the_count_is_not_a_price() -> None:
    offer = parse_offer(OFFER.format(n=2), try_again=True)
    assert offer.carat_cost == 0 and offer.alarm_clock and not offer.mentions_carats


def test_the_count_is_evidence_not_identity() -> None:
    # like `words`: two reads of the same offer compare equal whatever count OCR made of it
    assert parse_offer(OFFER.format(n=2), try_again=True) == parse_offer(CLOCK, try_again=True)


def test_the_last_try_is_still_taken() -> None:
    c = retry_choice(parse_offer(OFFER.format(n=1), try_again=True), goal_race=True, goal_met=False)
    assert c.action == "retry" and "1 left" in c.reason


def test_zero_tries_left_pauses() -> None:
    # the game shouldn't offer Try Again with none left: a button with "0 more" is a misread, never tapped blind
    c = retry_choice(parse_offer(OFFER.format(n=0), try_again=True), goal_race=True, goal_met=False)
    assert c.action == "pause" and "0" in c.reason
