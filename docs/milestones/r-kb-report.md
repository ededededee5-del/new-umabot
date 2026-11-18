# Knowledge-base upgrades: simulator and live report

Plan: `docs/superpowers/plans/2026-11-17-knowledge-base-upgrades.md`. Spec:
`docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md`.

Harness: `python tools/sim_panel.py` (config A vs B on the same seeds, `--deck live`). Seeds: tune 1..200 and
holdout 13001..13400 per trainee.

The panel:
- `[Gilded Shrine to Glory] Kitasan Black` (medium)
- `[El☆Número 1] El Condor Pasa` (mile)
- `[Hot☆Summer Night] Maruzensky` (sprint/mile)

To keep an upgrade, all three must hold on the holdout:
1. The pooled gain is over 2 SE.
2. No trainee is below −2 SE.
3. No trainee's completion drops by more than 1%.

## §0 Baseline (HEAD ea145c4, today's config.yaml)

| Trainee | Seeds | Completed | Mean rating | p10–p90 | S or better | Songs | Great concerts |
|---|---|---|---|---|---|---|---|
| Kitasan Black | tune 200 | 100% | 14,437 | 13,436–15,480 | 50% | 14.6 | 3.8 |
| El Condor Pasa | tune 200 | 100% | 14,286 | 13,152–15,561 | 40% | 14.4 | 3.8 |
| Maruzensky | tune 200 | 100% | 15,689 | 14,363–16,938 | 88% | 15.3 | 3.9 |
| Kitasan Black | holdout 400 | 100% | 14,321 | 13,288–15,460 | 45% | | |
| El Condor Pasa | holdout 400 | 100% | 14,430 | 13,201–15,711 | 46% | | |
| Maruzensky | holdout 400 | 100% | 15,731 | 14,490–16,916 | 90% | | |

Live reference: every finished career of these trainees completed. El Condor Pasa scored S 15,176; Maruzensky
scored S+ 17,366; Kitasan's tuned careers averaged S 14,923 (r-m6-report).

**Step 0 verdict: no refit needed.** Every panel trainee completes ≥ 90% (in fact 100%) in the simulator, so
`RACE_SCORE_SCALE` stays 2.4.

Two notes:
- The simulator runs a little pessimistic against the live results.
- The simulator buys about 14.5–15.3 songs and earns about 3.8 Great Successes out of 5 concerts. That's the room
  U2 is aimed at (the target is 18 songs and 5 of 5).

## §D-2 Skills added (Task 3)

`tools/add_missing_skills.py` was run against a fresh read-only copy of master.mdb (2026-11-17). It added 10 rows:

- Three golds at 508 each: Crescent Gale (150 SP), Sharp Arc (150), Master of Declines (170).
- Three uniques: Hands in the Air Like Ya Don't Care!, A Warm Cup for You, Fresh☆Parlor.
- Their inherited whites (180 each, 200 SP).
- One negative: Gonna Be Ur #1 FRFR (−174).

Every grade and cost matches KB-A D8. All 742 existing rows match master.mdb exactly.

Every comparison from here on runs on the new table, on both sides.

## §D-3 Events added (Task 4)

`tools/import_kb_events.py` read KB-A D14:
- 687 records were certain and 814 were skipped. The skipped ones have conditions, effects it didn't understand,
  random outcomes run together (a kind listed twice in one choice), or JP-only text.
- 42 (now 41: "Sloppy Captain?" was removed after the final review, because its title normalises like the skipped random event "Sloppy Captain") of the certain titles weren't in `data/events.json` (normalized title compare) and were added with `source:
  "KB-A D14"`. There are 37 support events, 5 trainee outfit events, and 1 scenario event (YAWARA ROAD).
- The gap analysis estimated 107 missing titles. The rest are uncertain lines, and the importer refuses to guess.

## §U8 Skill shop: B/C/G-aptitude skills scored at their multiplier (Task 5)

`kb.skill_filter` controls which skills the shop may buy when a skill's condition names a distance or style the
trainee doesn't have at A. The rating then counts at the aptitude multiplier (B/C ×0.9, D–F ×0.8, G ×0.7; KB-A
2.4).

| Rule | Seeds | Kitasan | El Condor Pasa | Maruzensky | Pooled | Verdict |
|---|---|---|---|---|---|---|
| multiplier (B+) | tune | +897 ± 13 | +0 ± 0 | +470 ± 13 | +455 ± 6 | KEEP |
| multiplier_any | tune | +1,140 ± 17 | +216 ± 12 | +515 ± 14 | +624 ± 8 | KEEP |
| multiplier_surface | tune | same as multiplier_any | | | +624 ± 8 | (no surface-only offers) |
| **multiplier_any** | **holdout** | **+1,103 ± 13** | **+218 ± 8** | **+504 ± 11** | **+608 ± 6** | **KEEP** |

Completion was +0 throughout, and so was the stat score. The gain comes entirely from skill rating: the skill points
left over at the end now buy skills that still add rating. Shipped as `kb.skill_filter: multiplier_any`.

Caveat for CM careers (recorded in m9-questions.md): CM builds buy from their slot's list, not by rating.

## §U1 Token value in training and events (Task 6): REJECTED, switch off

Turned on, `kb.tokens` adds a `tokens` term to every training: points × price, × `scarce_mult` for Visual and the
wallet's lowest type. Event performance lines are priced the same way (before, they scored 0).

| Variant (early / late / scarce) | Seeds | Kitasan | El Condor Pasa | Maruzensky | Pooled | Verdict |
|---|---|---|---|---|---|---|
| 2.4 / 1.2 / 1.5 (KB-A 8.3 as given) | tune | −166 ± 109 | +39 ± 100 | −53 ± 82 | −60 ± 56 | REJECT |
| 1.2 / 0.6 / 1.5 | tune | −37 ± 101 | +57 ± 82 | +75 ± 69 | +32 ± 49 | REJECT |
| 3.6 / 1.8 / 1.5 | tune | −268 ± 108 | +58 ± 85 | −17 ± 93 | −76 ± 55 | REJECT |
| 2.4 / 1.2 / 1.0 | tune | −121 ± 102 | +208 ± 75 | +82 ± 87 | +56 ± 51 | REJECT |
| 2.4 / 1.2 / 2.0 | tune | −312 ± 120 | +21 ± 92 | −116 ± 88 | −136 ± 58 | REJECT |
| 1.2 / 0.6 / 1.0 | tune | +2 ± 93 | +106 ± 56 | +166 ± 61 | +91 ± 41 | KEEP (tune) |
| 0.6 / 0.3 / 1.0 | tune | +10 ± 84 | +63 ± 44 | +17 ± 46 | +30 ± 35 | REJECT |
| **1.2 / 0.6 / 1.0** | **holdout** | **−10 ± 56** | **−39 ± 64** | **+37 ± 48** | **−4 ± 33** | **REJECT** |

**Reading.** The one tune pass was a selection effect: seven variants were tried and one cleared 2 SE. On fresh
seeds it's zero. Weighting the scarce type more hurts every time. Pricing tokens doesn't help the simulated policy.
Most likely the rainbow and bond terms the scorer already has carry the same signal, since rainbows are where the
tokens come from. The simulated careers already buy about 14.5–15.3 songs and earn 3.8 of 5 Great Successes, so
tokens aren't the binding constraint. The song planner (U2) is the next test of that.

The code stays, with `kb.tokens.enabled: false`. Task 7's waste guard reads the price from it.

## §U2 Song planner (Task 7): REJECTED, switch off

`kb.songs` adds rules on top of the greedy lesson pick:
- the Classic cap: hold a song past `classic_song_cap` unless it's a friendship or SP song;
- the waste guard: with 3 songs in and the concert next turn, buy a technique only when its immediate value beats
  its token cost;
- no cap in Senior.

The live flow and the sim count songs and techniques per concert period (memory `period_*`, `car.gc.interval_*`).

| Variant | Kitasan | El Condor Pasa | Maruzensky | Pooled (tune) | Verdict |
|---|---|---|---|---|---|
| on (cap 4, guard on) | +54 ± 61 | −81 ± 61 | +169 ± 63 | +47 ± 35 | REJECT |
| cap 3 | +41 ± 65 | −61 ± 62 | +170 ± 67 | +50 ± 37 | REJECT |
| cap 5 | +59 ± 61 | −64 ± 60 | +176 ± 62 | +57 ± 35 | REJECT |
| cap 4, guard off | −0 ± 3 | +10 ± 19 | −9 ± 13 | +0 ± 8 | REJECT |

**Reading.**
- The Classic cap almost never binds: with the guard off, the planner is the greedy pick.
- The waste guard moves rating by about ±50 to 170 per trainee, in both directions, and isn't significant pooled.
- The simulated careers buy about 14.5–15.3 songs whatever the order. The song count is set by how often the shop
  offers songs (a technique-count cadence) and by the token supply, not by which learnable card is picked first.
- Reaching 18 songs would take more tokens (rainbows), or more techniques earlier to unlock songs sooner. That's a
  different lever.
- The simulator's Grand Concert module is marked experimental (its technique cadence is unverified), so this verdict
  is the simulator's.

The code stays, with `kb.songs.enabled: false`. The live flow keeps the period counts in memory, so a later planner
or a live check can use them.

## §U4 Energy lesson instead of a Rest (Task 8): REJECTED, switch off

With `kb.energy_lessons` on, the simulator holds energy techniques out of the before-scan purchase. From `from_turn`
on, it replaces a Rest decision with the biggest learnable energy technique, then decides the turn again (once).

| from_turn | Kitasan | El Condor Pasa | Maruzensky | Pooled (tune) | Verdict |
|---|---|---|---|---|---|
| 25 (Year 2, KB-B Part C) | −77 ± 44 | +32 ± 44 | +16 ± 42 | −10 ± 25 | REJECT |
| 13 | −90 ± 46 | +65 ± 48 | +4 ± 52 | −7 ± 28 | REJECT |
| 37 | −61 ± 33 | −1 ± 37 | −18 ± 32 | −27 ± 20 | REJECT |

**Reading.** The simulated policy rests about 2 times a career (§0: rest 2.2 per career for Maruzensky), so there
is little to replace. Holding energy techniques back costs the technique count that unlocks songs. The Static Nexus
advice ("rest only 5–6 times") is already what the bot does.

The live navigation for the detour (a second Lessons visit) was not built. The switch is off, and the plan built it
only for a kept upgrade. The simulator side and `energy_pick` stay, with `kb.energy_lessons.enabled: false`.

## §live-1 Mid-plan live career (Task 9): not run

Its purpose was to check the token, song and energy-lesson upgrades live before the weight searches build on them.
All three were rejected in the simulator and are off, so there's nothing to check. The only kept upgrade so far, U8
(skill shop), is checked in the final live careers (Task 14).

## §U3 Guts and Wit weights (Task 10): KEPT (Wit), Guts unchanged

Coordinate search on the tune seeds, one key at a time, each pooled B − A against the current best:

| Key (on today's config) | Pooled (tune) | Verdict |
|---|---|---|
| stat_weight.guts 0.1513 → 0.1059 / 0.1967 / 0.3026 / 0.6052 | +23 ± 13 / +4 ± 13 / +15 ± 35 / −36 ± 48 | REJECT all |
| stat_weight.wit 1.486 → 1.9318 (held M6 candidate) | +222 ± 57 | KEEP |
| wit_soft_cap 765 → 900 / 1100 | +41 ± 14 / +41 ± 14 | KEEP |
| *on wit 1.9318:* wit_soft_cap → 900 / 1100 | +69 ± 18 / +77 ± 18 | KEEP 1100 |
| *on wit 1.9318:* stat_weight.guts → 0.1059 | +5 ± 15 | REJECT |
| *on wit 1.9318:* stat_weight.wit → 2.5113 | −21 ± 57 | REJECT |

**Holdout: wit 1.9318 + wit_soft_cap 1100 against today's config.**

| | Kitasan | El Condor Pasa | Maruzensky | Pooled |
|---|---|---|---|---|
| holdout 400 each | +224 ± 73 | +114 ± 60 | +343 ± 66 | **+227 ± 38 (KEEP)** |

Completion was +0 for all three.

Beyond the panel (200 seeds 13001+ each, the change applies to every trainee):

| Trainee | Result | Completion |
|---|---|---|
| Meisho Doto | +146 ± 113 | +0% |
| Grass Wonder | +340 ± 118 | +2% |
| Nice Nature | +130 ± 180 | |
| Rice Shower | +96 ± 172 | |
| Super Creek (Murmuring Stream, Long) | −151 ± 209 | −2% (noise; watch live) |
| Sakura Bakushin O | +328 ± 83 | |
| Agnes Tachyon | +62 ± 253 | +0% |

Guts stays 0.1513. KB-A's "Guts 1000–1300" didn't hold up in the simulator: more Guts weight costs rating.

## §U6 Bond window and multi-bond bonus (Task 11): REJECTED, unchanged

Run on today's config, with U3 in:

| Change | Pooled (tune) | Verdict |
|---|---|---|
| old_bot.early_turns 17 → 24 (KB-A 4.2: every card at 80 bond by turn 24–30) | −56 ± 36 | REJECT |
| old_bot.early_turns 17 → 30 | −58 ± 38 | REJECT |
| old_bot.bond_late_factor 0.2573 → 0.1801 / 0.3345 | −5 ± 33 / +3 ± 21 | REJECT |
| kb.bond multi-bond bonus (≥ 3 cards under the cap: KB-B F.2 #4), value 5 / 10 / 20 | +11 ± 38 / +25 ± 48 / +11 ± 56 | REJECT |

**Reading.** The simulator-tuned bond window (fade by turn 17) beats the knowledge base's "bond until turn 24–30".
Valuing bond longer pulls training away from stats in the Classic year. The multi-bond rule adds nothing the per-card
bond term doesn't already give. The code stays, with `kb.bond.enabled: false`.

## §U7 Mood and failure thresholds (Task 12): REJECTED, unchanged

| Change | Kitasan | El Condor Pasa | Maruzensky | Pooled (tune) | Verdict |
|---|---|---|---|---|---|
| gates.recreation_mood_max BAD → NORMAL (KB-A 4.3) | −20 ± 107 | +24 ± 99 | −122 ± 108 | −39 ± 60 | REJECT |
| old_bot.failure_cutoff 7 → 10 (KB-A 4.3) | −13 ± 18 | +6 ± 58 | −24 ± 43 | −10 ± 25 | REJECT |
| old_bot.failure_cutoff 7 → 5 (control) | +65 ± 55 | +96 ± 92 | +25 ± 47 | +62 ± 39 | REJECT (1.6 SE) |

`hard_failure_cap` stays 20 (spec). Recreating at Normal mood costs turns the simulated policy doesn't get back.
Allowing 10% failure is neutral. The stricter control (5%) leans positive but doesn't clear 2 SE. It's left for a
later tuning pass, not shipped.

## §U5 Unique-level fan milestones and Akikawa's bond (Task 13): REJECTED, switches off

**Fan part** (`kb.fan_milestones.enabled`): the race planner races for the unique-level fan checks (playbook
`fan_milestones`: turn 51 60k, 55 70k, 71 120k; dirt 40k/60k/80k). It's paced like the entry fans (within
`lookahead` turns of a check, once the free turns left are no more than the races needed plus 2).

| Variant | Kitasan | El Condor Pasa | Maruzensky | Pooled (tune) | Completion |
|---|---|---|---|---|---|
| lookahead 12 | −1,623 ± 139 | −1,124 ± 130 | −378 ± 89 | −1,041 ± 70 | −6 / −7 / −2% |
| lookahead 20 | −320 ± 125 | −1,465 ± 152 | −372 ± 89 | −719 ± 72 | −2 / −12 / −1% |

Racing for fans costs training, and then goal races. Fans aren't the constraint anyway. In 80 simulated careers
(Kitasan and Maruzensky, seeds 1–40), the April check had enough fans 94% of the time. El Condor Pasa's unique
score sits at 240 in every career either way.

**Akikawa part** (`kb.fan_milestones.akikawa_weight`): in those same 80 careers, Director Akikawa's bond was green at
the April check only 28% of the time. That's the real constraint, worth about 0.7 × 170 ≈ +117 rating a career if it
were free. The decider adds `weight × (60 − bond)` on the facility she's on, before turn 55 (sim: her bond from the
career; live: partner 102 in the packets).

| akikawa_weight | 0.3 | 1 | 3 | 6 | 12 |
|---|---|---|---|---|---|
| Pooled (tune) | +3 ± 38 | −97 ± 59 | −281 ± 65 | −502 ± 79 | −575 ± 73 |

Pulling training toward her facility costs more stats than the April level gives back. Rejected at every weight.

So the live packet plumbing for her bond (partner 102) was not built. The planner code and the simulator's
`akikawa_bonds` stay, with both switches off and the weight at 0.

The 120k check's turn (C-05: playbook turn 71, KB-A "Senior year-end") was not settled. It doesn't matter with U5 off.

## Summary: what shipped (simulator, holdout 13001..13400 × 400 per trainee)

Today's config against the morning's (HEAD ea145c4: `kb.skill_filter strict`, Wit weight 1.486, Wit soft cap 765).
Both sides use the new skill and event data.

| Trainee | Morning mean | Now mean | B − A (paired) | S or better | S+ |
|---|---|---|---|---|---|
| Kitasan Black | 14,321 | 15,648 | **+1,326 ± 70** | 45% → 89% | 3% → 41% |
| El Condor Pasa | 14,430 | 14,762 | **+332 ± 59** | 46% → 62% | 7% → 12% |
| Maruzensky | 15,731 | 16,578 | **+847 ± 64** | 90% → 98% | 43% → 72% |
| **Pooled** | | | **+835 ± 37** | | |

Completion was 100% on both sides.

| Upgrade | Verdict | Switch |
|---|---|---|
| U8 skill shop (off-aptitude skills at their multiplier) | KEPT (+608 ± 6) | `kb.skill_filter: multiplier_any` |
| U3 Wit weight 1.9318, Wit soft cap 1100 | KEPT (+227 ± 38) | `scorer.old_bot` |
| U1 token value | rejected | `kb.tokens.enabled: false` |
| U2 song planner | rejected | `kb.songs.enabled: false` |
| U4 energy lesson for a Rest | rejected | `kb.energy_lessons.enabled: false` |
| U6 bond window, multi-bond bonus | rejected | `kb.bond.enabled: false`, `early_turns` 17 |
| U7 mood and failure thresholds | rejected | unchanged |
| U5 fan milestones, Akikawa's bond | rejected | `kb.fan_milestones` off, weight 0 |

Data:
- 10 skills added from master.mdb, among them three 508-rating golds.
- 42 events added from KB-A D14.
- Both knowledge bases saved in `docs/reference/knowledge-base-2026-11-17/`.

Pending: the live confirmation (Task 14, needs the owner's OK). The simulator ran pessimistic against the live
results before today (§0), so the live gain may differ.

### U8 beyond the panel (final review's spot-check)

`kb.skill_filter` strict → multiplier_any, 200 seeds 13001+ each, today's config otherwise:

| Trainee | Gain | Completion |
|---|---|---|
| Gold Ship (End, Long) | +858 ± 23 | +0% |
| Super Creek (Murmuring Stream, Long) | +387 ± 16 | +0% |
| Rice Shower (Long) | +544 ± 18 | +0% |
| Manhattan Cafe (Long) | +716 ± 21 | +0% |

## §live-final Live confirmation (Task 14)

| # | Trainee | Result | Before (post-M6 live) | Notes |
|---|---|---|---|---|
| 1 | Kitasan Black | **S+ 16,596** (stat score 10,980) | S, mean 14,923 | 18 songs (Girls' Legend U, I Wanna Win with You bought). Four first-time situations met and fixed: game hang (95a371b), confirm overflow with a gold's white (e4bae42), Song Acquired popup and a gold '4' (7199e82), tinted lesson cards (4fff1d8) |
| 2 | El Condor Pasa | **S+ 16,235** (stat score 10,417) | S 15,176 (her last live career) | 81.9 min, one run, no pauses; median 40 s a turn |
| 3 | Maruzensky (speed test) | **S 15,830** (stat score 10,176) | S+ 17,366 (her one earlier live career) | 57.9 min with every speed switch on; one pause (a gold '6', b41a287). One concert was a plain Success (4 of 5 Great). Inside the simulator's range for her (p10–p90 ≈ 15,200–17,900); one career can't tell a speed side effect from luck |

## Speed (owner 2026-11-17)

| Career | Config | Bot time | Median turn | Facility taps | Lessons visits | 15 s timeouts |
|---|---|---|---|---|---|---|
| Kitasan Black | before | ~87 min | 44 s | 296 | 59 (38 empty) | 6 |
| El Condor Pasa | before | 81.9 min | 40 s | | | 3 recoveries |
| **Maruzensky** | **every speed switch on** (`tap-speed.yaml`) | **57.9 min** | **26 s** | **39** | **23** | **1** |

The speed switches:
- `career.packet_facilities`: 65 uses, 0 disagreements with the screen.
- `career.skip_empty_lessons`.
- `career.skill_visit_points` at 1000. This had no visible effect: still 9 skill visits, because the visits before goal races dominate.
- `nav.reuse_obs_s` at 1.5 and `nav.still_s` at 0.3.
- The new event arrivals in the graph.

That's about 24 minutes saved, roughly 30% faster. The switches stay off in `config/umabot.yaml` until the owner chooses them for the loop.
