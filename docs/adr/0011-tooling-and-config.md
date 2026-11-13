# ADR 0011: Tooling, config and records

- Status: proposed
- Decision (prompt §12–§15):
  - Python 3.12 (prompt: 3.11+), managed with `uv`; `ruff` (lint + format), `mypy --strict` on `core/`, `policy/`,
    `perception/`; `pytest` + `hypothesis`; `pre-commit`. Coverage ≥ 85 % on `policy/` and `perception/readers/`.
  - Domain types: pydantic v2, frozen. Config: `config/*.yaml` validated by pydantic; every weight and threshold has a
    comment and a unit; safe values hot-reload.
  - Logs: `structlog` JSON with run/career/turn IDs. Run DB: SQLite (every turn's state, options, utilities, choice,
    outcome). Screenshots saved on low confidence, unknown screen, recovery and every career result.
  - CLI: `typer` (`run`, `calibrate`, `replay`, `label`, `bench`, `report`, `export-data`).
  - CI: GitHub Actions needs a private GitHub repository, which needs the owner's OK to create and push. Until then a
    `tools/check` script runs the same checks locally and pre-commit runs them on commit.
- Consequences: New dev dependencies (uv, ruff, mypy, hypothesis, pydantic, PyYAML, structlog, typer). The first
  build's TOML settings move to YAML.
