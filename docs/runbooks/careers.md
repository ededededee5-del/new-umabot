# Runbook: playing careers

## Before a session

- The game runs (Steam, window "Umamusume", 1920x1080 borderless) with Hachimi Edge and the project's input plugin
  (`plugins/umabot_input`) installed; the game may sit behind other windows (the plugin taps through Unity's UI).
  Minimised is not fine: capture needs the window drawn.
- The active deck in the game is the one to play with (the bot never edits decks); the trainee is the profile's card
  and must be selected in Trainee Select.
- Live play needs a config with `safety.dry_run: false` and `input.backend: plugin`. Never edit `config/umabot.yaml`
  for it: the desktop app writes `config/app_live.yaml` when Safety allows live play, or make a copy by hand.

- The PC (roadmap S18; `umabot checkup` reads these, and the loop logs them at its start): plugged in, Battery saver
  off, a High or Ultimate performance power plan, Game Mode on, the game at normal priority, nothing heavy running
  (downloads, encodes, other games). The bot changes none of these itself.

- Hachimi Edge speed options (roadmap S16), in `<game folder>/hachimi/config.json` (game closed; the
  [Hachimi config docs](https://hachimi.leadrdrk.com/docs/hachimi/config.html)): `target_fps` (unset = the game's own
  30) and `ui_animation_scale` (default 1.0, a UI animation speed multiplier). `umabot checkup` shows what is set. Try
  them like the bot's switches: one at a time, one supervised career each, the timing table before and after. Not
  tried live yet: watch for screens the bot reads mid-animation, taps that land early, and races or concerts that play
  differently. A fork's notes say very high animation scales skip animations instead of speeding them: stay modest.

## Run

- Desktop app: pick the profile, Start (a shadow run: decisions logged, no input), Go Live (the career loop).
- Command line:

```bash
umabot loop --trainee "[Gilded Shrine to Glory] Kitasan Black" --config config/app_live.yaml
```

Add `--resume` when a career is already in progress, `--careers N` to stop after N.

## Setting a build

Desktop app, Set up build: pick the trainee, then Style, Distance and Surface (the sparks her next careers want; any
mix, at least one) and For: Rank, Sparks or Champions Meeting. Save keeps it per trainee, Clear drops it. The page also
shows her photo, the preset's five support cards and Friend, and an optional GIF: paste a direct image link (ending in
`.gif`, not a page that shows one), and a bad link (not https, a web page, or not an image under 10 MB, checked when you Save) is reported and not stored. Only Rank careers play today: Sparks and
Champions Meeting builds are kept, but those careers play for rank until their modes exist. The legacies the build picks
are under "Legacies this build picks". Design: [set up build revamp](../superpowers/specs/2026-11-23-set-up-build-revamp-design.md).

## What the loop does by itself

| The bot stopped on | The loop |
|---|---|
| a finished career | starts a new one (TP short: drinks one Toughness 30, up to two tries) |
| the game's restart budget (3 restarts an hour) | waits 20 min, resumes |
| TP short and no Toughness 30 worked | waits 60 min, tries again |
| nothing to resume | starts a new career |
| focus / failsafe / plugin lost | waits 30 s, resumes |
| you moved the mouse or took focus (exit 4) | stops, unless `safety.owner_idle_resume_min` is set (app: Settings > Bot): then notifies you and resumes once the PC has had no input for that many minutes. The stop key always stops |
| the carat "Rewards Collected" popup after a career | notifies you; waits until you close it, then resumes |
| anything else | stops and notifies (a frame is in `runs/<run>/anomalies/`) |

Only one live bot runs at a time (`%LOCALAPPDATA%\umabot\bot.lock`); a second one refuses to start.

## When it stopped

1. Read the notification and `runs/<latest>/log.jsonl` (the bot) or `runs/<loop run>/loop.jsonl` (the loop).
2. Look at the saved frame in `anomalies/`. An unknown screen or dialog means a template or registry entry to add
   (`config/screens.yaml`, `config/dialogs.yaml`), with the frame as a fixture.
3. A carat dialog mid-career: look at it yourself. The bot pressed Escape and tapped nothing.
4. Resume with `--resume`.

## Reports

- `umabot event-report`: each career's unknown-event rate.
- `umabot career-report [--last N | --career ID]`: rating split (stat score, residual), SP left at Finish, turns by
  action, and the first Grand Concert checkpoint a stat fell short of (playbook 3.3). `umabot loop` logs the one-line
  version after every finished career.
- `umabot timing --run "runs/20261121-*" --out docs/notes/timing-<date>.md`: minutes per career, seconds per turn by
  year, and seconds per step by screen kind; runs with `telemetry.timing: true` (off by default; the app: Settings > Bot > Measuring) also
  split each step into capture, classify, read, decide, guard, input and wait. Older runs fall back to the gaps between
  input lines in `log.jsonl`. Speed roadmap S0: every speed change shows this table before and after.
- `umabot sim-calibrate --career ID --trainee CARD --deck live`: live careers against the simulator.
- `docs/milestones/r-m6-report.md`: ratings by career.
