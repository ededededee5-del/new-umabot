# Milestone session briefs (2026-11-17)

Owner's plan: one local Claude Code session per milestone, each in its own worktree cut from `restart`, doing only
its milestone, sending no messages while working and one short report at the end. The PC session keeps the only live
game: it tests each finished branch live and merges it. Start each from the Claude desktop app (New session, this
project, worktree on, base branch `restart`) and paste its brief below.

## Rules for every session (paste with each brief)

- Do only the milestone below. Note anything else in your final report; don't fix it.
- NEVER touch the game: don't launch it, click it, capture it, or run `umabot run` / `loop` / `nav` live. Never run a
  reference bot. Another session owns the game.
- Never spend carats. Don't change `config/umabot.yaml` (`dry_run: true` stays). master.mdb only read-only, from a copy.
- Read `CLAUDE.md`, the `umabot-dev` and `uma-domain` skills first. Work test-first; the whole suite must still pass
  (`.venv\Scripts\python -m pytest -q`; ruff and mypy run in the pre-commit hook).
- Reference code in `C:\Users\edede\uma_ref` (`A` bots, `C` helpers, `D` data, `INDEX.json`) may be copied, any
  licence, with a comment naming the source repo and file.
- Commit on your own branch only: no push, no merge into `restart`, no PR.
- Send NO messages while working and ask no questions. Anything for the owner goes in
  `docs/milestones/<milestone>-questions.md`; carry on with the rest. Finish with ONE report of at most 8 lines: branch,
  commits, what works, test result, what the PC session must capture or test live.

## 1. M8: the other career scenarios

Port Unity Cup, Make a New Track (MANT) and URA Finale (Trackblazer if a reference bot has it) into the scenario
plug-in slot `umabot/policy/scenarios/` (today `grand_concert/` and `base.py`; read both and the `add-scenario-plugin`
skill). Improve slightly on the reference logic where clearly better. Selectable by `career.scenario`; Grand Concert
behaviour unchanged. Screens and templates that need live frames: register them unverified (pause only) and list the
frames to capture.

## 2. Packets: decode CarrotBlender's game messages

`umabot/device/packets/decoder.py` receives the game's decrypted messages (CarrotBlender, UDP 127.0.0.1:17229) but
decoding fails (msgpack). Captures: `C:\Program Files\New umabot\runs\*\packets.jsonl` (42 runs; account ids already
redacted; NEVER commit a capture or any account id, and keep fixtures synthetic or fully redacted). Research:
`docs/research/umabot-speedups/02-game-state-packets.md`, `10-plan-update.md`; reference parsers in `uma_ref` (e.g.
CarrotJuicer/UmaLauncher-style readers). Done: decode turn state (stats, energy, mood, turn, training options, event
choices) into the bot's `TurnState`-like objects, with tests, behind a reader the bot can use alongside screen reading
(screen reading stays the fallback; no behaviour change while the packet path is off by default). The bot never talks
to game servers: read the local capture only.

## 3. M9: Champions Meeting module (offline part)

Design and build what can be done without the game: picking the team from finished careers (run DB
`runs/umabot.sqlite`, read-only copy), the CM22 plan (`docs/research/cm22-advice.md`: Tokyo dirt 1600, El Condor Pasa
ace, Grass Wonder and Agnes Tachyon debuffers), `tools/cm_skill_check.py`, and the screen flow for register -> entries ->
rewards as graph/dialog entries left unverified (pause only). Use `superpowers:brainstorming` briefly with what's in
the repo (don't ask the owner; record open choices in the questions file). List the screens the PC session must
capture.
