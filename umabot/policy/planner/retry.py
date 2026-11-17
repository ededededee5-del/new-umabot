"""The lost-goal-race retry: whether to spend an alarm clock on the game's "Try Again" offer (pure; no screen reads).

Ported from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9): the choice from uma_bot/game/decide/races.py
`race_result` (lines 87-121), the offer's words from uma_bot/game/reader.py `read_race_result` (lines 1645-1660).
What it keeps:
- only a failed goal race is retried (an optional one only when the owner turns `retry_optional` on), only with an
  alarm clock; the game's own "try again" / "another chance" words say the goal failed when nothing else did;
- a cost that can't be read, with no alarm clock named, is refused: it may cost carats;
- never on past an offer whose race outcome is unread (Next could end the career).
What it adds (CLAUDE.md, the hard rules): anything that mentions carats is refused with Escape and a pause, whatever
else it says. Out of alarm clocks the game offers one for 10 carats (uma-auto-plus HOW_IT_WORKS.md 7.4, GPL: the idea
only), and a "Purchase Carats" shop link would follow: neither is ever pressed. A lost race retried
MAX_RETRIES_PER_RACE times pauses instead of spending clocks on it forever.

No real frame of the Try Again offer exists yet (2026-11-14): the race flow's `goal_retry_hook` is where this is used
once its template is cut, and until then the dialog registry's `goal_failed` entry pauses the bot.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

RETRY_RULE = "M4-GOAL-RETRY"
MAX_RETRIES_PER_RACE = 3  # alarm clocks spent on one race before the owner is asked
RETRY_PLACING = 1  # an optional race placed worse than this counts as lost (old rules_base `retry_placing`)
TRY_AGAIN_WORDS = ("try again", "another chance")  # old decide/races.py line 104

RetryAction = Literal["retry", "next", "pause", "escape_pause"]
_COST = re.compile(r"(\d+)\s*carats?")
# "You can try again N more time(s)." (live 2026-11-16): the game's own count, 3 a career, not per race
_TRIES = re.compile(r"(\d+)\s*more\s*time")


@dataclass(frozen=True)
class RetryOffer:
    """What the Try Again offer showed."""

    try_again: bool  # the Try Again button is on screen
    alarm_clock: bool  # the words name an alarm clock and no carats: the retry is free
    carat_cost: int | None  # carats the words ask for; 0 = an alarm clock; None = unread
    mentions_carats: bool  # "carat" anywhere in the words, spaces ignored (OCR splits words)
    words: str = field(default="", compare=False)  # the words read, lower case: evidence, not identity
    tries_left: int | None = field(default=None, compare=False)  # the game's "N more time(s)"; None = unread


@dataclass(frozen=True)
class RetryChoice:
    action: RetryAction
    reason: str
    rule: str = RETRY_RULE


def parse_offer(text: str, try_again: bool) -> RetryOffer:
    """The offer's words: 'N carats' is a price, 'alarm' with no carat is a free retry (old reader lines 1655-1659)."""
    words = " ".join(text.lower().split())
    carats = "carat" in words.replace(" ", "")
    m = _COST.search(words)
    cost: int | None = int(m.group(1)) if m else None
    alarm = "alarm" in words and not carats
    if cost is None and alarm:
        cost = 0
    t = _TRIES.search(words)
    return RetryOffer(
        try_again=try_again,
        alarm_clock=alarm,
        carat_cost=cost,
        mentions_carats=carats,
        words=words,
        tries_left=int(t.group(1)) if t else None,
    )


def retry_choice(
    offer: RetryOffer,
    *,
    goal_race: bool | None,
    goal_met: bool | None,
    placing: int | None = None,
    retries: int = 0,
    retry_optional: bool = False,
) -> RetryChoice:
    """Retry, go on (Next), pause, or Escape and pause. `goal_race` None: unknown whether the race was the goal's."""
    if offer.mentions_carats or (offer.carat_cost or 0) > 0:
        cost = f"{offer.carat_cost} carats" if offer.carat_cost else "carats"
        return RetryChoice("escape_pause", f"the retry offer mentions {cost}: never spent (owner decides)")
    if goal_race:
        failed = None if goal_met is None else not goal_met
    else:
        failed = None if placing is None else placing > RETRY_PLACING
    if failed is None and offer.try_again and any(w in offer.words for w in TRY_AGAIN_WORDS):
        goal_race, failed = True, True  # the game offers Try Again only after a lost goal race
    allowed = bool(goal_race) or retry_optional
    if failed and allowed and offer.try_again:
        if retries >= MAX_RETRIES_PER_RACE:
            return RetryChoice("pause", f"this race was retried {retries} times already (cap {MAX_RETRIES_PER_RACE})")
        if offer.tries_left == 0:
            return RetryChoice("pause", "Try Again shows with 0 tries left: a misread, never tapped blind")
        if offer.carat_cost is None and not offer.alarm_clock:
            return RetryChoice("pause", "the retry's cost is unread and no alarm clock is named: it may cost carats")
        what = "goal" if goal_race else "optional"
        n = f"{retries + 1}/{MAX_RETRIES_PER_RACE}"
        if offer.tries_left is not None:
            n += f", {offer.tries_left} left this career"
        return RetryChoice("retry", f"lost {what} race: retry with an alarm clock ({n})")
    if failed and goal_race and not offer.try_again:
        return RetryChoice("pause", "a lost goal race and no Try Again on screen: the career may end here")
    if failed is None and goal_race is not False and offer.try_again:
        return RetryChoice("pause", "a retry is offered but the race outcome is unread: Next could end the career")
    return RetryChoice("next", "no retry: " + ("the goal is met" if goal_met else "not a lost goal race"))
