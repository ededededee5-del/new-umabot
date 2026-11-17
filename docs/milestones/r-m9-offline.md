# M9 offline part: report (2026-11-17, branch claude/m9-cm-929cee)

Design: `docs/superpowers/specs/2026-11-17-m9-cm-offline-design.md`. Open choices: `docs/milestones/m9-questions.md`.

## What works (tested, no game)

- `config/cm/cm22.yaml`: the CM22 plan from `docs/research/cm22-advice.md` (course 10611, Pasa ace, Grass Wonder and
  Tachyon / Nice Nature debuffers, stat targets, 27 skill picks with gain.ts lengths, the Dirt aptitude cost table).
  Every skill name checked against the catalog.
- `umabot cm-team [--db PATH] [--gains JSON]`: copies the run DB (with its WAL) to a temp folder, opens the copy
  read-only, reads finished careers (`memory`: trainee, rank, final stats, skills bought) and prints the best team
  with each slot's missing skills, stats under target and warnings. On today's DB (24 finished careers, none of the
  four CM22 trainees; Pasa's career still running) all three slots read "no finished career".
- `tools/cm_skill_check.py --plan config/cm/cm22.yaml --out data/cm/cm22_gains.json`: re-runs gain.ts for every
  plan skill (tested with a stub; not run against gain.ts in this session: node_modules is only in the main checkout).
- `config/cm/flow.yaml` + `umabot/meta/cm/flow.py`: register -> entries -> rewards as 12 unverified steps; the only
  answer is pause with the frame to capture. A tapping or verified step is refused at load.
- `config/dialogs.yaml`: `cm_league_select`, `cm_register_confirm`, `cm_entry_confirm`, `cm_rewards` (stop, pause,
  unverified; titles guessed, tested not to collide with any other dialog title at the registry's fuzzy threshold).

Not in the live graph: CM screens have no classifier rule or template yet, so no `Screen` ids or `graph.yaml` edges
were added (an edge needs a real target). Each flow step moves into the graph once its frames exist.

## Screens the PC session must capture (full-screen, 2+ frames each; Cancel every confirm)

1. Home with the Race tab open, the CM banner visible.
2. CM top page: before registration, during a round (Entry lit), Entry greyed (no entries left), after a round
   (Reward lit).
3. League Selection page and its confirm dialog.
4. Team edit page with 0 and 3 members; the Veteran picker list (top, and scrolled once).
5. Register confirm dialog.
6. Entry confirm dialog with entries left, and whatever shows with none left: check it for carats.
7. Opponent list / race start button.
8. CM race view (skip button) and the placing screen.
9. Round result (a win and a loss) and each Next page back to the CM top.
10. Reward page, rewards list, and the popup after claiming (it gives carats: needs the reward-popup rule).
11. Finals entry page and its confirm.
