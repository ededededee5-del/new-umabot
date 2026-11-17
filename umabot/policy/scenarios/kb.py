"""Switches for the knowledge-base upgrades (docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md).

A scenario's `config.yaml` section `kb`. Every switch defaults to the behaviour before the upgrade. A switch is turned
on only when its paired simulator test passed the acceptance rule (docs/milestones/r-kb-report.md). Scenario-neutral:
every plugin offers `kb()`; scenarios without a `kb` section get these defaults.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

SkillFilter = Literal["strict", "multiplier", "multiplier_any", "multiplier_surface"]


class KbConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # U8 (KB-A 2.4): which distance/style/surface conditions a skill may name and still be bought. "strict": A/S
    # only (before). "multiplier": B or better for style and distance, scored at the aptitude multiplier.
    # "multiplier_any": any grade for style and distance. "multiplier_surface": that, with the surface relaxed too.
    skill_filter: SkillFilter = "strict"
