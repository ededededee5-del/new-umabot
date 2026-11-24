# Set up build revamp: a build card per trainee

Date: 2026-11-23. Owner's sketch and rulings in chat (2026-11-23). Builds on the
[Set up build design](2026-11-22-set-up-build-design.md) (legacy picking at career start), which stays as the engine.
Back to [Home](../../../Home.md).

## Why

The owner wants each trainee's build to read as one card: who she is, how she should run, what she's being trained
for, and the support cards that give the best result. Today's page is ten spark buttons and a legacy list. The
purpose (rank, sparks, Champions Meeting) is the owner's long-term plan for each trainee: rank for team rank, sparks
for farming good sparks, Champions Meeting once CM teams are being built.

## Scope: three pieces, in this order (owner, 2026-11-23)

1. **This design: the page.** Everything below.
2. Spark mode: careers played for good sparks (not built; brainstormed separately).
3. Champions Meeting mode: careers trained for the next CM course (the offline M9 module exists; brainstormed
   separately).

## Goals

- One Set up build page (Roster > Set up build, the same place) laid out as the owner's sketch:
  - top left: the page title and the trainee picker; top right: her photo;
  - a row: **Style** (Front / Pace / Late / End), **Distance** (Sprint / Mile / Medium / Long), **For** (Rank / Sparks /
    Champions Meeting);
  - bottom left: **the support cards** she'll use, as card pictures: the five cards of her named preset (Support
    Formation deck) plus the Friends slot, with the preset's name;
  - bottom right: **a GIF of her** doing something silly, from a link the owner pastes once per trainee.
- Save / Clear as today. A trainee with no build: "No build saved: careers use Auto-Select", as today.
- What the bot does with a build: unchanged for v1 (below).

## Non-goals

- No new career play. Purpose **Rank** is what careers do today. **Sparks** and **Champions Meeting** builds are
  saved and shown with a "Not playable yet: careers play for rank" note until their modes exist. They still pick
  her legacies at career start, like any saved build today (owner, 2026-11-23: "lets do your pick").
- Style and distance don't change the race plan or training in v1. **Claude's call**, against the playback in chat
  that said "for rank builds the race plan too": changing the race plan is career play, which the speed and rank
  standards send through the simulator first. It goes with the modes work.
- No gallery of all trainees' builds (option B; can come later on top of this).
- No Tenor search from the app (it needs a Google API key; the owner picked paste-a-link).
- No deck editing in the game, ever. The page shows decks; the bot only pages to a named deck (`career.select_deck`).

## Anti-goals

- Builds that were saved before this change must keep working (El Condor Pasa's Dirt build, any spark-only build).
- The page must never send anything about the owner out: pictures go by card id only, as the Roster photos do.
- A broken link, a missing picture or an offline PC must never break the page or a career start.

## Approaches (picked: A)

- **A. Rework the page in place (picked by the owner).** Same menu place and trainee picker, the new layout; style
  and distance replace the ten spark buttons and become the build's sparks; pictures from GameTora cached on disk.
  One trainee at a time.
- B. A gallery of every trainee's build card plus this layout as the detail view: about twice the work. Later, if
  wanted.
- GIF: **paste a link (picked)**, or search Tenor from the app (needs an API key, sends searches out).

## How it fits what exists

- **Builds** live in `config/builds.json` (git-ignored, written by the app) through `umabot/legacy/builds.py`
  (`Build`: `sparks` 1-3 of `turf dirt front pace late end sprint mile medium long`, `pin_own`, `pin_guest`).
  New fields: `purpose` (`rank` | `sparks` | `cm`, default `rank`), `style`, `distance`, `surface` (each optional),
  `gif_url` (optional). The `sparks` the legacy picker uses are derived from style, distance and surface (in that
  order; at most three) and **stored** as today, so `Build`'s 1-3 sparks rule and every reader stay as they are. At
  least one of style, distance or surface is needed to save (Claude's call: today's rule of at least one spark; with
  none, the page says so and Save stays off). A build saved before this change (sparks only, no style/distance)
  loads unchanged and the page shows its sparks under the row. When a trainee has no build, the row is prefilled from
  her `data/owned_trainees.json` style, distance and surface, and nothing is saved until Save (Claude's call).
- **Surface (Turf / Dirt, optional)** is **Claude's call**, not in the sketch: today's only live build is Dirt on El
  Condor Pasa, and dropping the surface would lose it. It sits as a small third choice next to Distance.
- **Trainee photo**: `umabot/app/pictures.py` already downloads and caches GameTora stand pictures by card id.
  Support cards and GIFs need their own caches (own subfolder and file prefix, their own image checks and size caps):
  `PictureCache` falls back to a trainee icon by `card_id // 100`, accepts PNG/JPEG under 2 MB only, and support ids
  could collide with trainee card ids.
- **Support cards**: the presets and their cards are in `docs/reference/trainee-runs.md` (the deck optimiser's picks,
  2026-11-22) and the trainee → preset name map in `data/trainee_decks.json`. The cards per preset move into data
  (e.g. `data/trainee_decks.json` gains `"presets": {"Speed": [support card ids…], …}` plus the Friends card), so
  the page reads data, not a Markdown table. Each preset stores its five ids in full (Speed-V and Medium-T as their
  own lists, not "as Speed but"), plus a `friend` id per preset; today every preset's Friends slot is [From the
  Ground Up] Light Hello (Claude's call: a per-preset field, so a deck can differ later). The five cards' ids come
  from `data/owned_supports.json` (a test checks every id is there); Light Hello is borrowed, so her id comes from
  the game's support card list (master.mdb, read-only copy). Adding `presets` keeps `decks` as it is
  (`umabot/policy/start.py` reads it). Card pictures download once from GameTora by support card id.
- **The legacy list** of today's page (the ranked legacies and the pins) stays, under the cards, collapsed by default:
  it's how a build's pick is checked and pinned.
- **GIF**: a pasted link. It is downloaded once and cached on disk (an image of type GIF/PNG/JPEG/WebP, at most
  10 MB), then shown from the cache; the link must be https. A Tenor page link (tenor.com/view/…) isn't an image:
  the page says to use "Copy image address" on the GIF instead.
- **Hide names** (Settings): the page masks names as today, and with hide names on it shows initials instead of the
  photo and no card pictures or GIF, as the Roster does (the Roster gets no card id then). That check is new in the
  page code: `api.picture` itself has none.

## Left to the builder

- The exact GameTora URL for support card pictures (check the pattern the trainee photos use, and that a few owned
  cards load).
- Layout details (spacing, sizes, how the not-playable note looks) within the app's existing style (app.css tokens).
- How the legacy list collapses.

## Done when

- The page shows the sketch's layout for any owned trainee, saves and clears builds, and an old spark-only build
  loads and still drives the legacy pick.
- Tests for the `Build` change (old files load, derived sparks, validation), the GIF link checks, and the page API.
- A screenshot of the page with a saved build, sent to the owner.
