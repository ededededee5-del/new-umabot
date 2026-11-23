---
date: 2026-11-22
type: design
status: draft (owner review; fallback and simulator rulings in)
---
# Set up build: pick legacies by spark

Back to [Home](../../../Home.md). Related: [speed and rank roadmap](2026-11-21-speed-and-rank-roadmap.md),
[trainee runs](../../reference/trainee-runs.md).

## Why

The owner builds veterans for team slots (Team Trials, Champions Meeting): long, dirt, sprint, closers and so on. What
a trainee can become depends on her aptitudes, and the pink sparks of her two legacies are how a G or B aptitude is
raised (owner, 2026-11-22: "to build a dirt umamusume you would need dirt aptitude spark"). Today the career starter
presses the game's **Auto-Select (include guests)**, which picks by the game's own score, never by the spark the run
needs. The owner's words: a "set up build" in the app, "choose the trainee you want to train and what to train them
for, so then it could look through all of the veterans and friend legacies we have and see which would be the best
to use."

Supporting work already done (2026-11-22): 23 followed trainers with 9-star legacies for Dirt, Sprint, Mile, Long,
Front, Pace, Late and End (list: `data/friend_candidates.local.json`, local only), and the owner's 92 veterans read from
the login packet (3 carry any Dirt spark).

## Goals

- In the app, a **Set up build** page: pick a trainee and up to three target sparks in priority order (any of the ten
  pink aptitude sparks: Turf, Dirt, Sprint, Mile, Medium, Long, Front Runner, Pace Chaser, Late Surger, End Closer).
- The bot ranks every candidate legacy (the owner's veterans and the followed trainers' shared legacies) by the stars
  it would bring for those sparks, its own and its two parents', and shows the ranking with the chosen pair.
- At that trainee's next career start the bot puts the chosen legacies in the two slots (at most one guest, the game's
  rule) instead of pressing Auto-Select, checks on screen that the slots hold them, then goes on as today.
- A build is saved per trainee and used for every career of hers until the owner clears or changes it.

## Non-goals

- Blue (stat), green (unique) and white (skill/race) sparks. Later, if wanted.
- Choosing the trainee's deck (already done: `career.select_deck`) or her run plan.
- Following or unfollowing trainers, or anything else on uma.moe, from the bot.
- Breeding plans (which veteran to make next).

## Anti-goals (a failure even if it works)

- Ever spending carats. A guest legacy costs monies; any dialog showing a carat price is cancelled and the bot pauses
  (the Actor's carat guard, as everywhere).
- Guessing which legacy is in a slot. If the bot can't confirm the slot holds the chosen legacy, it does not press Next
  on that pick.
- Making careers without a build worse or slower: no build set means exactly today's behaviour.

## Constraints

- CLAUDE.md hard rules: no carats, stop when unsure, master.mdb read-only from a copy, input only through the Actor
  (plugin taps included).
- Packets (CarrotBlender) are decoded and redacted; they never leave the PC.
- The starter's existing flow and pauses stay (`umabot/policy/start.py`, `StartPolicy._legacy`); the build is a new
  branch inside it.

## Approaches

1. **Packets choose, screen confirms (chosen, Claude's call).** The game already sends every candidate's sparks: the
   owner's veterans (`trained_chara` in the login response and in `single_mode_finish_common`), and the followed
   trainers' shared legacies (`succession_trained_chara_data.succession_trained_chara_array` in a response at career
   setup; 7 entries on 2026-11-22, each with `factor_info_array` and its parents' in `succession_chara_array`). Ranking
   is exact and instant. The screen is used only to reach the chosen legacy in the Legacy Select lists and to confirm
   the slot shows it.
2. **Screen only.** Open each candidate's details in the game and read its sparks by OCR. No packet dependency, but
   slow (92 veterans), fragile (small spark text, stars), and it repeats work the packets already did.
3. **Recommend only.** The app shows the ranking; the owner picks in the game by hand before the bot starts. Simple and
   safe, but it needs the owner at every career start, which defeats unattended loops.

Approach 1 keeps the bot unattended and exact; approach 3 stays as the fallback the page always offers (the ranking is
useful on its own).

## Design

### Data

- **Legacy store** (`umabot/legacy/store.py`, new): every time a packet carries `trained_chara` (own) or
  `succession_trained_chara_array` (guests), the bot writes a snapshot to `data/legacies.local.json` (git-ignored):
  per legacy its `trained_chara_id` and `chara_seed` (guests are keyed on both: `trained_chara_id` is numbered per
  account and the viewer ids are redacted), own / guest, card id, rank score, its own pink factors and each parent's.
  Trainer names are redacted in the packets, so the store has none. Older snapshots are replaced; guests are dated (the
  shared legacy can change).
- **Spark names and stars** from master.mdb (read-only copy): `succession_factor` (factor_type 2 = pink; rarity = stars;
  factor_group_id = the spark) and `text_data` category 147 (names). Factor id `GGGR`: group, rarity.
- **Builds** in `config/builds.json` (app-written, git-ignored like `app_settings.json`): `{card: {"sparks": ["dirt",
  "mile"], "pin_own": key | null, "pin_guest": key | null, "updated": iso}}`. **Claude's call:** a build stores the
  sparks, and the bot re-ranks at every career start from the latest store, so a better veteran it just made, or a
  guest's new shared legacy, is used. A pin (the owner clicked a row in the app) fixes that slot instead; a pinned
  legacy that is gone falls back to the ranking for that slot.

### Ranking

For a build with sparks S1..Sk (priority order): a candidate's score is the vector of stars for S1, S2, ... summed over
the legacy and its two parents (0-9 each), compared lexicographically; ties by total stars of all build sparks, then by
rank score. The pair is the best own veteran plus the best guest (at most one guest); if no guest scores above zero,
the two best own veterans. The trainee's own previous veterans of the same character are allowed (the game allows
it). Affinity (the game's compatibility marks) is **not** in the first version; it is shown if the Legacy Select screen
reads it cheaply (builder's call).

### App: Set up build page

- Trainee picker (the owned roster, `data/roster.json`), spark chips (pick up to three, drag to order).
- A table of the top candidates: character name, own/guest, stars per build spark (legacy + parents, e.g.
  "Dirt 3+3+3"), rank score. The chosen pair is highlighted; the owner can click another row to override.
- Save / Clear. A note when the store is older than a day ("open the game's Home to refresh").
- Builds also visible on the trainee in the rotation view.

### Career start

In `StartPolicy._legacy`, when the trainee has a build:

1. On Legacy Select, open slot 1, pick the build's own veteran; open slot 2 (or the guest tab), pick the guest. How a
   given legacy is found in the list (sort order, filter, position from the packet order) is the builder's to settle
   from frames; the list must be put in a known order first (a sort the game remembers is acceptable only after it is
   set explicitly each time).
2. **Confirm** each slot shows the chosen legacy: read the slot's name and its pink spark line(s) and compare with the
   store. A mismatch: clear that slot and try once more; a second mismatch: fall back (below).
3. Next, then the existing flow (deck by name, borrow, Final Confirmation).

**Fallback (owner, 2026-11-22: "Auto-Select + notify"):** if the build's legacies can't be found or confirmed, press
Auto-Select (include guests) as today, log why, and notify the owner (the app's notice and the configured notifiers),
so the career still runs and the owner sees the build wasn't applied. A half success (one slot confirmed, the other
not) also falls back: Auto-Select fills both slots.

**Guests and `career.guest_legacy` (Claude's call):** a build is the owner's explicit choice, so it ranks guests
whatever `career.guest_legacy` says; that setting keeps governing careers without a build (Auto-Select with or
without guests, as today).

### Safety

- Guest borrowing dialogs go through the dialog registry; any carat price: Cancel and pause (existing rule).
- Every new tap is a graph edge with a template or a verified point; new dialogs start `verified: false` until a real
  frame is checked (call 8).

## Simulator first (owner, 2026-11-22: "Simulate first")

Builds change the trainee's aptitudes, so they go through the simulator before they are used live (CLAUDE.md speed and
rank standards). `umabot/sim/career.py` takes aptitudes from the run plan and has no inheritance, so it needs:

- **Pink-spark inheritance:** at career start and at the two Inspiration events (Classic and Senior early April), each
  pink spark of the two legacies procs with 1/3/5 % for 1/2/3 stars, times (1 + affinity / 100), grandparents' at
  about half (`docs/reference/game-knowledge/06_inheritance_and_skills.md`); a proc raises that aptitude (the grade
  steps per star from the cited sources: umareference "chance of inheriting sparks", the IceDynamix sheet). Affinity
  from master.mdb's succession relation tables, or a fixed ○ value until those are read.
- **Aptitude effects** already in the simulator's race model (surface, distance, style grades) must respond to the
  raised grades; check that they do.
- **Calibration:** the inheritance model is checked against live careers before it is trusted (R7's method): the
  aptitude ups seen in the run DB / packets at the Inspiration events, against the model's rate.
- **The A/B (pass rule written before the run):** paired seeds, 300+ careers, a holdout, scored on P(rating >= SS
  17,500), mean rating the tie-break. Side A: Auto-Select's pick (approximated as the two highest-rank legacies);
  side B: the build's pick. For each build kind that ships (start with Dirt on El Condor Pasa and a style build).
  The owner confirms live afterwards.

## Testing

- Unit: factor decoding, star sums with parents, ranking (lexicographic, ties, one-guest rule), build file round trip.
- Packets: real redacted records from today's runs as fixtures (login `trained_chara`, career-setup
  `succession_trained_chara_array`).
- Screens: Legacy Select frames (slot picker, own list, guest list, confirmed slot) captured live, then fixtures for
  the classifier and the confirm reader.
- Policy: starter with a build → the right taps; mismatch → retry then fallback; no build → Auto-Select exactly as
  today (existing tests unchanged).
- Live: one career with a Dirt build on El Condor Pasa (Dirt B) or a Late build, owner watching the first one.

## Left to the builder

- How to reach a given legacy in each list (sort/filter/scroll) and the confirm reader's exact fields, from frames.
- Which request carries the guest list (career setup vs Legacy Select) and refreshing it when it's missing.
- The app page's layout within the existing app style.
