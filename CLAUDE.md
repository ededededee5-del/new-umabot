# Umabot

A screen-reading bot that plays Career mode in Umamusume: Pretty Derby (Steam, Global, Windows). Design: `docs/superpowers/specs/2026-11-12-umabot-design.md`. Background research: `docs/research/`.

## Hard rules

- **Never spend carats.** Any confirm dialog with a carat cost gets Cancel, and the bot pauses. TP, alarm clocks and items may be spent.
- Input is mouse/keyboard, or (owner's decision, 2026-11-14) taps sent through the game's own UI event system by the project's own Hachimi plugin `plugins/umabot_input` (built here, so Claude may copy it into the game's `hachimi` folder; it only taps points or reports what's under them, and every tap passes the same Actor checks, carat guard included). The bot never talks to game servers.
- When the bot is unsure (unknown screen, OCR number fails sanity checks), it stops and saves the frame. It never guesses.
- master.mdb is opened read-only, from a copy.
- Code from any reference bot may be copied, whatever its licence (MIT, GPL, AGPL, unlicensed): the owner's decision, 2026-11-14, for this private personal project. Keep a comment naming the source repo and file on everything copied, and don't publish or share the bot without checking those licences first.

## How work is organised (owner, 2026-11-26)

- **Read [docs/STATUS.md](docs/STATUS.md) first.** It is the one page that says what is in flight, what is next and
  what waits on the owner. Put a line in its "Now" table when you start a piece of work and take it out when you
  finish. Never edit an area someone else's line names.
- **One trunk: `restart`** (`origin/restart`). Work on a short branch off it, merged back as soon as it is tested; a
  one-commit fix may go straight on it. No long-lived branches. Push only with the owner's yes.
- The owner works mostly in **Studio** (a local agent-team app on their own Claude Code). Its Umabot playbook points
  here: this file, STATUS and the decision log are the shared rules for Studio missions and Claude sessions alike.
- This file wins over any skill, plugin or playbook that says otherwise (for example a skill naming another
  "usual branch").

## Speed and rank standards (owner, 2026-11-21)

Every change that aims at speed or rank follows these. The work list is
`docs/superpowers/specs/2026-11-21-speed-and-rank-roadmap.md`.

- **Measure first.** Minutes per career and seconds per step (by phase and by screen kind) before and after, from the
  run logs. A speed claim without the before/after table isn't a result.
- **A speed change never changes a read or a decision.** Prove it on the replay set and the fixtures: the same screen,
  the same read and the same pick on every frame. A difference is a bug, not a trade-off.
- **Safety wins.** If a speed-up and a safety check conflict (carat guard, stop-when-unsure, the input gate), safety
  stays and the conflict is written down in the change's note.
- **Rank changes go through the simulator first:** paired seeds, 300+ careers, a holdout, and the pass rule written
  before the run. Score on P(rating >= SS 17,500), mean rating as the tie-break. Calibrate the simulator against live
  careers before trusting a retune. The owner confirms live.
- **Never edit, skip or loosen a test or an expected decision** to make a change pass. Fix the code.
- **Report per change:** minutes per career before/after, the simulated rating (mean, P>=SS, P>=SS+), tests passed,
  and what the owner should check live next.

## Which skill or command to use when

| Stage | Use |
|---|---|
| New feature or behaviour change | `superpowers:brainstorming`, then `superpowers:writing-plans` |
| Carrying out a plan | `superpowers:subagent-driven-development` (or `superpowers:executing-plans`) |
| Writing code | `superpowers:test-driven-development`; fixture screenshots in `tests/fixtures/` |
| Screen reading, templates, OCR | `engineering-skills:senior-computer-vision` |
| A small detector/classifier, if templates aren't enough | `engineering-skills:senior-ml-engineer` |
| Library docs (OpenCV, OCR engines, mss, pywin32) | Context7 (`resolve-library-id`, then `query-docs`) |
| Bugs, misreads, stuck bot | `superpowers:systematic-debugging` |
| Before saying something works | `superpowers:verification-before-completion`, plus a real run in the game |
| Reviewing changes | `/code-review`, `superpowers:requesting-code-review`, `/security-review` for input/clicking code |
| Tuning scoring weights (milestone 3+) | `/autoresearch-agent:setup` with the scoring config as target and the run-report command as eval; then `/autoresearch-agent:ar-loop` |
| Analysing logged runs | `engineering-skills:senior-data-scientist` |
| Game rules and terms (training, events, races, skills, scenarios, CM, rank) | `uma-domain` (project skill) |
| Game mechanics, CM meta research | `anthropic-skills:deep-research` |
| Looking at or driving the game during development | `anthropic-skills:computer-use` (grant `umamusumeprettyderby.exe`) |
| Packaging game knowledge for future sessions (after milestone 1) | `anthropic-skills:skill-creator` to make an `umabot-dev` project skill |

| Comparing competing approaches (e.g. OCR engines, scorers) side by side | `agenthub` (`/agenthub:hub-init`, `/agenthub:spawn`, `/agenthub:eval`) |
| Slow turns / capture or OCR latency | `engineering-advanced-skills:performance-profiler` |
| Proving a test really catches the bug | `engineering-skills:red-green-proof`; hostile review: `engineering-skills:adversarial-reviewer` |
| Test strategy for vision fixtures | `engineering-skills:senior-qa` |
| Charts of run results | `dataviz` |
| Reading Umamusume guide videos | `watch` skill or the YouTube transcriber plugin |
| Testing the `umabot-dev` project skill | `engineering-advanced-skills:skill-tester` |
| Roster/run spreadsheets | `anthropic-skills:xlsx` |
| Recalling past sessions (incl. the old UmaBot) | `episodic-memory` search, claude-mem `search` |
| Duplicate code cleanup | `superpowers-lab:finding-duplicate-functions`, `/simplify` |

The GSD skills are not used in this project. They overlap with superpowers.

## Reference material (read and copy freely; run only after a review)

- `C:\Users\edede\uma_ref\A` (~60 bots), `C` (helpers, OCR, event tools), `D` (data, simulators), `INDEX.json` (licence, platform per repo).
- `C:\Users\edede\uma_ref\own\umabot`: the owner's old UmaBot (fresh build chosen over it; borrow code only).
- Copying code is allowed from any of them, any licence (personal project). Add a comment naming the source repo and file.
- Running a reference bot is allowed (owner, 2026-11-14) after its code has been checked for anything harmful (network calls, file writes outside its folder, credential or account access, obfuscated or downloaded code, install scripts). Record each review with `python -I .claude/hooks/guard_uma_ref.py --record <repo> --note "..."`; the guard hook blocks unreviewed repos and repos changed since their review. Install their dependencies in their own venv, never the project's `.venv`. Never point one at the live game or the owner's account without the owner's OK for that run: other bots can click anything, carats included.
- Owner's reference material (2026-11-13): `docs/reference/README.md`. It covers per-trainee Grand Concert plans (`data/trainee_guide.xlsx` → `data/trainee_plans.json`), game formulas and the rating table (`docs/reference/game-knowledge/`), and Erzzy's Global reference document. M4 decisions use these.

## Notes vault (Obsidian)

The owner opens the whole repo as an Obsidian vault; [Home.md](Home.md) is its start page.

- At the start of a session, read `docs/notes/inbox.md` (the owner's notes to Claude) and `docs/notes/decisions.md`
  (the owner's rulings). Tick inbox items you deal with and reply under them; add every new owner ruling to the
  decision log with its date and source.
- New notes (runs, soaks, milestone notes) go in `docs/notes/`, started from `docs/templates/` (Run, Soak, Milestone),
  with the template's properties filled in.
- Use normal Markdown links with relative paths (`[text](../PROGRESS.md)`), not `[[wikilinks]]`, so links work on
  GitHub too, even where the `obsidian:obsidian-markdown` skill suggests wikilinks. Link a new doc from Home.md when
  it's one the owner will look for. For `.base` tables or `.canvas` diagrams, use the `obsidian:obsidian-bases` and
  `obsidian:json-canvas` skills.
- Community plugins (Tasks, Advanced Tables) are the owner's to install in Obsidian; their code in `.obsidian/plugins/`
  stays out of git.
- **Every change goes into the vault (owner, 2026-11-26).** The vault hook (`tools/vault_log.py`) logs every file
  Claude edits or writes, and every commit, to a day log in `docs/notes/changes/`. After each task, write a change note
  `docs/notes/changes/YYYY-MM-DD-<slug>.md` from `docs/templates/Change.md`: what changed, why, how it was checked, and
  relative links to the notes it touches (spec, milestone, decision, run, memory). The Stop hook asks for it.
- **The vault is Claude's second brain.** Before a task, search it for the topic (Grep over `docs/` and Home.md; the
  latest change notes come first) and read what's there; write what you learn back into notes, not only memory.
  [Changes hub](docs/notes/changes/README.md).
- `docs/notes/claude-memory/` is a junction to Claude's memory folder on the owner's PC (not in git). The owner may
  edit those notes; their edits win.

## Game facts

- Exe: `C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby\UmamusumePrettyDerby.exe`, window title "Umamusume".
- Data: `...\UmamusumePrettyDerby_Data\Persistent\master\master.mdb` (plain SQLite). `tools/export_roster.py` exports all trainees to `data/roster.json`.
- PC layout: portrait game view on the left, side panel on the right (Log tab shows full event text; event choices list their exact effects).
- Events have Skip and Quick buttons. Use them.

## Commands

- `python tools/export_roster.py`: refresh the trainee roster from master.mdb.
