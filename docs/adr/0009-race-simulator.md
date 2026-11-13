# ADR 0009: Race simulator

- Status: proposed (the owner should confirm the licence reading below)
- Context: Prompt §8.6 and §9 want skills valued by expected length gained in a race simulator. uma-skill-tools
  (alpha123, GPL-3.0) runs without a browser; its CLI runs a race with and without a skill and reports the gain
  (min/max/mean/median). Its Global data (2026-11-08) is fresher than the kachi-dev fork (2026-07-07, which doesn't build
  from the local clone). Estimated 1–5 s per skill: too slow inside a turn. It simulates one runner.
- Decision: Run uma-skill-tools as a separate Node process over JSON, from its own copy in `tools/sim/` (fetched from its
  public repository, never from the reference folder), offline: precompute skill values per (track, stat line, style,
  aptitude) ahead of the skill shop and cache them in SQLite. No code is copied (ADR 0004). CM team win rates need our
  own multi-runner estimate, designed in M9.
- Consequences: Node.js becomes a dependency for skill valuation. If the owner reads the GPL differently, the fallback
  is hand-tuned skill weights from master.mdb data.
