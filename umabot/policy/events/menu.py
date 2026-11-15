"""Menu events: choices without an Effects panel, told apart by their words (live 2026-11-14, M4.1 Task 13).

The Grand Concert tutorial opens with "Yes, I'd like to know more." / "No, I think I'm okay.", then (if you ask) a
topic menu that ends on "That's all, thank you.", then "Are you sure?" with "Yep!" / "On second thought...". Picking a
topic or "On second thought..." brings the menu back, so the bot takes the phrase that leaves.
"""

from __future__ import annotations

# Phrases that leave an explanation menu. From the owner's old UmaBot (uma_ref/own/umabot, uma_bot/game/rules_base.py,
# EXIT_PHRASES), which played Grand Concert careers.
EXIT_PHRASES = (
    "that's all",
    "that is all",
    "thats all",
    "no need",
    "no thanks",
    "no, thanks",
    "i'm good",
    "skip the",
    "i'm okay",
    "i am okay",
    "im okay",
)
# "Are you sure?" after leaving: the answer that agrees. The idea (not code) is uma-auto-plus's tutorialTwoOptionChoice
# (GPL-3.0, ideas only): a two-option tutorial whose first option starts with "yep" takes it.
CONFIRM_PHRASES = ("yep",)
# The Acupuncturist asks "reconsider?" after a pick: the choice without "reconsider" accepts it, or the question comes
# back forever. From the old UmaBot (uma_bot/game/decide/events.py `choose_event`, after Umaplay's 'reconsider'
# loop), which asked it only inside that event.
RECONSIDER = "reconsider"
RECONSIDER_EVENT = ("acupuncturist", "no worries")  # words of the event's title


def _norm(label: str) -> str:
    return label.lower().replace("\u2019", "'").replace("|", "i").strip()


def menu_choice(labels: tuple[str, ...], title: str = "") -> tuple[int, str] | None:
    """(1-based choice, rule) when a label leaves or confirms leaving a menu; None when none does."""
    norm = [_norm(lab) for lab in labels]
    if all(w in _norm(title) for w in RECONSIDER_EVENT) and any(RECONSIDER in lab for lab in norm):
        for i, lab in enumerate(norm, 1):
            if RECONSIDER not in lab:
                return i, "menu_reconsider"
    for i, lab in enumerate(norm, 1):
        if any(lab.startswith(p) for p in CONFIRM_PHRASES):
            return i, "menu_confirm"
    for i, lab in enumerate(norm, 1):
        if any(p in lab for p in EXIT_PHRASES):
            return i, "menu_exit"
    return None
