"""Recreation's partner picker: the row to take (old UmaBot: the first row; AkiraVD: never a spent one)."""

from __future__ import annotations

from umabot.perception.readers.recreation import PartnerRow, RecreationPickerRead
from umabot.policy.planner.recreation import MAX_ROW_TAPS, PARTNER_RULE, TRAINEE_RULE, pick_row

KITASAN = RecreationPickerRead(partners=(PartnerRow(1, False), PartnerRow(2, False)), trainee=3)  # golden-e
SPENT = RecreationPickerRead(partners=(PartnerRow(1, True),), trainee=2)  # AkiraVD light_hello_complete


def test_the_first_friend_row_is_taken() -> None:
    p = pick_row(KITASAN, {})
    assert p is not None and (p.row, p.rule) == (1, PARTNER_RULE)


def test_a_spent_row_is_passed_over() -> None:
    both = RecreationPickerRead(partners=(PartnerRow(1, True), PartnerRow(2, False)), trainee=3)
    p = pick_row(both, {})
    assert p is not None and (p.row, p.rule) == (2, PARTNER_RULE) and "row 1 spent" in p.reason


def test_all_spent_is_plain_recreation() -> None:
    p = pick_row(SPENT, {})
    assert p is not None and (p.row, p.rule) == (2, TRAINEE_RULE)


def test_a_row_that_ignores_two_taps_is_given_up() -> None:
    p = pick_row(KITASAN, {1: MAX_ROW_TAPS})
    assert p is not None and p.row == 2
    p = pick_row(KITASAN, {1: MAX_ROW_TAPS, 2: MAX_ROW_TAPS})
    assert p is not None and (p.row, p.rule) == (3, TRAINEE_RULE)


def test_every_row_tried_is_none() -> None:
    assert pick_row(SPENT, {2: MAX_ROW_TAPS}) is None
