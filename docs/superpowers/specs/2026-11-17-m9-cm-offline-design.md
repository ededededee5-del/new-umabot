# M9 Champions Meeting: offline part (design, 2026-11-17)

Scope (session brief 3, `docs/milestones/session-briefs.md`): what can be built without the game. No CM input is sent:
every CM screen step pauses until the PC session has captured it.

## Pieces

| Piece | Where | What |
|---|---|---|
| CM plan (data) | `config/cm/cm22.yaml` | The CM spec (course 10611, Tokyo dirt 1600, left, winter, snow, soft), the team slots (El Condor Pasa ace; Grass Wonder and Agnes Tachyon / Nice Nature debuffers), stat targets, skill picks with their gain.ts lengths, the surface-aptitude cost table. Copied from `docs/research/cm22-advice.md`; no game data in code. |
| Plan loader | `umabot/meta/cm/plan.py` | pydantic models, validated at load (`PlanError` names the slot). |
| Veterans | `umabot/meta/cm/veterans.py` | Finished careers from the run DB: copies the DB (and its WAL) to a temp folder and opens the copy read-only. A veteran is the `memory` row of a finished career: trainee, rank, rating, final stats, skills bought. |
| Team picker | `umabot/meta/cm/team.py` | Scores each veteran for each slot in lengths (バ身) and picks the team with the highest total, one character per team. Report: team, per-slot gaps, what to play next. |
| Skill gains refresh | `tools/cm_skill_check.py --plan` | Re-runs gain.ts for every plan skill at the slot's target stats and style, writes `--out` JSON; the picker reads it over the plan's numbers. |
| Screen flow | `config/cm/flow.yaml`, `umabot/meta/cm/flow.py` | Home → CM top → league → team registration → entries → result → rewards, as steps. All `verified: false`: the runner's only answer is pause (with the frame to capture). |
| CM dialogs | `config/dialogs.yaml` (`cm_*`) | Registration, entry, league and reward-claim dialogs: unverified, `stop`, pause. |
| CLI | `umabot cm-team` | Prints the team report from a copy of the run DB. |

## Score (lengths, higher is better)

`score = Σ best gain per skill group owned + surface term − shortfall term`

- Skills: a plan skill counts when it is in the career's `skills_bought`, or it is the trainee's own unique
  (`unique: true` and the roster's `unique_skill` for that card). A `group` (gold and its white: Neck and Neck /
  Head-On) counts once, its best owned member.
- Surface term (slots with `surface_counts: true`, the ace): the plan's `surface_lengths[aptitude]`, aptitude from
  `data/roster.json` (base, before pink sparks: the run DB doesn't record the legacy).
- Shortfall: `shortfall_lengths_per_100 × Σ max(0, target − stat) / 100`. The weight is a placeholder (questions file).
- A stat under a slot's `floors` (ace stamina 600: HP survival) is flagged, not scored: gain.ts has no HP model.
- `open_rank_max` (Open League rank limit), when set, drops veterans ranked above it.

Why lengths: the gain.ts numbers in the advice doc and the surface table share that unit, so one sum compares a
Dirt-B Pasa with good skills against a Dirt-A one with fewer. Treat it as relative value, not a race outcome.

## Choices made without the owner (questions file)

League; the shortfall weight; whether veterans not played by the bot (in-game Veteran list) should count; whether
a dirt-native ace (Haru Urara) should be an open slot.
