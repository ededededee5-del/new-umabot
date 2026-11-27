"""tools/sim_ab.py `--deck own`: each trainee on her own deck (docs/reference/trainee-runs.md, data/trainee_decks.json)."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import sim_ab  # noqa: E402

from umabot.sim.data import deck_from  # noqa: E402


def test_every_deck_name_in_trainee_decks_has_cards() -> None:
    names = set(json.loads((ROOT / "data" / "trainee_decks.json").read_text(encoding="utf-8"))["decks"].values())
    assert names <= set(sim_ab.OWN_DECKS)


@pytest.mark.parametrize("card", sim_ab.EVAL_FIVE)
def test_own_deck_is_six_legal_cards_with_light_hello_borrowed(card: str) -> None:
    deck = sim_ab.deck_for("own", card)
    assert len(deck) == 6
    assert "Light Hello" in str(deck[-1][0])
    deck_from(deck, card.split("] ")[-1])  # the game's rules: no repeat, not the trainee's own character


def test_kitasan_gets_long_k_and_grass_wonder_speed() -> None:
    kitasan = [str(k) for k, _ in sim_ab.deck_for("own", "[Gilded Shrine to Glory] Kitasan Black")]
    grass = [str(k) for k, _ in sim_ab.deck_for("own", "[Stone-Piercing Blue] Grass Wonder")]
    assert any("Narita Top Road" in k for k in kitasan) and not any("Fire at My Heels" in k for k in kitasan)
    assert any("Fire at My Heels" in k for k in grass)


def test_other_decks_pass_through() -> None:
    assert sim_ab.deck_for("live", "[Gilded Shrine to Glory] Kitasan Black") == sim_ab._sim_deck(
        "live", 4, "[Gilded Shrine to Glory] Kitasan Black"
    )
