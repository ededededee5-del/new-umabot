"""The decision log (spec 4.6): every policy decision goes to the run DB's `decisions` table with the hash of the
config and the playbook commit it was made under, so a later run can tell which rules and weights produced it."""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from umabot.core.config import ROOT
from umabot.policy.types import Candidate, TurnDecision
from umabot.telemetry.rundb import DecisionRow, Layer, RunDb

PLAYBOOK = "docs/reference/grand-concert-playbook.md"
GIT_TIMEOUT_S = 5.0  # a stuck git must not stop a career from starting


def config_hash(paths: Sequence[Path]) -> str:
    """sha1 of the files' bytes, in the order given: 12 hex digits."""
    h = hashlib.sha1()
    for p in paths:
        h.update(Path(p).read_bytes())
    return h.hexdigest()[:12]


def playbook_commit(root: Path = ROOT) -> str:
    """The short hash of the last commit that touched the playbook; "unknown" when git can't say."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%h", "--", PLAYBOOK],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    text = out.stdout.strip()
    return text if out.returncode == 0 and text else "unknown"


def _candidate(c: Candidate) -> dict[str, object]:
    return {"key": c.key, "value": c.value, "terms": dict(c.terms), "rules": list(c.rules)}


class DecisionLog:
    def __init__(self, db: RunDb, career_id: str, config_hash: str, playbook_commit: str, shadow: bool) -> None:
        self.db = db
        self.career_id = career_id
        self.config_hash = config_hash
        self.playbook_commit = playbook_commit
        self.shadow = shadow
        self.last: DecisionRow | None = None  # the latest row this log wrote

    def write(
        self,
        turn: int | None,
        screen: str,
        decision: TurnDecision | None = None,
        *,
        layer: Layer | None = None,
        inputs: Mapping[str, object] | None = None,
        chosen: str | None = None,
        rules: Sequence[str] = (),
    ) -> DecisionRow:
        """A `TurnDecision` fills layer, candidates (removed ones too, with `removed: rule`), rules and chosen."""
        candidates: list[dict[str, object]] = []
        if decision is not None:
            layer = decision.layer
            chosen = decision.chosen.key
            rules = decision.rules
            candidates = [_candidate(c) for c in decision.candidates]
            candidates += [{"key": r.key, "removed": r.rule, "why": r.why} for r in decision.removed]
        if layer is None:
            raise ValueError("a decision row needs a layer (give a TurnDecision or layer=)")
        if chosen is None:
            raise ValueError("a decision row needs what was chosen (give a TurnDecision or chosen=)")
        row = self.db.decision(
            self.career_id,
            turn,
            screen,
            layer,
            inputs or {},
            candidates,
            list(rules),
            chosen,
            config_hash=self.config_hash,
            playbook_commit=self.playbook_commit,
            shadow=self.shadow,
        )
        self.last = row
        return row
