from umabot.app.window import MIN_H, MIN_W, resize_rect, sane_geometry, side_panel_rect
from umabot.platform.geometry import Rect


def test_side_panel_rect_fullscreen():
    assert side_panel_rect(Rect(0, 0, 1920, 1080)) == Rect(1000, 0, 920, 1080)


def test_side_panel_rect_windowed():
    # reference x 1000 in a 1291 px wide client = 672 px from its left edge
    assert side_panel_rect(Rect(250, 137, 1291, 726)) == Rect(250 + 672, 137, 1291 - 672, 726)


def test_side_panel_never_covers_the_game_view():
    r = side_panel_rect(Rect(0, 0, 1920, 1080))
    assert r.left >= 960  # the bot clicks at reference x 150-960


def test_side_panel_rect_in_logical_pixels_on_a_scaled_display():
    # 125 % scaling: pywebview multiplies move/resize by 1.25, so hand it logical pixels
    assert side_panel_rect(Rect(0, 0, 1920, 1080), scale=1.25) == Rect(800, 0, 736, 864)


SCREEN = Rect(0, 0, 1920, 1080)


def test_geometry_of_a_minimised_window_is_rejected():
    assert sane_geometry({"x": -32000, "y": -32000, "w": 160, "h": 28}, SCREEN) is None


def test_geometry_pulled_back_onto_the_screen():
    assert sane_geometry({"x": 3000, "y": 50, "w": 1200, "h": 760}, SCREEN) == {"x": 720, "y": 50, "w": 1200, "h": 760}


def test_geometry_kept_when_fine():
    g = {"x": 78, "y": 78, "w": 1168, "h": 682}
    assert sane_geometry(g, SCREEN) == g


def test_geometry_grows_to_min_size_and_fits_screen():
    assert sane_geometry({"x": 0, "y": 0, "w": 100, "h": 100}, SCREEN) == {"x": 0, "y": 0, "w": MIN_W, "h": MIN_H}
    assert sane_geometry({"x": 0, "y": 0, "w": 5000, "h": 3000}, SCREEN) == {"x": 0, "y": 0, "w": 1920, "h": 1080}


def test_opacity_alpha_clamps_and_scales():
    from umabot.app.window import opacity_alpha

    assert opacity_alpha(40) == 102
    assert opacity_alpha(100) == 255
    assert opacity_alpha(10) == 102
    assert opacity_alpha(150) == 255


def test_run_key_command_quotes_paths_with_spaces():
    from pathlib import Path

    from umabot.app.window import run_key_command

    cmd = run_key_command(r"C:\Program Files\New umabot\.venv\Scripts\pythonw.exe", Path(r"C:\Program Files\New umabot"))
    assert cmd == r'"C:\Program Files\New umabot\.venv\Scripts\pythonw.exe" -m umabot app'


def test_clear_http_cache_removes_only_the_page_caches(tmp_path):
    from umabot.app.window import clear_http_cache

    prof = tmp_path / "EBWebView" / "Default"
    for d in ("Cache/Cache_Data", "Code Cache/js", "Local Storage/leveldb"):
        (prof / d).mkdir(parents=True)
        (prof / d / "f").write_text("x")
    removed = clear_http_cache(tmp_path)
    assert sorted(p.name for p in removed) == ["Cache", "Code Cache"]
    assert (prof / "Local Storage" / "leveldb" / "f").exists()
    assert not (prof / "Cache").exists() and not (prof / "Code Cache").exists()
    assert clear_http_cache(tmp_path / "missing") == []


# --- dragging an edge of the frameless window (owner 2026-11-18: "always locked at a certain size") --------------------

START = Rect(100, 100, 1000, 700)


def test_dragging_the_right_edge_widens_only():
    assert resize_rect("e", START, 50, 30, 400, 300) == Rect(100, 100, 1050, 700)


def test_dragging_the_left_edge_moves_the_left_side():
    assert resize_rect("w", START, -40, 0, 400, 300) == Rect(60, 100, 1040, 700)


def test_dragging_a_corner_changes_both_sides():
    assert resize_rect("nw", START, 20, 10, 400, 300) == Rect(120, 110, 980, 690)
    assert resize_rect("se", START, -100, -50, 400, 300) == Rect(100, 100, 900, 650)


def test_a_drag_stops_at_the_minimum_size_without_moving_the_far_side():
    assert resize_rect("w", START, 900, 0, 400, 300) == Rect(700, 100, 400, 700)  # right side stays at 1100
    assert resize_rect("s", START, 0, -900, 400, 300) == Rect(100, 100, 1000, 300)


def test_an_unknown_edge_changes_nothing():
    assert resize_rect("middle", START, 50, 50, 400, 300) == START


def test_the_window_can_shrink_to_the_game_side_panel():
    # a windowed game (1291 px client) leaves a 619 px side panel; the old 880 px minimum could not fit it
    panel = side_panel_rect(Rect(250, 137, 1291, 726))
    assert MIN_W <= panel.width and MIN_H <= panel.height
