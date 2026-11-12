# Umabot: Design

Date: 2026-11-12
Status: draft, awaiting the owner's approval
Background research: [`docs/research/2026-11-12-research.md`](../../research/2026-11-12-research.md)

## 1. Intent

The owner wants a bot that plays **Career mode** in *Umamusume: Pretty Derby* (Steam, Global/English, Windows 11) without them. It should produce the strongest horse girls it can, so that:

1. their **Team Trials rank** goes up (currently D2), and
2. over time they can build horse girls that **win Champions Meeting (CM)**.

"Play the entire game" means Career, not dailies or gacha. Team Trials and CM entry are later work. The bot is judged by the horse girls it produces, not by how many Careers it finishes.

The bot has to beat the game's own **Independent Training** auto mode (added July 2026). Cygames says manual training makes clearly stronger horse girls than that mode. If our bot is no better than Independent Training, it has failed.

## 2. Goals, non-goals, anti-goals

**Goals (v1)**
- Play a full **Our Grand Concert** Career with nobody touching the PC: training, rest, races, events, lessons, skills and the end-of-Career screens.
- Run Careers back to back with the setup the owner already picked (trainee, deck, parents), refilling TP with items as needed.
- Make every decision explainable: log each turn's options, scores, choice and a screenshot so we can tune the bot and debug it.
- Use a **build profile** for each target (distance, running style, stat targets, skill wishlist). The same engine then serves Team Trials horse girls now and CM horse girls later.

**Later (designed for, not built in v1)**
- Other scenarios as plug-ins: URA Finale (simple test bed), Unity Cup, Trackblazer (best for parents), and Grand Masters when it reaches Global.
- CM profiles per cup, with skill lists informed by Umalator.
- Choosing the trainee, deck and parents automatically.
- Automating Team Trials and CM entry.

**Non-goals**
- Dailies, gacha, shop, friends, clubs.
- Android or emulator support.
- A polished UI. v1 is a command-line tool plus a config file.

**Anti-goals (failure even if it "works")**
- **Spending carats, ever.** The owner allows any spending except carats (TP, alarm clocks and items are fine).
- Reading game memory, injecting into the client, or talking to Cygames' servers (the MQA/Icarus approach). The game runs CrackProof kernel anti-cheat, and this is the riskiest way to get banned.
- Clicking blindly when unsure. An unrecognised screen or an unreadable number must make the bot stop and save a screenshot, not guess.
- Getting stuck in a loop that burns TP, alarm clocks or items.

## 3. Constraints and facts

- **Game:** Steam app 3224770, `C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby\UmamusumePrettyDerby.exe`, window title "Umamusume".
- **Screen:** one 1920×1080 monitor. The owner says they play full-screen, but on 2026-11-12 the game was in a ~1307×765 window. The PC layout shows the portrait game view on the left and a wide side panel on the right (Jukebox / Sparks / Log / Career Profile / Agenda / Item Request / Menu).
- **Input:** the Steam client needs real mouse input in the foreground. Every existing bot uses pyautogui. The bot will take over the mouse while it runs, and the owner has said that's fine at any time.
- **Data:** `UmamusumePrettyDerby_Data\Persistent\master\master.mdb` is plain SQLite (verified locally: 416 tables). It holds races, race programs per turn, skills and skill costs, spark data, ranks and Grand Concert song tables. It does **not** hold event choice effects.
- **Event effects are on screen.** When an event offers a choice, the right panel lists every option with its exact effects (verified on a Kitasan Black event). Events also have **Skip** and **Quick** buttons, which the bot should use.
- **Runtime:** Python 3.12 and git are installed. The project lives in `C:\Program Files\New umabot` (writable).
- **Ban risk:** automation breaks the game's terms. The owner has accepted that.
- **Licences:** AkiraVD/uma-autoplay is MIT, but it forks a project with no licence grant. Copy code only from files clearly written by AkiraVD, keep the attribution, and otherwise reuse ideas only. alpha123/uma-tools (Umalator) is GPL-3.0: use the hosted tool or reimplement ideas, don't copy code.

## 4. Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. Our own screen-reading bot**, borrowing ideas and some code from other bots | More work up front. Full control over decision logic, which is what CM-level horse girls need. | **Chosen by the owner.** |
| B. Adapt samsulpanjul/umamusume-auto-train | Fastest to a running bot. Inherits its architecture and strategy ceiling, and it has no licence grant. | Rejected. |
| C. API/network bot (MQA, Icarus) | Fastest Careers. Impersonates the client to the servers. | Rejected: anti-goal. |

## 5. Design

### 5.1 Layers

```
platform/   find + focus window, capture client area, mouse/keyboard, hotkeys
vision/     template matching, OCR, readers (energy, mood, stats+caps, fail %, cards, SP, turn)
screens/    one handler per game screen: "is this me?" + "what can be done here?"
brain/      turn planner, scoring, event chooser, race planner, skill buyer
scenarios/  per-scenario data + overrides (Grand Concert first)
data/       master.mdb reader (read-only copy), curated JSON, build profiles
runlog/     per-turn decision log + screenshots, Career summaries
cli         run / dry-run / step / capture / replay commands
```

The brain never touches pixels, and the vision layer never makes decisions. Fixture screenshots can then test the vision layer, and recorded game states can test the brain without the game running.

### 5.2 Seeing the game

- Capture **only the game window's client area** and map it to a **1920×1080 reference frame**. All coordinates and templates are defined in that frame and scaled to whatever the real window size is, so full-screen and windowed both work. The first test target is full-screen 1920×1080, the setup the most mature bots test.
- Make the process per-monitor DPI-aware so Windows scaling doesn't distort coordinates.
- **Templates** (cut from stable button regions, match threshold ~0.85) identify screens and buttons.
- **OCR** reads numbers and text. The engine is the builder's call, decided by a quick benchmark on captured frames (candidates: Windows' built-in OCR, RapidOCR, EasyOCR). An OCR read that fails a sanity check (out of range, inconsistent with the last turn) returns "unknown", never a guess.
- The **Log tab** of the side panel shows full event text, a clean OCR source for event titles.
- **Frozen-game detection:** if frames stay identical too long, or the screen is unrecognised, save the frame and pause.

### 5.3 Acting

- Real mouse clicks via `SendInput` (or pyautogui), with small random offsets and human-like delays.
- Focus the game window before acting (SetForegroundWindow, falling back to minimise/restore).
- **Hotkeys:** one key to pause/resume, one to stop. Slamming the mouse into a screen corner also stops the bot.
- **Carat guard:** any dialog showing the carat icon or the words "carat"/"Purchase Carats" is answered with Cancel, and the bot pauses. This check runs before every confirm click, regardless of what the brain wants.

### 5.4 Screens

Each game screen gets a handler: home, Career setup, Career turn (main), training preview, race list, race result, event dialogue, event choice, skill purchase, Grand Concert lessons/live, inspiration, Career end, rating, sparks, TP refill, generic popups (login bonus and so on).

The main loop is: capture → find the matching handler (specific handlers before generic Next/Close/OK ones) → read state → ask the brain → act → wait for the screen to change. Unknown screen → try safe generic dismissals a limited number of times → pause and save the frame.

### 5.5 Deciding a turn

Each turn the bot reads: date and turns left, goal, energy, mood, conditions, stats and caps, SP, and for each facility: the stat gains shown, the failure %, and the support cards present with their friendship level and hint/rainbow markers.

Every possible action (5 trainings, rest, recreation, infirmary, race, scenario actions) gets a **score**:

- value of the stat gains, weighted by how far each stat is from the build profile's target and its cap (smaller value above ~1200)
- friendship value early in the Career (rainbows later depend on it), hints and rainbow bonuses
- energy and mood value, failure risk × cost of failing
- scenario terms (Grand Concert: performance tokens, songs, Hype/lives)
- deadline pressure from goals

The best action wins. Hard rules come first: required goal races, curing bad conditions, not training above the failure-rate ceiling (default ~15–20%, configurable), summer camp handling. Starting values come from what worked for AkiraVD and samsulpanjul. All weights live in config so they can be tuned on logged runs.

### 5.6 Events

1. A config override for this event name (fuzzy match) wins.
2. Otherwise read the on-screen Choices panel and score each option's effects with the same values as the turn scorer (stats toward targets, energy, mood, skill hints, good/bad conditions; random outcomes averaged).
3. Otherwise pick the first option, and log it for review.

### 5.7 Races

- Required goal races are always run. The race schedule comes from `single_mode_program` in master.mdb.
- Extra races only when they pay off: fan goals, the profile's wanted G1 wins, or skill points for the build. Grand Concert guides warn against stacking races. Avoid 3+ races in a row (Skin Outbreak).
- A lost goal race is retried with an **alarm clock** (allowed spending). If none are left, finish the Career anyway.

### 5.8 Skills

- Skill names, costs and conditions come from master.mdb (`skill_data`, `single_mode_skill_need_point`, text category 47).
- Buy from the build profile's wishlist first, then score the rest by fit (distance, style, surface) and buy within the SP budget (knapsack). Gold skills beat their white versions.
- Two scoring objectives: **Team Trials** (activations score points) and **CM** (lengths gained, guided by Umalator data the owner or we export per cup).
- Buy mostly near the end. Buy early only for skills that help the Career's own races.

### 5.9 Running Careers back to back

- Start the next Career with the setup the owner last used, for a chosen number of runs.
- Refill TP with TP items when out, **never with carats**. Stop when no items are left.
- At the end, save the veteran and record the summary: final stats, rank/rating, skills, sparks.

### 5.10 Data and config

- `master.mdb` is copied to a cache when it changes (game updates replace it) and opened read-only.
- `config/settings.toml`: global settings (hotkeys, delays, failure ceiling, scoring weights).
- `config/profiles/*.toml`: build profiles (distance, style, stat targets, skill wishlist, event overrides).
- `data/events.json`: hand-curated event overrides.

### 5.11 Run log and tuning

- Each turn writes one line (JSON) with the state read, every action's score, the choice, and a screenshot path.
- Each Career writes a summary. A small report compares runs, so weight changes can be judged on results (`autoresearch-agent` can tune weights against these summaries later).

### 5.12 Testing

- **Fixture tests:** captured screenshots of each screen with the expected screen ID and reader values (pytest). This is the main safety net for vision.
- **Brain tests:** recorded game states → expected decisions.
- **Dry-run mode:** reads and decides but doesn't click; prints what it would do.
- **Step mode:** one action per keypress.
- **Capture tool:** saves labelled screenshots while the owner or the bot plays, to grow the fixture set.

## 6. Milestones

1. **Foundation:** window, capture, input, hotkeys, carat guard, capture tool, screen detection for the main Career screens, fixture tests.
2. **First full Career:** Grand Concert played end to end with a simple scorer, Effects-panel events, goal races only, a basic skill buy. Success = finishes a Career unattended.
3. **Smart decisions:** full turn scorer, race planner, skill knapsack, run log and reports. Success = results beat the owner's Independent Training runs on the same setup.
4. **Back-to-back Careers:** Career start, TP refill, end screens, veteran save.
5. **More scenarios:** URA, Unity Cup, Trackblazer as plug-ins.
6. **CM builds:** per-cup profiles, Umalator-informed skill choice, later Team Trials/CM entry.

## 7. Skills and tools used to build it

- Process: `superpowers:writing-plans`, `subagent-driven-development`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`.
- Vision: `engineering-skills:senior-computer-vision` (template/OCR pipeline), `senior-ml-engineer` (only if a small detector is needed later).
- Tuning: `autoresearch-agent` (weight tuning against run summaries), `engineering-skills:senior-data-scientist` (run analysis).
- Research: `anthropic-skills:deep-research`, Context7 docs for OpenCV/OCR libraries.
- During development: computer use to view and drive the game, `skill-creator` to package an `umabot-dev` project skill (game facts, screen map, how to capture fixtures), `code-review` and `security-review`.

## 8. Calls made after the builder check

These are Claude's calls, made so the plan can proceed. The owner can overrule any of them.

- **How "better" is measured.** The main score is the in-game **evaluation points** shown at Career end (the number behind the rank letter, e.g. UG). A second score is how close the final stats come to the build profile's targets. The baseline is **Independent Training Careers that the bot itself starts** on the same setup, with Training Focus matched to the profile (TP spending is allowed). Compare at least 5 Careers per side before claiming a win, and report the spread, not just the average.
- **TP refill vs the carat guard.** The guard works on **buttons and confirm dialogs, not whole screens**. In the TP recovery dialog the bot may click only the TP-item button found by its template. The following confirm dialog must show the item and no carat cost, or the bot cancels and pauses. Any confirm dialog whose cost is carats is always cancelled. The carat balance in the top bar is ignored.
- **Veteran list full.** The bot **stops and tells the owner**. It never transfers or releases veterans on its own, because that can't be undone.
- **Borrowed support card / rental parents.** If the setup uses a friend's card that isn't available, the bot picks another friend's copy of the **same** card. If there isn't one, it stops. It never swaps in a different card, so runs stay comparable.

## 9. First build profile

- **Trainee:** Maruzensky [Hot☆Summer Night], chosen by the owner, run in Grand Concert with the owner's current deck and parents.
- **Target (Claude's call):** **Mile, Front Runner, Turf.** Her base aptitudes (from master.mdb) are Turf A, Sprint B / Mile A / Medium B / Long C, Front A. The owner currently fields her in Team Trials Long. Long C needs pink Long sparks to be usable, so the bot reads her **actual aptitudes on the Career screen** at start. If Long has been raised to A by sparks, the owner can switch the profile to Long.
- **Roster data:** `tools/export_roster.py` exports all trainee cards from master.mdb to `data/roster.json` / `.csv` (aptitudes, growth bonuses, unique skill). Community advice per card goes in `data/roster_community.json`. Profiles for other trainees start from these.

## Open for the owner

- None blocking. The owner may switch the first profile to Long (see §9).

## 10. Left to the builder

- OCR engine (benchmark on captured frames).
- Capture library (mss vs Windows Graphics Capture) and input library.
- Exact scoring formulas and starting weights, within §5.5.
- Package layout below the layers in §5.1.
- Config file format details.
