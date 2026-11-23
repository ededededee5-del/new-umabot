"""The Bot settings page: the app's own bot configs, built from `config/umabot.yaml` plus the owner's overrides.

`config/app_dry.yaml` (Start, the shadow run) always has `safety.dry_run: true`; `config/app_live.yaml` (Go Live, only
while Safety allows live play) has `dry_run: false` and the plugin input. Only the keys in BOT_KEYS can be overridden,
each override is kept only if the bot would still accept the config, and `config/umabot.yaml` is never written.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from umabot.core.config import UmabotConfig

# dotted key -> (label, type, the value "on" means); the "off" value is the bot's own default
BOT_KEYS: dict[str, tuple[str, type, object]] = {
    "career.packet_facilities": ("Read the other facilities from the packets", bool, True),
    "career.skip_empty_lessons": ("Skip a Lessons visit that can't buy anything", bool, True),
    "career.skill_visit_points": ("Skill points that open the skill list", int, 1000),
    "nav.reuse_obs_s": ("Reuse a screen read for this long (s)", float, 1.5),
    "nav.still_s": ("Seconds before a screen counts as still", float, 0.3),
    "nav.poll_s": ("Seconds between looks at the screen", float, 0.05),
    "career.guest_legacy": ("Borrow a followed trainer's legacy", bool, True),
    "career.select_deck": ("Use each trainee's own deck (named decks in the game)", bool, True),
    "packets.enabled": ("Record the game's packets", bool, True),
    "packets.read_state": ("Log the turn state from the packets", bool, True),
    "career.buy_skills": ("Buy skills", bool, True),
    "career.use_alarm_clocks": ("Use alarm clocks on a failed goal race", bool, True),
    "safety.owner_idle_resume_min": ("After you use the PC, resume once it's idle this long (min)", float, 10.0),
    "telemetry.timing": ("Time every step (for the speed report)", bool, True),
}
HEADER = (
    "# Written by the Umabot app from config/umabot.yaml plus Settings > Bot ({mode}). Edits here are overwritten;\n"
    "# change config/umabot.yaml or the app instead.\n"
)


def clean(overrides: Mapping[str, object]) -> dict[str, object]:
    """Known keys with a value of the right type (an int is fine for a float key; a bool is never a number)."""
    out: dict[str, object] = {}
    for key, value in overrides.items():
        spec = BOT_KEYS.get(key) if isinstance(key, str) else None
        if spec is None:
            continue
        kind = spec[1]
        if kind is bool:
            ok = isinstance(value, bool)
        elif kind is int:
            ok = isinstance(value, int) and not isinstance(value, bool)
        else:
            ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        if ok:
            out[key] = float(value) if kind is float else value  # type: ignore[arg-type]
    return out


def _load(src: Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(src).read_text(encoding="utf-8")) if Path(src).exists() else {}
    return data if isinstance(data, dict) else {}


def _valid(data: dict[str, Any]) -> bool:
    try:
        UmabotConfig.model_validate(data)
    except ValidationError:
        return False
    return True


def current_values(src: Path) -> dict[str, object]:
    """Each BOT_KEYS value as `src` (with the bot's defaults) has it."""
    try:
        cfg = UmabotConfig.model_validate(_load(src))
    except (ValidationError, yaml.YAMLError):
        cfg = UmabotConfig()
    out = {}
    for key in BOT_KEYS:
        section, name = key.split(".")
        out[key] = getattr(getattr(cfg, section), name)
    return out


def write_bot_config(src: Path, out: Path, overrides: Mapping[str, object], live: bool) -> Path:
    if Path(out).resolve() == Path(src).resolve():
        raise ValueError("the app never writes config/umabot.yaml")
    data = _load(src)
    for key, value in clean(overrides).items():
        section, name = key.split(".")
        trial = copy.deepcopy(data)
        sec = trial.get(section)
        trial[section] = {**(sec if isinstance(sec, dict) else {}), name: value}
        if _valid(trial):  # an override the bot would reject is dropped, not written
            data = trial
    safety = data.get("safety") if isinstance(data.get("safety"), dict) else {}
    data["safety"] = {**safety, "dry_run": not live}
    if live:
        inp = data.get("input") if isinstance(data.get("input"), dict) else {}
        data["input"] = {**inp, "backend": "plugin"}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(
        HEADER.format(mode="live play" if live else "watching, never clicks")
        + yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    tmp.replace(out)
    return out
