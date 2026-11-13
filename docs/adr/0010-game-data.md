# ADR 0010: Game data

- Status: proposed
- Context: Prompt §11 asks for a GameTora scraper with versioned catalogs and patch diffing. The owner's Global
  master.mdb already has trainees, supports, skills, races, goal races, event titles and owners, and the Champions
  Meeting schedule and conditions. Event option effects are not in master.mdb; the Steam side panel shows them on
  screen. GameTora scrambles its event data.
- Decision: master.mdb (read-only, from a copy) is the primary source; exporters write versioned catalogs to
  `data/catalog/<date>/` and diff them on game updates (new cards, skills, events → a gap report; the bot keeps running
  with safe defaults). Event effects come from the screen; AkiraVD's bundled event file (MIT, GameTora-derived, with
  attribution) is the fallback for chain-event overrides and unreadable panels. No scheduled scraper; GameTora is checked
  by hand once per patch. Game data is never hard-coded.
- Consequences: Nothing runs against GameTora automatically. Course geometry for the simulator comes with its install.
