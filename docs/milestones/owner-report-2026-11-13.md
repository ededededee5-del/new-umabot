# What happened while you were away (2026-11-12 night → 2026-11-13 afternoon)

Branch `restart`. Nothing was pushed. No carats were spent. Your settings were left as they were: every "Do not show
again" box was unticked before OK, and the Skip button was left on "Skip ▶▶".

## In one paragraph

Milestone 2 (perception: the bot reads the screen) went through four graded test rounds. Each one used a session
recorded live and hand-labelled before the bot saw it.

- **Round 4:** the turn screen read 100% and the training screen 100%, apart from one bond colour hidden under a hint
  badge, and every speed target is now met. Most misses are refusals, which is the rule: the bot says "not sure" and
  pauses rather than guess.
- **Still to fix:** that one wrong bond, and some pages the bot doesn't know yet being taken for screens it does.

Milestone 3 (moving around the game and recovering when stuck) is about two-thirds built:

- **Built and merged:**
  - recovery ladder
  - Escape key and game restart
  - screen graph (40 edges covering every recorded screen change)
  - dialog list
  - navigator with carat and checkbox safety
  - watchdog, notifications and run database
- **Still in progress:**
  - replay harness (in progress)
  - the live test

Round 4 has been run on golden-e. golden-f is recorded and labelled, ready for round 5.

## Your game account

- **Maruzensky career (yours):** finished during the data sessions. A rank, rating 11,416, 13 races and 10 wins, URA
  Finale won, all 9 goals. Sparks: Speed 3★, Front Runner 3★, unique 2★. She caught a Migraine mid-career, which was
  cured at the Infirmary.
- **New Kitasan Black career** (started for test data, Our Grand Concert):
  - All 11 goals met: Make Debut, Sapporo JS, St. Lite Kinen 1st, Kikuka Sho 2nd, Arima Kinen 1st (Classic),
    Osaka Hai 1st, Tenno Sho Spring 3rd, Takarazuka Kinen 1st, Tenno Sho Autumn 1st, Japan Cup 1st, Arima Kinen 1st.
  - All 5 concerts succeeded.
  - URA Finale Qualifier and Semifinal 1st.
  - **The career is still open on the URA Finale Finals turn screen.** Play it out or leave it, as you like.
- **Spending:**
  - Skill points, lesson points and outings were spent on the Kitasan career.
  - The daily Login Bonus gave you 25 free carats, received, not spent.
  - No TP, items or alarm clocks were used.
- **Things that happened during play** (all handled, and noted as cases the bot must handle):
  - The daily reset ("Date Changed") sent the game to Home mid-turn.
  - A "Session Error" (inactivity) sent it to the title screen.
  - Two event choices ("Eat up the Festival!", "Forget Me Not!") were picked by accident. A tap meant to advance the
    text landed on a choice row as the choices slid in. The navigator now refuses to tap unless the event screen is
    still.

## Milestone 2: test rounds

Each round is graded on a session the bot had never seen. After a round, that session becomes practice data and a new
one is recorded.

| Measure | Round 1 (golden-b) | Round 2 (golden-c) | Round 3 (golden-d) | Round 4 (golden-e) | Target |
|---|---|---|---|---|---|
| Screens recognised | 86.1 % | 97.6 % | 96.7 % | 98.4 % | ≥ 99.5 % |
| Turn screen, every field | 85.1 % | 100 % | 91.8 % | **100 %** | ≥ 99 % |
| Training screen, every field | 79.8 % | 94.4 % | **99.1 %** | 100 % (bonds 98.8 %) | ≥ 99 % |
| Wrong values (any field) | 17 | **0** | **0** | 1 (a bond under a hint badge) | 0 |
| Slow read time (p95) classify / turn / training | 200 / 855 / 276 ms | 93 / 964 / 403 ms | 42 / 330 / 76 ms | **39 / 102 / 88 ms** | 50 / 300 / 200 ms |

Round 4 met the turn reader, training gains and failure, and all three speed targets. It missed:

- **One wrong bond colour,** the first wrong value since round 1. A card's bouncing "!" hint badge covered the bond
  bar above it.
- **Login Bonus and Uma Outing pages** were called a concert or a race result; they should be `unknown`.
- **Three event frames** were refused.

An agent is fixing these on practice data. Round 5 (golden-f, recorded and labelled, never opened) runs after that.
Gaps already seen while labelling:

- **URA Finale turn screens:** the date line reads "Finale Underway", so the turn reader refuses them.
- **Landscape views:** the race playback on some G1s (where View Results is locked) and the Grand Concert switch the
  game to a landscape view. The recorder crops it, so the bot can't see it yet.

## Milestone 3: navigation and recovery

| Task | State |
|---|---|
| 1–4: Escape key, game close/relaunch, screen graph model, notifier + heartbeat + watchdog, run database | merged |
| 5: dialog list (18 dialog types; the carat check always comes first) | merged |
| 6: screen graph catalogue (no gaps across all five practice sessions) | merged |
| 7: navigator (acts only on still, known screens; never clicks an unknown screen; Escape-only back; cancels dialogs it didn't open; unticks "Do not show again" before every OK) | merged |
| 8: recovery ladder (Escape → Home → restart → back-off → pause; at most 3 restarts an hour; a step only counts if the game responded) | merged |
| 9: replay harness and fault injection | in progress |
| 10: bot loop and CLI (`umabot run` / `nav` / `tour`) | merged |
| 11: replay runner and fault-injection gate | not started |
| 12: live test in the game, then the M3 report | not started; needs M2's gate |

Tests: the full gate passes on `restart` with 1700 tests. Each piece was also reviewed by a fresh reviewer or checked
by breaking its safety rules on purpose.

## What I'd like you to know or decide (nothing is blocking)

1. **The Kitasan career** is open at the URA Finale Finals. Finish it whenever you like.
2. **Your settings were left unchanged.** Every "Do not show again" box was unticked before OK, on Rest, Recreation,
   Infirmary and the new Race Playback dialog. The Grand Concert "skip cutscene" box was already unticked and stayed
   that way.
3. **The full decision log** is in the two ledgers:
   - `.superpowers/sdd/2026-11-12-restart-m2-perception/progress.md`: 65 rulings
   - `.superpowers/sdd/2026-11-13-restart-m3-navigation/progress.md`: 78 rulings

   Each ruling is written as decision — why — cost if wrong. They are git-ignored scratch files. The full lists go into
   the milestone reports when M2 and M3 close.
4. **Two cases still pause instead of recovering on their own:** the daily reset (its Login Bonus pages aren't
   catalogued yet) and Session Error. Both are planned for the live test at the end of M3.
