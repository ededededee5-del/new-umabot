# Set up build revamp Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The app's Set up build page becomes one build card per trainee: photo, style, distance, surface, purpose,
her preset's support cards as pictures, and a pasted GIF, saved into the existing builds file the legacy picker uses.

**Architecture:** `Build` (umabot/legacy/builds.py) gains purpose/style/distance/surface/gif_url and keeps storing the
derived sparks, so the career starter is untouched. Two small image caches (support cards, GIFs) sit beside the
trainee `PictureCache`. `BuildsPage` returns the card's data; app.js draws the sketch's layout.

**Tech Stack:** Python 3.12, pywebview app (vanilla JS/CSS in umabot/app/web), pytest.

**Spec:** [docs/superpowers/specs/2026-11-23-set-up-build-revamp-design.md](../specs/2026-11-23-set-up-build-revamp-design.md)

## Global Constraints

- Purpose values: `rank` | `sparks` | `cm` (default `rank`). Style: `front pace late end`. Distance:
  `sprint mile medium long`. Surface: `turf dirt`. All three optional, at least one needed to save.
- Derived sparks = style, distance, surface in that order (only the set ones); stored in `sparks` as today.
- Builds saved before this change (sparks only) load and keep working unchanged.
- Sparks/CM builds are saved, shown with "Not playable yet: careers play for rank", and still pick legacies.
- GIF: https only; GIF/PNG/JPEG/WebP by magic bytes; at most 10,000,000 bytes; `tenor.com/view/` links refused with
  the hint "Use Copy image address on the GIF"; downloaded once, cached on disk.
- Pictures go out by id only (generic User-Agent, as `umabot/app/pictures.py`); nothing about the owner.
- Hide names on: initials instead of the photo, no card pictures, no GIF.
- A failed download, a missing preset or offline: the page still draws (empty slots), never an error page.
- master.mdb only read-only, from a copy (CLAUDE.md).
- Run tests with `.venv/Scripts/python -m pytest`; commits go through the pre-commit hooks (never `--no-verify`).

## Review Focus

1. **An old `config/builds.json`** (laptop format: sparks, pins, updated only): page and career start load it; the
   row shows its sparks. Pinned by `test_old_spark_only_build_loads` (Task 1) and `test_page_shows_old_build` (Task 4).
2. **A trainee with no entry in the preset map** (a newly owned trainee): the cards area says "No preset for her" and
   the rest of the page works. Pinned by `test_page_without_preset` (Task 4).
3. **Hide names on:** no picture urls at all in the page data. Pinned by `test_page_hides_pictures` (Task 4).
4. **A bad GIF link** (http, a tenor page, HTML, 11 MB): refused with a message, the build still saves without it.
   Pinned by Task 3's tests and `test_save_with_bad_gif_keeps_build` (Task 4).
5. **GameTora unreachable:** pictures stay empty, nothing raises. Pinned by `test_support_picture_offline` (Task 3).

---

### Task 1: The build model

**Files:**
- Modify: `umabot/legacy/builds.py` (`Build`, `_build`)
- Test: `tests/legacy/test_builds.py`

**Interfaces:**
- Produces: `Build(sparks, pin_own=None, pin_guest=None, updated="", purpose="rank", style=None, distance=None,
  surface=None, gif_url=None)`; constants `PURPOSES = ("rank", "sparks", "cm")`, `STYLES`, `DISTANCES`, `SURFACES`;
  `def derive_sparks(style: str | None, distance: str | None, surface: str | None) -> tuple[str, ...]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_derive_sparks_order():
    assert derive_sparks("pace", "mile", "dirt") == ("pace", "mile", "dirt")
    assert derive_sparks(None, "long", None) == ("long",)
    assert derive_sparks(None, None, None) == ()

def test_build_rejects_unknown_purpose_or_style():
    with pytest.raises(ValueError):
        Build(("mile",), purpose="fun")
    with pytest.raises(ValueError):
        Build(("mile",), style="fast")

def test_new_fields_round_trip(tmp_path):
    f = BuildFile(tmp_path / "builds.json")
    f.put("X", Build(("pace", "mile"), purpose="sparks", style="pace", distance="mile", gif_url="https://a/b.gif"))
    b = f.get("X")
    assert (b.purpose, b.style, b.distance, b.surface, b.gif_url) == ("sparks", "pace", "mile", None, "https://a/b.gif")

def test_old_spark_only_build_loads(tmp_path):
    p = tmp_path / "builds.json"
    p.write_text('{"X": {"sparks": ["dirt"], "pin_own": null, "pin_guest": null, "updated": "2026-11-22T21:00:00"}}')
    b = BuildFile(p).get("X")
    assert b.sparks == ("dirt",) and b.purpose == "rank" and b.style is None
```

- [ ] **Step 2:** Run `.venv/Scripts/python -m pytest tests/legacy/test_builds.py -q`. Expected: FAIL (`derive_sparks`
  / new keywords missing).
- [ ] **Step 3:** Implement: new fields with defaults; `__post_init__` also checks purpose/style/distance/surface
  against their tuples (None allowed); `_build` reads the new keys with `.get` and defaults. `derive_sparks` returns
  the set values in style, distance, surface order. `Build`'s existing 1-3 sparks rule stays.
- [ ] **Step 4:** Run the same command. Expected: PASS (all old tests too).
- [ ] **Step 5:** Commit `feat(legacy): builds carry purpose, style, distance, surface and a GIF link`.

### Task 2: Deck presets as data

**Files:**
- Modify: `data/trainee_decks.json` (add `"presets"`; keep `"decks"` as is: `umabot/policy/start.py` reads it)
- Create: `umabot/app/presets.py`
- Test: `tests/app/test_presets.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class Preset: name: str; cards: tuple[int, ...]; friend: int | None`;
  `def preset_for(card: str, path: Path = DECKS) -> Preset | None` (None when the trainee has no deck or the file is
  missing/broken); `def card_names(path: Path = OWNED_SUPPORTS) -> dict[int, str]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_every_preset_has_five_owned_cards():
    owned = card_names()
    data = json.loads(DECKS.read_text(encoding="utf-8"))
    for name, p in data["presets"].items():
        assert len(p["cards"]) == 5 and all(c in owned for c in p["cards"]), name
        assert isinstance(p["friend"], int), name

def test_every_mapped_deck_has_a_preset():
    data = json.loads(DECKS.read_text(encoding="utf-8"))
    assert set(data["decks"].values()) <= set(data["presets"])

def test_preset_for_kitasan():
    p = preset_for("[Gilded Shrine to Glory] Kitasan Black")
    assert p.name == "Long-K" and len(p.cards) == 5

def test_preset_for_unknown_trainee_is_none(tmp_path):
    assert preset_for("[Nobody] Nobody") is None
    assert preset_for("X", tmp_path / "missing.json") is None
```

- [ ] **Step 2:** Run `.venv/Scripts/python -m pytest tests/app/test_presets.py -q`. Expected: FAIL.
- [ ] **Step 3:** Fill `"presets"` from the table in `docs/reference/trainee-runs.md` (lines 19-24): five owned card
  ids per preset, each matched by name to `data/owned_supports.json`, written out in full for Speed-V and Medium-T.
  `friend`: the id of [From the Ground Up] Light Hello, looked up in a read-only copy of master.mdb (the support card
  text table; copy the file first, as `umabot/data/catalog.py` does). Write `presets.py` (missing/broken file → None).
- [ ] **Step 4:** Run the same command. Expected: PASS. Also run `tests/policy` for the start flow: unchanged.
- [ ] **Step 5:** Commit `data: each deck preset's cards (and Friends card) as data`.

### Task 3: Support card and GIF caches

**Files:**
- Create: `umabot/app/media.py`
- Test: `tests/app/test_media.py`

**Interfaces:**
- Produces: `class SupportPictures(directory: Path, fetch=...)` with `url_for(support_id: int) -> str | None`
  (page path `user/supports/s{id}.png`, background download like `PictureCache.url_for`) and `ensure(id) -> bool`;
  `class GifCache(directory: Path, fetch=...)` with `def check_url(url: str) -> str | None` (an error message or
  None), `url_for(url: str) -> str | None` (page path `user/gifs/<sha1 of url>.<ext>`), `ensure(url) -> bool`.
  Constant `GIF_MAX_BYTES = 10_000_000`.

- [ ] **Step 1: Write the failing tests** (a fake `fetch`; no network)

```python
def test_gif_url_checks():
    assert GifCache.check_url("http://x/a.gif") == "the link must start with https://"
    assert "Copy image address" in GifCache.check_url("https://tenor.com/view/funny-123")
    assert GifCache.check_url("https://media.tenor.com/abc/x.gif") is None

def test_gif_cached_by_magic_bytes(tmp_path):
    c = GifCache(tmp_path, fetch=lambda u: b"GIF89a" + b"\0" * 10)
    assert c.ensure("https://media.tenor.com/abc/x.gif") and c.url_for("https://media.tenor.com/abc/x.gif").endswith(".gif")

def test_gif_rejects_html_and_oversize(tmp_path):
    assert not GifCache(tmp_path, fetch=lambda u: b"<html>").ensure("https://a/b.gif")
    assert not GifCache(tmp_path, fetch=lambda u: b"GIF89a" + b"\0" * 10_000_000).ensure("https://a/c.gif")

def test_support_picture_cached(tmp_path):
    c = SupportPictures(tmp_path, fetch=lambda u: b"\x89PNG\r\n\x1a\n" + b"\0" * 10)
    assert c.ensure(30008) and (tmp_path / "s30008.png").exists()

def test_support_picture_offline(tmp_path):
    def down(u): raise OSError("offline")
    c = SupportPictures(tmp_path, fetch=down)
    assert c.ensure(30008) is False and c.url_for(30008) is None
```

- [ ] **Step 2:** Run `.venv/Scripts/python -m pytest tests/app/test_media.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3:** Implement. Support URL: GameTora's support card image path (find the pattern GameTora uses for
  support cards, check that 3 owned ids from `data/owned_supports.json` return PNGs; write the URL in a comment with
  the date checked). GIF magic bytes: `GIF87a`/`GIF89a`, PNG, JPEG `\xff\xd8\xff`, WebP `RIFF....WEBP`. Read at most
  `GIF_MAX_BYTES + 1`. Same `User-Agent` and timeout as `pictures.py`; failed ids/urls not retried this session.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit `feat(app): support card and GIF picture caches`.

### Task 4: The page's data (backend)

**Files:**
- Modify: `umabot/app/builds.py` (`BuildsPage.page`, `BuildsPage.save`), `umabot/app/api.py` (`build_page`,
  `save_build`, wiring the two caches beside `self._pictures`)
- Test: `tests/app/test_builds.py`, `tests/app/test_api.py`

**Interfaces:**
- Consumes: Task 1 `Build`/`derive_sparks`, Task 2 `preset_for`, Task 3 caches.
- Produces: `BuildsPage.page(card, hide=False) -> dict` with, besides today's keys: `"choice": {"purpose", "style",
  "distance", "surface", "gif_url"}` (the saved build's, else prefilled from `data/owned_trainees.json` with purpose
  `rank` and `"prefilled": True`), `"playable": bool` (purpose == rank), `"preset": {"name", "cards": [{"id",
  "name", "picture"}], "friend": {...}} | None`, `"photo": str | None`, `"gif": str | None`.
  `BuildsPage.save(card, purpose, style, distance, surface, gif_url, pin_own, pin_guest) -> dict` (`{"ok", "error",
  "gif_error"}`). `Api.save_build(trainee, purpose, style=None, distance=None, surface=None, gif_url=None,
  pin_own=None, pin_guest=None)`.

- [ ] **Step 1: Write the failing tests** (in the existing `page` fixture's style)

```python
def test_page_prefills_from_owned_trainee(page): ...      # no build: choice == her style/distance/surface, prefilled True
def test_save_derives_sparks(page): ...                    # save(style="pace", distance="mile") -> stored sparks ("pace","mile")
def test_save_needs_one_of_style_distance_surface(page): ...  # all None -> ok False, nothing written
def test_sparks_build_not_playable_but_picks(page): ...    # purpose "sparks": playable False, rows still ranked
def test_page_shows_old_build(page): ...                   # spark-only build -> choice style/distance None, build.sparks shown
def test_page_without_preset(page): ...                    # trainee missing from the map -> preset None, no error
def test_page_hides_pictures(page): ...                    # hide=True -> photo, gif, every card picture None
def test_save_with_bad_gif_keeps_build(page): ...          # gif_url "http://x" -> ok True, gif_error set, gif_url not stored
```

Each test asserts exactly what its comment states.

- [ ] **Step 2:** Run `.venv/Scripts/python -m pytest tests/app/test_builds.py tests/app/test_api.py -q`. Expected:
  the new tests FAIL.
- [ ] **Step 3:** Implement. Old `save(card, sparks, ...)` callers in app.js are replaced in Task 5; `candidates`
  keeps taking sparks (the page derives them from the row before asking).
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit `feat(app): the build card's data (purpose, style, distance, preset cards, GIF)`.

### Task 5: The page (front end) and docs

**Files:**
- Modify: `umabot/app/web/app.js` (the "Set up build" section from line ~814), `umabot/app/web/app.css`,
  `umabot/app/web/index.html` (`#buildsPage` only if the markup needs it)
- Modify: `docs/runbooks/careers.md` (one paragraph on builds), `Home.md` (link the design)

**Interfaces:**
- Consumes: Task 4's `build_page` / `build_candidates` / `save_build` / `clear_build`.

- [ ] **Step 1:** Lay the page out as the spec's sketch: title + trainee picker top left, photo top right; a row with
  Style, Distance, Surface (small) and For (Rank / Sparks / Champions Meeting, segmented); the not-playable note
  under the row for Sparks/CM; bottom left the preset name and six card tiles (five + Friends, empty tile when no
  picture); bottom right the GIF with a "Paste GIF link" field (shows `gif_error`); Save / Clear; the legacy list
  below in a collapsed `<details>` ("Legacies this build picks"). App style tokens only (app.css `:root`).
- [ ] **Step 2:** Start the app (`.venv/Scripts/python -m umabot app`); if the page looks unstyled, clear the
  WebView cache (`umabot.app.window.clear_http_cache`) and restart. Check by eye: pick Kitasan Black, set Pace/Mile,
  For Sparks (note shows), paste a GIF link, Save, reopen: values kept; Clear; toggle Hide names: initials, no
  pictures.
- [ ] **Step 3:** Run `.venv/Scripts/python -m pytest tests/app -q`. Expected: PASS.
- [ ] **Step 4:** Commit `feat(app): Set up build as a build card (owner's sketch)`.
- [ ] **Step 5:** Take a screenshot of the page with a saved build for the owner (the controller sends it).
