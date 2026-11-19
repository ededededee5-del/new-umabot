# The owner's knowledge bases (2026-11-17)

Two files the owner supplied on 2026-11-17. They're copied here byte for byte (sha256 prefixes `b9e04f9e…` and
`e11f88ba…`). Nothing here is code the bot runs.

| File | What it holds | How to read it |
|---|---|---|
| [`UMAMUSUME_BOT_KNOWLEDGE_BASE.md`](UMAMUSUME_BOT_KNOWLEDGE_BASE.md) (A, ~930 KB) | Parts 0–10 are rules: Global state, the exact rating math, stats and race mechanics, training mechanics, inheritance, scenario playbooks (URA, Unity, Trackblazer, Grand Concert, Grand Masters), event policy, a turn decision algorithm, CM notes and a UG checklist. Part D (D1–D14) is data: turn calendar, rank thresholds, caps, base training values, race calendar, roster, support cards, skills, epithets, affinity, Trackblazer shop, Grand Concert lessons, course geometry, event choices | Read lines 1–480 in full. Search Part D by its `## D<n>` header. Don't load it whole |
| [`UMAMUSUME_YOUTUBE_KNOWLEDGE_BASE.md`](UMAMUSUME_YOUTUBE_KNOWLEDGE_BASE.md) (B, ~110 KB) | Parts A–N are rules from 46 creator guide transcripts: Grand Masters playbook, extra Grand Concert / Trackblazer / Unity rules, universal habits, parents and sparks, skills, Team Trials, CM notes, support cards, Independent Training. Part V is a list of 403 videos | Read Parts A–N |

## Provenance

- A: Global master.mdb (snapshot 2026-09-07), uma-tools (2026-11-08), UmaTools (2026-11-17), GameTora, uma.guide,
  and the KuromiAK race-mechanics doc. Its own section "Data provenance & accuracy notes" says which parts are exact
  and which are heuristics.
- B: creators' numbers, paraphrased. They're empirical and approximate. B says its own numbers lose to A's exact data.

## How they compare with the repo (gap analysis, 2026-11-17)

| A appendix | Repo equivalent | Finding |
|---|---|---|
| D2 rank thresholds, 2.2 stat-score table | `umabot/policy/value/rating.py`, `game-knowledge/data/` | Identical |
| D3 caps, D12 Grand Concert lessons | `grand_concert/data/` | Identical (D12 differs only in a key name) |
| D5 race calendar | `data/sim/races.json` | Identical (428 race-turns) |
| D13 course geometry | `tools/sim/uma-skill-tools/data/course_data.json` | All 119 courses present |
| D8 skills | `game-knowledge/data/skill_rating_global.csv` | A is newer: about 10 skills missing from the repo (plan Task 3) |
| D10 affinity | `data/affinity.json` | **The repo is better.** A lacks 5 newer trainees, 350 pairs score lower, and 280 relation types have no members |
| D14 events | `data/events.json` | About 107 titles missing from the repo, mostly JP-only Grand Masters / L'Arc (plan Task 4) |

## Known errors in these files

- A's D4 rest rows (+30/+20/+10 energy) contradict A's own Part 4.3 (rest usually +50). Don't import them as they are.
- B says summer-camp rest is +50. master.mdb and A say +40.
- A's D10 affinity is incomplete (above).

## Rules for using them

- Where they disagree, master.mdb-derived data beats creator numbers. Our own logs and on-screen reads beat both.
- A value the simulator tuned (`grand_concert/config.yaml`) changes only through the acceptance rule in
  `docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md`. A or B number never replaces one directly.
- Cite the section on every number taken from them, for example `# KB-A 8.3` or `# KB-B Part C`.
