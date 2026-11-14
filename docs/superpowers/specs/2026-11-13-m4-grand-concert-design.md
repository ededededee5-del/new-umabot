# M4: Grand Concert career — design

Date: 2026-11-13
Status: **approved by the owner 2026-11-13, as written, with the recommended answers to §11** (recorded there).
Inputs: [restart design](2026-11-12-restart-design.md) (architecture, §5 milestone rows), [MASTER_PROMPT.md](../../MASTER_PROMPT.md)
§8 and §16–17, [PROGRESS.md](../../PROGRESS.md) (owner decisions of 2026-11-13), ADRs 0002, 0006–0010,
[r-m2-golden.md](../../milestones/r-m2-golden.md), the [M3 plan](../plans/2026-11-13-restart-m3-navigation.md), the code
(`core/state.py`, `supervisor/bot.py`, `navigation/`, `config/graph.yaml`, `config/dialogs.yaml`), the
[Grand Concert playbook](../../reference/grand-concert-playbook.md) (rule ids `GC-*`, conflicts `C-NN`, readings `R#`
= its §6 row numbers), `data/trainee_plans.json` and `docs/reference/game-knowledge/` (GK01–GK04).

Owner decisions this design takes as given: M4 is **Our Grand Concert**, not URA. Success means **consistent S
(≥ 14,500) and S+ (≥ 15,900)**. All 115 trainees are fair game. The restart policy is "keep playing; restart only on a really bad
start" (GC-RESTART-01..03). Never spend carats; TP, items and alarm clocks may be spent. Dry run by default. Other
scenarios reuse other bots' code in M8.

---

## 1. Intent, goals, non-goals, anti-goals

**Intent.** Replace M3's `HoldPolicy` with a career policy that plays a whole Grand Concert career from turn 1 to the
Career-complete screen with no input from anyone. It trains, rests, takes Light Hello outings, runs goal races, buys
lessons and songs, runs the five concerts, answers events, buys skills at the end and records the final rating. It
plays well enough that S is the normal result and S+ is common. Every decision is logged with its inputs, so M6 can
tune the weights from data instead of from guides.

**Goals**

| # | Goal | Measured by |
|---|---|---|
| G1 | Full careers with no human input | consecutive careers from turn 1 to Career complete, pauses per career (§7) |
| G2 | S or better as the normal result | share ≥ S, median final rating, share ≥ S+ over the benchmark (§7) |
| G3 | Safe | zero carat spends, zero unsafe inputs, zero wrong values on the golden sets of new readers |
| G4 | Explainable and tunable | every decision row names the rules that fired and the value terms; weights live in config |
| G5 | Grounded in the game | playbook conflicts that the screen or master.mdb can settle are settled before code relies on them (§7.4) |

**Non-goals (M4)**
- Building decks, choosing parents, picking a borrowed card, or starting careers unattended. The owner chooses the setup (restart design §6).
  Starting the next career is open question Q3.
- A race simulator or sim-valued skills (M5). Skills are valued by `grade_value × aptitude` (GK03 §9).
- An event database. M4 reads effects off the side panel. The catalog-backed resolver and "< 2 % unknown events" are M5.
- Rollout planning and weight tuning (M6). M4 ships one hand-set weight file that reproduces the playbook's tier order.
- Other scenarios (M8), Champions Meeting (M9), app screens (M10). The CLI and run DB are the interface.
- Pushing past S+. UG play is welcome but not a target.

**Anti-goals** (a failure even if the rating is good)
- Acting on a reading it isn't sure of: an Unsure field, a cross-check that disagrees (§6.3), or a frame that isn't still
  and confidently classified. The bot never fills a gap with a guess.
- Spending a carat, or tapping anything while a carat shows (ADR 0002).
- Giving up a career outside GC-RESTART, or any commit that the policy didn't ask for explicitly.
- Turning a bot-side counter (cadence, songs, outings) into a silent guess after a resume. If it can't be reconciled,
  the bot pauses.
- Changing the owner's game settings, including "Do not show again" boxes (fact D1).
- `if scenario == ...` branches outside the scenario plugin (add-scenario-plugin skill).
- Hardcoding game data in code (uma-domain rule 3). Song tables, cadences and caps live in data files.

## 2. Constraints

- Everything in the restart design §3 and the M3 Global Constraints still applies: one click path (`Actor`), the
  navigator acts only on still, confident frames, commits only on a policy's `Do`/`Confirm`, recovery ladder, ≤ 3
  restarts/hour, and the 10 h/day cap.
- The `Policy` interface stays as it is: `next(obs, ctx) -> Go | Do | Confirm | Cancel | Hold | Done`. M4 adds edges,
  dialogs, readers and a policy. It doesn't add a second way to act.
- Perception today is the turn reader (`TurnState`, including `concert_in` and `performance`), the training reader
  (`FacilityRead`: gains, failure, level, bonds and fill, hints, `performance_gain`) and the screen classifier.
  Golden round 5 had 0 wrong values. Turn and training reads hit 100 %, screens 98.5 % (refusals only), and every
  latency target was met. There is no event, lesson-shop, skill-list, race-list or result reader yet.
- Live careers are slow and scarce. TP, the daily cap and the owner's setups limit them to a few a day (verify the per-career time in M4.1).
  So M4's statistics come from ~10 careers, and §7.4 picks its methods with that in mind.
- Laptop budget: per-turn decision compute ≤ 1.5 s, excluding animations and the facility scan's taps (restart
  design §2).

## 3. Approaches for the decision core

**A. Rule engine straight from the playbook.** Each GC rule becomes a condition → action entry. A phase table holds
the ordered tier lists of playbook §2.3, and the first rule that matches wins.
- For: every action traces to a rule id and sources. It is fast to build, and the playbook was written in this shape.
- Against: rules compete at every tie-break (a near-orange card vs Light Hello vs a 2-card Wit when energy is 45).
  The playbook has 91 rules and 22 conflicts, so the order becomes a hand-tuned priority list that nobody can tune
  from data. Nothing compares unlike things (a rainbow vs an energy top-up). It generalises poorly over 115 trainees
  with different growth.

**B. Value function: score every action by estimated rating gain.** Every candidate gets
`Δrating = Σ stat-score gains on projected final stats + SP × rating/SP + Σ token shadow prices + bond, energy, Light
Hello and risk terms`. The best candidate wins, and lessons are scored the same way.
- For: one currency built from the exact rating formula (SST, `skill_rating_global.csv`). Weights live in config, so
  M6 autoresearch can tune them. It handles trade-offs the guides never wrote down.
- Against: half its terms have no sourced number (the value of a token, a bond step, 10 energy). A wrong weight
  silently produces odd play that looks plausible. Lessons are a sequencing problem (cadence, reserves, the lock on
  the other two offers, concert deadlines), and a per-action score handles that badly. It is hard to debug from one
  turn's numbers.

**C. Hybrid (recommended).** Three layers, each doing what it is good at:
1. **Gates and forced moves** (rules, no scoring): goal-race turns, the concert turn's lesson step before Concert,
   the failure gate (GC-TRAIN-10), the infirmary for a bad condition, the camp top-up (GC-ENERGY-03), the finale
   (GC-PHASE-09) and the GC-RESTART check. These are cases where the sources agree and a mistake costs a career.
2. **A deterministic lesson and song planner** that owns the cadence counter, the reserve and the song plan
   (GC-LESSON-*, GC-SONG-*, GC-END-*). It outputs purchases and a **token shadow price** per type, so tokens enter
   the training score with a value that reflects what the next songs actually need.
3. **A value function** that ranks the remaining legal actions (B's formula). Before any tuning it must reproduce the
   playbook §2.3 tier order on a fixture suite, as the playbook itself requires. It does not need to reproduce the
   order exactly once tuning starts: M6 may move the weights as long as the suite still passes.

Why C: rules where the sources agree and the stakes are high, a planner where the problem is sequencing, and one tunable
currency where the guides only give an ordering. Every decision row logs the gate or rule ids and the value terms. That
gives A's traceability and B's tunability. Cost: two places to look when a choice is wrong. The decision row
names which layer decided, which keeps that cheap.

## 4. Architecture

```
Bot (supervisor/bot.py, unchanged loop)
 └─ CareerPolicy.next(obs, ctx)                    policy/career.py   — the only Policy M4 adds
     ├─ CareerMemory (persisted per turn)          policy/memory.py   — counters, owned songs, LH state, restarts
     ├─ Flows (screen sub-machines → Steps)        policy/flows/      — turn, train scan, lessons, concert, event,
     │                                                                  race, recreation, skills, end, restart
     ├─ TurnDecider (gates → candidates → value)   policy/planner/turn.py
     │    ├─ RatingModel (SST, SP, caps)           policy/value/rating.py
     │    └─ ScenarioPolicy (plugin)               policy/scenarios/grand_concert/
     │         ├─ state, readers, actions, value terms, lesson/song planner, config + data
     ├─ GoalPlanner (goals, extra races, alarms)   policy/planner/races.py
     ├─ EventChooser (overrides → effect scoring)  policy/events/
     ├─ SkillBuyer (knapsack)                      policy/skills/
     ├─ RestartJudge (GC-RESTART-01..03)           policy/planner/restart.py
     └─ TraineePlan (trainee_plans.json)           policy/trainees/
DecisionLog → run DB `decisions` table             telemetry/rundb.py
```

### 4.1 CareerPolicy and flows

`CareerPolicy` implements the existing `Policy` protocol. It holds no game logic of its own. It looks at
`obs.screen` and `obs.dialog`, hands the observation to the **flow** that owns that screen, and returns that flow's
`Step`. A flow is a small state machine of the MaaFramework kind (ADR 0008): it reads what it needs through injected
readers (`CareerReaders`, pure `Frame -> value | Unsure`), asks a decider, and emits `Go`/`Do`/`Confirm`/`Cancel`/`Hold`.

| Flow | Screens | Does |
|---|---|---|
| Turn | `career_turn`, `race_day`, `concert` | read `TurnState`, check it against the turn map (GC-CONCERT-01), run pre-turn steps (lessons), ask `TurnDecider`, start the chosen action |
| TrainScan | `training_preview` | read the selected facility, `Do(select_x)` the other four (the select guard prevents a train tap), pick, `Do(select_best)` unless already selected, `Do(train)` |
| Lessons | `lessons` + `lesson_confirm` | read the 3 offers, ask the lesson planner, `Do(pick_lesson_n)`, check the confirm dialog's item name, `Confirm`, verify tokens fell by the cost, repeat or Back |
| Concert | `concert`, `concert_start`, `concert_live`, results | lesson step first (GC-CONCERT-02), then concert start, confirm, fast-forward, Next |
| Event | `event_dialogue`, `event_choice` | make sure Skip/Quick are on (M3 call 19); read the title and side-panel Choices; ask `EventChooser`; `Do(choose_n)` |
| Recreation | recreation chooser | Light Hello row vs plain recreation (GC-ENERGY-01/02/05) |
| Race | `race_list`, entry, paddock, results | enter the goal race only after reading its name against `goal_text`; alarm-clock retry on a lost goal race |
| Skills | `skill_list`, `skill_confirm` | end of career (and Closer Together hints): read rows, pick by knapsack, confirm, verify SP fell |
| End | Career complete, results | GC-END-03, skills, Complete Career, read the final rating and rank, `Done` |
| Restart | career menu, give-up confirm | only with a `RestartToken` from `RestartJudge` (§5.4) |

Each flow is unit-tested on recorded frames through the M3 replay harness with oracle perception, plus fault
injection (popups, a game restart mid-flow).

### 4.2 ScenarioPolicy and the Grand Concert plugin

Layout per the add-scenario-plugin skill: `umabot/policy/scenarios/grand_concert/{__init__, state, readers, actions,
value, planner}.py`, `config.yaml` (weights and thresholds, each with a unit and a comment) and `data/` (song table,
cadences, token caps, turn map, fan milestones, all loaded from files and seeded from master.mdb where it has them).
`tests/scenarios/grand_concert/`. The generic layer depends on this protocol only:

| Method | Grand Concert answer |
|---|---|
| `phase(turn) -> Phase` | GC-PHASE-01..09 from playbook §1.3 |
| `scenario_state(turn_state, reads, memory) -> GCState` | performance, caps, `concert_in`, cadence counters, songs, Light Hello flags, reserve |
| `pre_turn(state) -> list[Intent]` | lesson step: purchases or none (§4.4) |
| `gates(state, candidates) -> Gated` | concert turn, camp top-up, finale, failure gate with GC thresholds |
| `extra_candidates(state)` | Light Hello outing, energy technique (GC-ENERGY-07), Concert |
| `value_terms(candidate, state) -> dict[str, float]` | tokens × shadow price, Light Hello bonus, energy value by phase |
| `event_overrides` | data: GC-EVENT-02..08, GC-SKILL-03 |
| `end_of_career(state)` | GC-END-01..03 |
| `checkpoints(turn, state)` / `restart_signals(state)` | playbook §3.3 alarms, GC-RESTART-01 signals |

### 4.3 Turn decision

Per turn, in this order. Each step is logged.
1. **Read and check.** `TurnState` plus `GCState`. If `concert_in` disagrees with the turn map, if the token caps don't
   match the 200/250/300/350/400 sequence (GC-CONCERT-03), or if a counter doesn't match the shop: Unsure, re-capture,
   then pause.
2. **Pre-turn.** The lesson planner's purchases (§4.4). These don't spend the turn.
3. **Gates.** A goal race due today, the concert turn or a finale race forces the action. The infirmary is forced when
   `infirmary_active` and a bad condition shows. The camp top-up applies on turns 35 and 59 (GC-ENERGY-03, GC-PHASE-07).
4. **Candidates.** Train ×5 (after the scan), Rest, Light Hello outing, plain Recreation, an energy technique and then
   train, or an optional race (GoalPlanner).
5. **Filters.** The failure gate (GC-TRAIN-10: gains < 2 × failure, or failure ≥ 40 %, is out; no gambles). Power
   only if rainbow or event (GC-TRAIN-09). Bond clicks on off-plan facilities in Junior only per GC-TRAIN-06.
6. **Score.**
   `V(a) = Σ_s [SST(p_s + h_s·g_s) − SST(p_s)] + r_SP·g_SP + Σ_t π_t·k_t + V_bond + V_LH + V_energy − c_fail·failure`
   - `p_s` is the projected final stat without this action: the current stat plus the expected remaining gain, from
     the phase multipliers in playbook §3.3, capped by `TurnState.caps` and the GP caps.
   - `h_s` is the C-01 default (½ of the gain above 1,200; the SST value counts in full).
   - `r_SP` defaults to 2.0 rating per SP (GK03 §3).
   - `π_t` comes from the lesson planner, with `k_t` from `performance_gain`.
   - `V_bond` is front-loaded by phase, with the near-orange bonus (GC-TRAIN-05).
   - `V_LH` follows GC-TRAIN-03/04.
   - `V_energy` is the marginal value of energy by phase: high before camp, 0 in the finale (GC-PHASE-09; GC-TRAIN-11).
   - Ties go to the token colour (GC-TRAIN-08), then facility level (GC-TRAIN-14), then the trainee's `priority`.
7. **Weak-turn rule.** If the best training is below `weak_turn` (config, per phase), take the recovery order of
   GC-ENERGY-01 instead.
8. **Explain and act.** Write the decision row, then start the flow.

A rainbow is detected from two `performance_gain` keys (GC-TRAIN-01; seen in DD 8:10), cross-checked with
`bond_types` once that reading exists (R3).

**Tier-order suite.** The playbook §2.3 table becomes fixture situations built from real dev training reads (each
phase's order, plus the named examples: JX's near-orange Speed beating 3-card Wit, LL's outing on turn 35). The scorer
with the shipped weights must reproduce every one. This is the regression gate for any later weight change.

### 4.4 Lesson and song planner (the cadence counter)

Deterministic, with no scores inside it apart from the song ranking. State in `CareerMemory`:
- `period` (1–5, advanced by each concert);
- `techniques_since_song` and `period_song_index` (GC-LESSON-01);
- `songs_this_period` and `songs_bought` (the owned-song set);
- scheduled songs;
- `reserved[t]`.

Cadence tables (C-03 default: Junior 1-2-3-4-4-2-3; then 2-2-2-4-5-2-2; then 2-2-2-4-3-2-2) and the song table come
from `data/`, seeded from master.mdb if it holds them (M4.0).

Each lesson step:
1. Read the 3 offers (R2) and the caps (R4).
2. Compute `reserved` (GC-LESSON-04): the costs of the wanted songs on screen or scheduled, plus the next period's
   priority songs (GC-SONG-02..06).
3. **Songs first.** A priority song that is affordable without breaking the reserve is learned. One that is
   unaffordable is scheduled (GC-LESSON-11).
4. **Techniques** only if the tokens can still reach the next song before this concert (GC-LESSON-02). Pick the
   cheapest that advances the counter, paying with the most-held type, in the spend order of GC-LESSON-05. Stop at 4
   songs in Classic periods (GC-LESSON-12). Energy techniques only per GC-ENERGY-07.
5. **Concert turn:** at least 3 songs if possible (GC-SONG-07). Song saving (GC-LESSON-10) stays **off** until the C-10
   fixture passes (§7.4). Grand Concert turn and finale: spend everything (GC-END-01/02). From turn 69: the 18-song
   accounting (GC-SONG-08..10).
6. **Verify every purchase:**
   - tokens drop by the shown cost;
   - the offers refresh;
   - a song card appears exactly when the counter says one should.

   A mismatch means stop and save the frame (GC-LESSON-01).
7. **Shadow prices.** `π_t = base_token_value × (1 + shortage_t)`. `shortage_t` is how far `performance[t]` falls
   short of `reserved[t]`. `π_t` falls toward 0 as `performance[t]` nears its cap (tokens over the cap are lost,
   GC-LESSON-09).

The planner opens Lessons once a turn from token start (GC-LESSON-09). Once R13 (the Lessons badge) exists it opens
only when the badge shows, to save time.

### 4.5 Races and goals, skills, events, restart, trainee plans

- **GoalPlanner.**
  - Parse `goal_text` (R19: "Place 1st" / "top N" / "Earn N fans") into goals, and race only goals (GC-RACE-01).
  - The fan-goal exception (GC-RACE-02) and fan milestones (GC-RACE-03, deadline Early Dec per C-05) add the
    trainee's GP `extra_races` marked "optional: fans", only when the milestone would be missed and needs R14 (fans).
    Secret-event races follow GC-RACE-04.
  - Before entering, the race's name is read on the list and must match the goal.
  - A lost goal race uses an alarm clock (owner allows), and the retry dialog passes the carat guard.
  - A failed goal with no clock left pauses.
- **SkillBuyer.**
  - Runs at the end of the career (GC-SKILL-01). It is a multiple-choice knapsack on `grade_value × aptitude
    multiplier` (GK03 §1, §9; `skill_rating_global.csv` or master.mdb `skill_data`). It uses the **cost shown on
    screen**, which already includes hint discounts.
  - Gold needs its white, and ◎ replaces ○. GP `skills_skip` is excluded, and `skills_buy` gets a small prior. C-16
    is decided by the knapsack.
  - Hint trimming is not in M4.
  - The Closer Together choice follows GC-SKILL-03.
- **EventChooser.**
  1. First a data override keyed by event title (GC-EVENT-02..08, C-17's split: invitation → top, date reward →
     GC-EVENT-03).
  2. Otherwise, score each choice's side-panel effects with the turn value function: energy weighted per
     GC-ENERGY-08, tokens weighted by shortage per GC-EVENT-06.
  3. If the effects can't be read, choose the top option and log it as `event_default` with the frame.

  Step 3 is the master prompt's §8.5 "safe default". The screen itself is known; only the effects are not, so this is
  a declared default, not a misread (Claude's call, §10). Inspiration needs no input (GC-EVENT-09); re-read `caps`
  afterwards.
- **RestartJudge.**
  - Runs only on turn 24, after the lesson step and before Concert (GC-RESTART-01).
  - It restarts when at least 2 of these 3 signals hold:
    - (a) 0–1 Junior friendship songs owned;
    - (b) no orange or max bond seen in Junior scans;
    - (c) the Speed and Wit facilities both Lv1.
  - It needs the owner setting to be on, and the restart count in a row (from the run DB) to be below 2
    (GC-RESTART-03). Then it issues a single-use `RestartToken` (§5.4).
  - Every signal is logged at every evaluation, whatever the outcome.
  - What happens after the give-up is Q3.
- **TraineePlan.**
  - Loaded from `trainee_plans.json` by the card name given at start (`umabot run --trainee "<card>"`). Later it is
    checked against the Career Profile (R20).
  - Used for: aptitudes, style and distance (skill multipliers, stamina need), `targets` (a soft cap on Stamina at the
    racing minimum; **not** a Speed stop, per playbook §7), `priority` (tie-break), skill lists, `extra_races`.
  - An unknown or "N" trainee pauses at start.

### 4.6 Memory, persistence, resume and the decision log

- **`CareerMemory`** (frozen, versioned) is written with each turn row (`turns.state_json` already exists) and after
  every purchase. It holds:
  - the cadence counters, owned and scheduled songs, the reserve;
  - `lh_clicked`, `outings_used`, `rests_used`;
  - the bond high-water mark, restart signals and the restart count.
- **Resume.** The M3 `reconcile` comes first. The memory then has to agree with the screen: the token totals, the
  offers, the song count once R7/R15 exist, and the period from `concert_in`. A purchase whose intent row isn't `done`
  is settled by checking whether the tokens dropped. Anything that can't be reconciled pauses.
- **`decisions` table** (new): career, turn, seq, layer (`gate | planner | value | override | default`), inputs (the
  reads as JSON), candidates with per-term values, rule ids fired, the chosen action, the config hash and the playbook
  commit. An `outcomes` view joins the next turn's state, so M6 can compute realised gains and failures.
- **Offline re-decide.** `umabot redecide <career>` runs a new policy version on logged inputs and lists the decisions
  that changed. It is a cheap check that a weight change does what was meant, before spending a live career.

### 4.7 Graph and registry additions

- **Edges.** Fixed index edges, in the style of `select_speed`:
  - `pick_lesson_1..3` and `choose_1..5`;
  - `recreation_lh` and `recreation_plain`;
  - `schedule_song`;
  - skill rows: a parametric `arg` with a guard that re-reads the row name at tap time;
  - `skill_scroll`;
  - `complete_career`;
  - `alarm_retry`;
  - `give_up`.

  `give_up` is a commit edge marked `restricted: gc_restart`. `Bot._do` refuses it without a valid token.
- **Dialogs.**
  - Already present: `lesson_confirm`, `concert_start`, `skill_confirm`, `recreation_confirm`.
  - New: the recreation chooser, schedule confirm, "Scheduling Complete", the Schedule Notification (R9), the
    alarm-clock retry, goal failed, give-up confirm and Career complete.
  - "Connecting" (R17) is a wait state, not a dialog.
- `career_menu` stays `back`. The concert's "Skip the Grand Concert cutscene" box is left as it is (M3 call). The
  live view is skipped with `concert_ff`, so no extra checkbox input is needed.

## 5. Perception additions

### 5.1 Priorities

**Tier 1, needed for the first full career (M4.1).** Without these the bot pauses or can't finish:

| Reading | What | Why |
|---|---|---|
| R10 | concert turn: the "Concert begins after this turn" box, FINISHED, Great Success/Success results | concert flow, turn-map check |
| R12 | recreation chooser with the Light Hello row and Event Progress; the summer merged button | otherwise unregistered → pause on every outing |
| R17 | "Connecting" overlay | wait instead of recovery |
| R19 | goal text parse | race and goal planning |
| E1 (new) | **event choice reader**: title (single-line OCR) plus side-panel Choices effects (stats, energy, SP, tokens = R16, hints, mood) | event answers; the playbook's "existing event reader" doesn't exist yet |
| E2 (new) | **race list**: the selected race's name and grade | enter only the goal race |
| E3 (new) | **alarm-clock retry, goal failed, Career complete** screens | finish or recover a career |
| E4 (new) | **final result**: rating, rank and final stats on the career result | the measurement itself; cross-checked against SST + skills (C-01 data) |
| E5 (new) | **Skip / Quick toggle state** | events stay fast after Inspiration flips the toggle |

**Tier 1, needed for an S-capable career (M4.2–M4.3):**

| Reading | Why |
|---|---|
| R2 lesson shop (kind, name, instant, bonus, cost per type, Learnable/Scheduled) | the whole lesson and song planner |
| R8 learn-confirm contents (item name, Points Left Over) | verify the pick before Learn, and read the new totals |
| R4 token caps (+ "N more" for scheduled songs) | the reserve, waste at the cap, CONCERT-03 check |
| R3 Light Hello on a facility | GC-TRAIN-02..04, GC-PHASE-07 |
| E6 (new) **skill list rows**: name, shown cost, hint level, learned state, scrolling | the end-of-career buy |
| R11 Closer Together choices (E1 plus chibi-to-character mapping) | GC-SKILL-03 |

**Tier 2, before the benchmark (M4.4):**
- R3b `bond_types`: GC-TRAIN-05 targeting, rainbow cross-check.
- R9 schedule dialogs: GC-LESSON-11.
- R14 fans: GC-RACE-02/03.
- R15 Log-tab parse: purchase and cadence cross-check, needed only after purchases because of its ~6 s multiline OCR.
- R13 Lessons badge: saves a Lessons visit on most turns.
- R7 songs album: one fixture settles C-13; afterwards a resume cross-check.

**Tier 3, later or measurement only:**
- R1 token badges: the scan's `performance_gain` already gives the types.
- R5 concert bonuses (`fte_pct`, specialty, chain): checkpoint logging.
- R6 hype.
- R14b Akikawa bond.
- R18 the pill: capture only.
- R20 deck / Career Profile: pre-run check, M7 setup.

### 5.2 How each reading is built and accepted (as in M2)
- **Data.** Record dev sessions with `umabot record` while a career is played (Claude drives in dev). Every new screen
  gets ≥ 2 settled frames per variant (summer, finale, scheduled, sold-out), and fixtures go in `tests/fixtures/`.
- **Labels.** By eye on contact and crop sheets, before any bench run, following the labelling convention in
  r-m2-golden.md (transition vs screen).
- **Golden check.** A golden session never opened by fixes. Targets:
  - 0 wrong values;
  - ≥ 99 % exact per field (≥ 98 % for event titles, design §2);
  - refusals only for misses;
  - latency within the turn budget.

  Each reader passes on a fresh golden session before its flow runs live without supervision.
- **Validators and cross-checks** (§6.3) are part of each reader's definition, not added afterwards.
- **Carat guard check** on every new confirm or dialog: 0 false positives on the lesson, schedule, skill and
  recreation confirms (token icons are not carats), and the existing true positives still fire.

## 6. Safety

### 6.1 Carat guard
- No new click path. Every new commit (learn, schedule, choose, outing, concert, skill learn, alarm retry, Complete
  Career, give-up) goes through `Actor.confirm` and the full guard.
- Lesson confirms show token costs, never carats. The guard checks them but must not cancel them by reflex
  (GC-LESSON-06). This is proven by the §5.2 false-positive check.
- Alarm-clock retry: if the game offers a carat retry (no clocks left), the guard fires: Escape, frame saved, pause.
- If a career start is ever automated (Q3), the TP recovery list keeps its carat row masked as the umabot-dev skill
  describes.

### 6.2 Commit edges
- They run only from a flow's explicit `Do`/`Confirm`. Each writes `intended` before input and `done` once the expected
  effect is verified:
  - tokens dropped by the cost;
  - SP dropped;
  - the turn advanced;
  - the concert result showed.

  An effect that is not verified is Unsure, which means recovery, never a re-send.
- A commit dialog the run didn't open is cancelled (M3). `Go` never commits.

### 6.3 Unsure stops (M4 additions)
Re-capture up to N, then pause with the frame, when:
- the turn map and `concert_in` disagree;
- the caps break the 200 → 400 sequence;
- the cadence counter disagrees with the song cards in the shop;
- the confirm dialog's item isn't the offer picked;
- tokens after a purchase ≠ before − cost;
- the race name ≠ the goal race;
- a skill row's name changed between read and tap;
- the final rating ≠ SST(stats) + skills ± tolerance (logged, not paused: this is C-01 data);
- `CareerMemory` can't be reconciled on resume;
- an unknown trainee is given at start.

### 6.4 Owner settings (config checkboxes now, app checkboxes in M10)

| Setting | Default | Notes |
|---|---|---|
| `safety.dry_run` | **on** | **Shadow mode**: no input at all. The policy decides on whatever screen a person shows it and logs the decision, which can be compared with what the person did. Live needs `dry_run: false` and `--live`, as in M3 |
| `career.confirm_commits` | off | on = pause before every commit with the decision shown (for the first supervised careers) |
| `career.restart_on_bad_start` | on | GC-RESTART-01; `max_restarts_in_a_row: 2` (GC-RESTART-03) |
| `career.use_alarm_clocks` | on | goal races only |
| `career.fan_races` / `career.secret_event_races` | on / on | GC-RACE-03 / GC-RACE-04 |
| `career.song_saving` | off | stays off until the C-10 fixture passes |
| `career.energy_techniques` | on | GC-ENERGY-07 |
| `career.buy_skills` | on | end of career |

### 6.5 Never "Give Up" except via GC-RESTART
- `give_up` is `restricted`: path-finding can't use it (commit), and `Bot._do` refuses it unless the step carries a
  `RestartToken`.
- The token is issued only by `RestartJudge`. It is single-use and tied to this career and turn 24 or earlier. The
  judge checks the setting and the run-DB restart count first.
- A static test asserts that nothing else constructs a token. A replay test asserts that `career_menu` met as an
  interrupt is always `back`.
- The give-up confirm passes the carat guard like every confirm (GC-RESTART-02).

## 7. Measurement

### 7.1 Benchmark
- **Set.** ≥ 3 owner setups (trainee + deck + parents, Q1), played in a fixed rotation.
- **M4 benchmark.** 10 consecutive live careers on the final M4 build. M6 extends this to 30.
- **Per career, recorded:**
  - trainee and setup;
  - final rating, rank and stat score;
  - residual (rating − stat score);
  - songs per concert and at turn 71;
  - Great Success count;
  - the playbook §3.3 checkpoint stat scores and Speed;
  - tokens lost at the cap;
  - rests, outings, failures taken;
  - `event_default` count;
  - pauses (cause and frame);
  - restarts and their signals;
  - minutes per career.
- **Report.** `umabot report --scenario grand_concert` writes `benchmarks/grand_concert.csv` and prints:
  - share ≥ S and ≥ S+, with Wilson 90 % intervals;
  - median and IQR of the rating;
  - per-checkpoint medians against the §3.3 floors.

  With 10 careers, 8/10 at S has an interval of about 0.55–0.95. M4 reports the interval honestly. It does not claim
  precision it doesn't have.

### 7.2 Decision logging (for M6)
Every decision row (§4.6) plus its outcome. M6's autoresearch target is the scenario `config.yaml`. Its eval is
`umabot report` on new careers, plus `redecide` on the logged ones for a fast first check.

### 7.3 Proxies
A career's rating varies a lot with card appearances, so most comparisons use lower-variance per-career proxies that
the playbook ties to rating:
- songs at each concert, and 18 by turn 71 (GC-SONG-07/08);
- tokens lost at the cap;
- rests per career (GC-ENERGY-01);
- rainbow turns taken vs offered;
- stat score at turns 24/48/60.

### 7.4 Settling the playbook's conflict rows

| Kind | Rows | How | When |
|---|---|---|---|
| Observable in the game | C-01, C-03, C-05, C-07, C-10, C-12, C-13, C-17, C-22 | master.mdb Grand Concert and `single_mode_*` tables first (read-only copy), else a fixture captured in a dev career (the "What settles it" column) | M4.0–M4.2, before code relies on them; until then the playbook default, with a stop on mismatch |
| Strategy | C-02/C-04 (spend timing), C-08/C-09 (song priority), C-11 (energy techniques), C-15 (outing budget), C-19 (bond focus), C-20 (Speed past 1,500) | A/B careers (below) | M4.5 onward and M6; M4 ships the playbook default |
| Decided by a component | C-14 (reserve check), C-16 (knapsack), C-18 (not a conflict) | as built | M4.2–M4.3 |
| Owner's call | C-06 (deck), C-21 (Light Hello required) | GC-DECK-01/02 warnings only | — |

**A/B method:**
- Paired careers on the same setup, arms alternating, each arm a config variant (agenthub for the bookkeeping).
- A pre-registered primary proxy per row (C-02/C-04 → songs at concert 1 and tokens lost at the cap; C-11 → rests and
  stat score at 60; C-15 → rests and mood-down turns; C-19 → first rainbow turn).
- Final rating is a secondary guard: the variant must not be worse than the default by more than its noise.
- A variant replaces the default only if it wins on the proxy over ≥ 6 pairs with the rating no worse.
- Rows that can't reach that within M4's careers stay at the default and carry over to M6.

## 8. Exit criteria for M4

1. **Unattended.** The final 10 consecutive benchmark careers each run from turn 1 to the Career-complete screen with
   no human input. A pause is a failure and resets the count. Earlier pauses during development are fine if each has
   a saved frame and a fix.
2. **Quality.** Of those 10: **≥ 8 finish S or better**, the **median rating ≥ 14,500**, and **≥ 3 reach S+**.
   Consistent S+ is the M6 bar (Q2).
3. **Zero carat spends.** The run DB shows no confirm sent while a carat was detected, and every carat event ended in
   Escape and a pause.
4. **Zero unsafe inputs**, audited from the input log against the saved frames and the replay harness:
   - no click on an unknown, transition, unsettled or low-confidence frame;
   - no commit not requested by a flow;
   - no `give_up` without a token;
   - no "Do not show again" left changed.
5. **Perception.** Every tier-1 and tier-2 reading passes a fresh golden session: 0 wrong values, ≥ 99 % exact (≥ 98 %
   event titles). The screen classifier is ≥ 99.5 % on a fresh golden session, which also closes M2's open gap.
6. **Decisions.**
   - The tier-order suite passes.
   - Every decision row is complete (inputs, terms, rules, layer).
   - `report` and `redecide` work.
   - The observable conflict rows (§7.4) are settled and written up.
7. **Robustness.** The new flows pass M3's fault-injection gate on the replay harness (popups, dropped frames, a game
   kill mid-lesson and mid-event resume to the exact turn with counters reconciled).
8. **Latency.** Decision compute p95 ≤ 1.5 s per turn, excluding animations and scan taps.
9. **Gate.** `milestone-gate` green; M4 report (shipped, metrics vs targets, gaps, next step); PROGRESS ticked.

## 9. Work order

| Sub-milestone | Content | Done when |
|---|---|---|
| **M4.0 Facts and scaffolding** | master.mdb Grand Concert tables → `data/` (songs, costs, cadence if present, caps, finale race turns, fan milestones); the list of fixture checks for §7.4; `ScenarioPolicy` protocol and plugin skeleton; `CareerMemory`, `decisions` table; `CareerPolicy` dispatch with shadow mode | shadow mode logs a decision on every turn screen of a recorded session |
| **M4.1 Walking skeleton: first full career** | Flows Turn, TrainScan, Event (effects or top default), Recreation (plain and Light Hello row), Race (goal races, alarm clock), Concert (no lessons), End (no skill buy); readers R10, R12, R17, R19, E1–E5; a minimal scorer (gates + SST + failure gate) | **one live career from turn 1 to Career complete with no input** (Claude watching, `confirm_commits` off), rating read; a low rank is expected and fine |
| **M4.2 Lessons and songs** | R2, R8, R4; the lesson and song planner, reserve, concert lesson step, GC-END-01..03; C-03/C-07/C-13 fixtures | a career with ≥ 3 songs at every concert and 18 by turn 71 (or a logged reason); purchase cross-checks never trip falsely |
| **M4.3 Training core and skills** | the full value function with shadow prices, Light Hello (R3), energy order and outings, tier-order suite; E6 + SkillBuyer; Closer Together (R11); event overrides | tier-order suite green; a career at S or better |
| **M4.4 Races, restart, tier 2** | R3b, R9, R13, R14, R15, R7; fan milestones and secret races; RestartJudge + `give_up` with token; C-01/C-10/C-12/C-22 checks | three careers in a row finish; a staged bad start is restarted in replay, and a third bad start plays on and notifies |
| **M4.5 Benchmark** | 10-career benchmark, report, fix loop, first A/B rows if time allows; golden sessions for the new readers | §8 met; `milestone-gate` |

The first full career comes in M4.1, before lessons and skills exist. That surfaces navigation and perception gaps
across all 78 turns while the scorer is still trivial. Each later sub-milestone ends with one more full career, so
regressions show at once.

## 10. Calls Claude made (the owner may overrule)

1. **Event fallback.** If a choice's effects can't be read, pick the top option and log it with the frame (§4.5). The
   screen is known and only the effects aren't, so this isn't acting on a misread. The `event_default` count is
   reported, and M5 brings it under 2 %.
2. **Song saving off** until its fixture passes (C-10). No failure gambles (GC-TRAIN-10). No hint trimming.
3. **Lessons opened every turn** from token start (GC-LESSON-09) until the badge reader exists.
4. **Rainbow from two token types** in `performance_gain`, until `bond_types` exists.
5. **Concert cutscene box left as it is.** `concert_ff` skips the live view, so there are no extra checkbox inputs.
6. **Playbook defaults ship for every strategy conflict.** Only A/B evidence on the same setups changes them.

## 11. Open questions for the owner

**Answered 2026-11-13 (owner: "Approve as written", taking the recommendations):**
1. Benchmark setups: Kitasan Black (Grand Concert, deck 3, the career started 2026-11-13 with a borrowed SSR Light
   Hello) plus two more setups the owner picks before M4.5. Setups may vary in borrowed card and rental parents; the
   benchmark records the exact setup of each career.
2. M4 exits at ≥ 8/10 S, median ≥ 14,500, ≥ 3/10 S+. Consistent S+ (median ≥ 15,900) is M6's exit.
3. (a): the owner, or Claude in development, starts each career; after a GC-RESTART give-up the bot pauses and
   notifies.
4. The career simulator v0 moves to M6, calibrated from M4's decision logs.

The questions as asked:

1. **Benchmark setups.** Which 3 (or more) trainee + deck + parent setups should M4 benchmark on? Can they be
   repeated, given that the borrowed card and rental parents change? Every number in §7–§8 depends on this.
2. **Where the S+ bar sits.** Proposal: M4 exits at ≥ 8/10 S, median ≥ 14,500 and ≥ 3/10 S+, and "consistent S+"
   becomes M6's exit (median ≥ 15,900). Or should M4 already demand consistent S+?
3. **Who starts each career, and what follows a GC-RESTART give-up?**
   - (a) Recommended: the owner (or Claude in dev) starts each career. After a give-up the bot pauses and notifies.
   - (b) The bot repeats the last setup itself. That pulls the setup screens, borrowed-card choice and TP use from M7
     into M4.
4. **Career simulator v0.** The restart design puts it in M4. Proposal: move it to M6, where rollouts need it, and
   calibrate it from M4's decision logs. M4 measures with live careers and `redecide`. A simulator built before any
   bot careers exist would be calibrated on nothing.

## 12. Left to the builder

- Package internals within the layout of §4, class and test names, and exact config keys and their initial values
  (within the rules cited, units on every value).
- How each reader is built (templates, glyphs, colour or OCR; ADR 0006/0007), and its regions and fonts.
- How parametric edges are expressed in `graph.yaml`, and the exact flow state machines.
- The `decisions` schema details, the `report` layout and the shadow-mode comparison output.
- The order of tasks inside a sub-milestone, and which tasks run in parallel worktrees.
- The projection multipliers and value-term weights, as long as the tier-order suite passes.
