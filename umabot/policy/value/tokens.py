"""Grand Concert performance tokens in rating points (knowledge-base plan Task 6, U1).

KB-A 8.3: a token is worth about 0.6 stat early and 0.3 late, more for the type the next song is short of. Tokens buy
techniques (stats, energy, skill points) and songs (Great Success +10 all stats at each concert, and the friendship
bonus that multiplies every rainbow). KB-B Part C: about 2 tokens buy 1 stat, and lessons cost less early.

Visual counts as scarce always, because no support card earns it (planner/lessons.py SONGS_SAVE). The wallet's lowest
type counts as scarce when the wallet is known (it shows only while Lessons are open) and isn't even.
"""

from __future__ import annotations

from collections.abc import Mapping

from umabot.policy.scenarios.kb import TokensConfig

ALWAYS_SCARCE = "vi"  # Visual: the songs need it most and no support card earns it


def token_price(turn: int, last_concert: int, cfg: TokensConfig) -> float:
    """Rating points per token: early_value at turn 1, falling linearly to late_value at the last concert, 0 after."""
    if turn > last_concert or last_concert < 1:
        return 0.0
    if last_concert == 1:
        return cfg.late_value
    share = (max(turn, 1) - 1) / (last_concert - 1)
    return cfg.early_value + (cfg.late_value - cfg.early_value) * share


def scarce_types(wallet: Mapping[str, int] | None) -> set[str]:
    out = {ALWAYS_SCARCE}
    if wallet and len(set(wallet.values())) > 1:
        low = min(wallet.values())
        out |= {t for t, v in wallet.items() if v == low}
    return out


def token_value(
    gain: Mapping[str, int], wallet: Mapping[str, int] | None, turn: int, last_concert: int, cfg: TokensConfig
) -> float:
    """The rating points of these token gains: points x price, x scarce_mult for a scarce type."""
    price = token_price(turn, last_concert, cfg)
    if not price:
        return 0.0
    scarce = scarce_types(wallet)
    return sum(n * price * (cfg.scarce_mult if t in scarce else 1.0) for t, n in gain.items() if n > 0)
