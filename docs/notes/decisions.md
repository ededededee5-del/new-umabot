# Owner decisions

The owner's rulings, newest at the bottom, each with its date and where it came from. Claude adds a line whenever the
owner decides something (in chat or in the [inbox](inbox.md)). The hard rules in [CLAUDE.md](../../CLAUDE.md) still
apply as written; this log says when and why each one was decided. If a ruling changes, add a new line that names the
one it replaces; don't edit the old one.

Back to [Home](../../Home.md).

| Date | Decision | Source |
|---|---|---|
| 2026-11-12 | Build a new screen-reading bot instead of continuing the old UmaBot; the old one is only a blueprint to borrow code from | chat; [Umabot design](../superpowers/specs/2026-11-12-umabot-design.md) |
| 2026-11-12 | Restart from the master prompt: Steam PC only (no MuMu/ADB), keep the pywebview desktop app as the UI | [Master prompt](../MASTER_PROMPT.md); [ADR 0001](../adr/0001-steam-only-device.md), [ADR 0003](../adr/0003-desktop-app-ui.md) |
| 2026-11-12 | Never spend carats, free or paid. TP, alarm clocks and items may be spent | [ADR 0002](../adr/0002-never-spend-carats.md) |
| 2026-11-12 | The owner picks the trainee, support deck and parents for now | chat |
| 2026-11-12 | Design and ADRs approved ("Approve, start M0") | [Progress](../PROGRESS.md) |
| 2026-11-13 | While the owner is away, Claude makes the calls and records them; still never carats, payments or publishing outward | chat |
| 2026-11-13 | Other scenarios than Grand Concert matter less: their plugins (M8) may reuse other bots' code | chat |
| 2026-11-13 | M4 targets Grand Concert, not URA. Quality bar: consistent S and S+ (S ≥ 14,500, S+ ≥ 15,900) | [M4 design](../superpowers/specs/2026-11-13-m4-grand-concert-design.md) |
| 2026-11-13 | Bad starts: keep playing; restart only on a really bad start (playbook GC-RESTART-01..03) | [Grand Concert playbook](../reference/grand-concert-playbook.md) |
| 2026-11-13 | All 115 trainees in the guide are fair game; only "N" in "Use? (Y)" excludes one | [Reference README](../reference/README.md) |
| 2026-11-13 | Before live runs, minimise Discord (it pauses the bot when it comes to the front); never close it | chat |
| 2026-11-14 | Code from any reference bot may be copied, any licence; keep a comment naming the source; don't publish without checking licences | [CLAUDE.md](../../CLAUDE.md) |
| 2026-11-14 | Reference bots may be run after a review for anything harmful, in their own venv, never against the live game without the owner's OK for that run | [CLAUDE.md](../../CLAUDE.md) |
| 2026-11-14 | Game mods and packet capture are allowed as a state source (Hachimi Edge + CarrotBlender, CarrotJuicer, UmaLauncher). The owner installs them; screen reading stays as the fallback | [CLAUDE.md](../../CLAUDE.md); [plan update](../research/umabot-speedups/10-plan-update.md) |
| 2026-11-14 | Taps may go through the project's own Hachimi plugin `plugins/umabot_input`, passing the same Actor checks | [CLAUDE.md](../../CLAUDE.md) |
| 2026-11-17 | Refine what exists first; new features wait in [features later](../features-later.md) | [Features later](../features-later.md) |
| 2026-11-18 | The whole repo is the Obsidian vault; Claude's memory is linked in at `docs/notes/claude-memory/` | chat |
| 2026-11-18 | App Go Live test: not yet (live runs go through `umabot loop` for now) | chat (date approximate) |
| 2026-11-18 | Speed-up switches stay off for now ("leave them for now") | chat (date approximate) |
| 2026-11-18 | Supervised soak approved ("Yes, run the soak"); stopped after career 3 for the owner's break; careers 4-5 only when the owner says so | chat; [soak note](soak-2026-11-18.md) |
| 2026-11-18 | The Wit-spam video was for review only: not to be built into the bot | chat |
| 2026-11-18 | The old UmaBot's Rank / Ace / Parent career goals go to features later | chat; [features later](../features-later.md) |
| 2026-11-19 | Do all the work that doesn't need the game now; once the owner is in bed, Claude may start the work that needs the game open (incl. the app's Go Live test as careers 4-5) | chat |
| 2026-11-20 | Rule 3 removed from CLAUDE.md (replaces the 2026-11-14 game-mods line above): no longer "the owner installs game-side files; Claude never installs, updates or copies them", and the mod and packet state-source permission went with it. Rule 2 (the project's own input plugin) stays | chat |
| 2026-11-20 | Five-career unattended soak tonight, started once the owner is in bed (`umabot loop --careers 5`, the app's live config, rotation Maruzensky + Kitasan) | chat |
| 2026-11-20 | Auto-resume on for tonight's soak: after an owner stop, the loop resumes once the PC has been idle 10 min (`safety.owner_idle_resume_min: 10`, set on the app's Bot page) | chat |
| 2026-11-21 | M7 dailies: all three (Team Trials, then daily races, then gifts and missions); Team Trials banner 2; daily races on the monies row; "Receive all" may receive gifts that contain carats (receive only, never spend). Dailies may go ahead now that the 11-21 overnight soak was clean | chat; [dailies design](../superpowers/specs/2026-11-20-m7-dailies-design.md) |
| 2026-11-21 | The old UmaBot fix prompt's useful parts (speed tips included) become this bot's standard: working rules in CLAUDE.md (Speed and rank standards), work list in the [speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md), after the M7 dailies. GC3 is already in. Supersedes 2026-11-18 "speed-up switches stay off" as a direction; each switch still gets one live check before it becomes the default (roadmap S1) | chat ("add whatever would be useful including the speed tips. Make those the standard") |
| 2026-11-21 | The four built speed switches go on one at a time, one live career each (roadmap S1 order: skip_empty_lessons, still_s 0.3, reuse_obs_s 1.5, then packets + packet_facilities) | chat ("One at a time") |
| 2026-11-21 | "Go speed": start the speed roadmap now (S0 first) | chat ("go speed.") |
| 2026-11-21 | The facility-taps change (S3/S11) to be tried; after measuring (3-6 / 16-17 selects saved a career) it wasn't built | chat ("start the facility-taps change"); [roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) |
| 2026-11-21 | Commit the S0 work with `--no-verify` on the laptop (its hooks call the main PC's venv path) and push the branch | chat ("Yes, commit + push") |
| 2026-11-22 | Build everything the roadmap allows offline on the laptop; commit and push it to the main version from the main PC at home | chat ("lets build everything and then once i get back home, we commit and push it to the main version on my main computer"); [offline build](2026-11-22-speed-rank-offline-build.md) |
| 2026-11-22 | This laptop is the temporary main PC (game on D:, Hachimi Edge 0.33.1, the input plugin built here) | chat ("could we use this computer as the temporary main PC") |
| 2026-11-22 | All speed-ups on together, no one-at-a-time and no separate baseline career (replaces 2026-11-21 "One at a time") | chat ("i want to keep them all on") |
| 2026-11-22 | Follow the old UmaBot fix prompt and the GC3 diff (re-sent): R1 on (spend every SP at Finish, prompt C.2), the bot raises its own priority (prompt's Windows tuning). Their numbers still go through this bot's simulator first: `failure_cutoff` 10 stays rejected here (-3 +- 18) | chat ("i also want to take the advice from the two documents that i sent") |
| 2026-11-22 | A 15 TP career start (a half-cost promotion) is confirmed as well as 30; any other price still pauses | chat ("Yes, accept 15 TP"), after Go Live paused on "Spend 15 TP" (TP 100 -> 85) |
| 2026-11-22 | The Grand Concert finale's "Skip the Grand Concert cutscene" box is always ticked before Start (entry `grand_concert_confirm`; unverified until a real frame is a fixture, so the next finale pauses once for it) | chat ("select the box so we always skip it") |
| 2026-11-22 | Use the other owned trainees too (29 owned, all with plans), not just Maruzensky and Kitasan; build a pile of guides (mainly YouTube) for all of them, in `docs/reference/trainee-guides/` | chat ("i would like for my other uma's to be used ... make a decent pile for all of them") |
| 2026-11-22 | Set up build: when a build's legacies can't be found or confirmed at career start, Auto-Select (as today) and notify the owner; the career still runs ([design](../superpowers/specs/2026-11-22-set-up-build-design.md)) | chat ("Auto-Select + notify") |
| 2026-11-22 | Set up build goes through the simulator first: model pink-spark inheritance, calibrate it, then a paired A/B (300+ careers, holdout) before builds are used live | chat ("Simulate first") |
| 2026-11-22 | Set up build A/Bs pass on (1) no harm to rating (P>=SS not lower by more than 1 SE, mean not lower by more than 2 SE, completion not lower by more than 1 point) and (2) the target aptitude reaching A more often by at least 2 SE; not "mean rating up by 2 SE" ([builds note](sim-2026-11-22-builds.md)) | chat ("No-harm + aptitude") |
| 2026-11-23 | Set up build revamp: a build card per trainee (photo, style, distance, purpose Rank/Sparks/Champions Meeting, the preset's support cards, a pasted GIF), option A (the page reworked in place), built by subagents on cheaper models; then spark mode, then Champions Meeting mode. Sparks/CM builds still pick legacies at career start | chat; [design](../superpowers/specs/2026-11-23-set-up-build-revamp-design.md) |
| 2026-11-25 | golden-c `bc966c119449` and `f454c739a2fd` (the same dialog, 56 s earlier) are relabelled `grand_concert_confirm` (was `concert_start`): the frame shows the "Skip the Grand Concert cutscene" box, and the label is older than that dialog (added 2026-11-22) | chat |
| 2026-11-26 | Every change Claude makes goes into the Obsidian vault so the graph grows, and the vault is Claude's second brain: a day log of every changed file and commit (`tools/vault_log.py` hook), a change note per task linked to its neighbours, and a vault search before each task | chat ("every single change you make, make sure to add it to obsidian so that i can grow my graph ... use obsidian as the second brain"); [change note](changes/2026-11-26-vault-second-brain.md) |
| 2026-11-26 | Overnight 2026-11-26: one live dailies run (plan Task 10) on the owner's game while they sleep: Team Trials, daily races with Kitasan Black as the runner, gifts and missions, all three switches on; no careers. Every stop's frame becomes a fixture and gets fixed | chat ("Dailies live, once", before going to sleep) |
| 2026-11-26 | One trunk: `m7-dailies` is merged into `restart`, the worktree retired; from now on short branches off `restart`, merged back when done | chat ("Merge into restart", after "the development of umabot feels really messy") |
| 2026-11-26 | GitHub branches whose commits are all in the trunk are deleted; anything with unmerged work stays | chat ("Yes, delete merged ones") |
| 2026-11-26 | The owner works mostly in Studio (the local agent-team app); its Umabot playbook points at the vault (CLAUDE.md, the status page, the decision log). Studio's test command and isolation default stay as the owner set them | chat ("Point playbook at vault") |
| 2026-11-30 | Studio 2.0 usage: models by job instead of Opus everywhere, at most 2 review rounds, scoped tests, two waves per night; the phone work and the VS Code theme import are dropped from 2.0 | chat ("get rid of the phone app and the code theme import. Lower the models depending on the job ... keep the 2 waves per night"); [change note](changes/2026-11-30-studio-usage-budget.md) |
| 2026-11-30 | Studio copies Serpantinum's look and sound effects (ilyamiro/serpantinum, AGPL-3.0) as an opt-in pack (UX items VO01–VO07, wave UX3); AGPL files allowed in the private app with a per-file NOTICE, third-party assets only when their own licence allows | chat ("i only want to copy how it looks and all of its visuals + SFX ... add that to the UX master prompt"); [change note](changes/2026-11-30-studio-usage-budget.md) |
| 2026-12-01 | Studio owner gate adopted: writes that could widen mission rights need the desktop window's per-launch proof; the four held branches merged, and tests that pinned ungated behaviour updated | chat ("Yes, gate and merge"); [change note](changes/2026-11-30-studio-2-night-2.md) |
| 2026-12-01 | Studio keymap conflict: UX2's keymap wins over UX1's key rules (keymap.js may hold one key listener and name Escape only as a key never bindable) | chat ("UX2 keymap wins"); [change note](changes/2026-12-01-studio-2-night-3.md) |
| 2026-12-01 | Studio night 3 (W4 + UX4, 1.9.0), then 2.0 (W5 + UX5) with the acceptance demo run live with the owner | chat ("after this, work on night 3"; "i also approve of the demo") |
| 2026-12-01 | Serpantinum shallow clone (ilyamiro/serpantinum @ b147d8d) into `%LOCALAPPDATA%\StudioDev\ref\serpantinum`, reference data only, nothing run from it; VO01–VO06 built in night 4 | chat ("Yes") |
| 2026-12-01 | Studio Kickoff: a new project plans, gets a whole-team review, then stops for the owner's approval before building (approach A: Plan mode + team review + Inbox gate; one builder) | chat ("stop and wait for me", "A", "i approve", "One builder"); [change note](changes/2026-12-01-studio-kickoff.md) |
