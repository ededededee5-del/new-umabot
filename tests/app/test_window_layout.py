from umabot.app.window import side_panel_rect
from umabot.platform.geometry import Rect


def test_side_panel_rect_fullscreen():
    assert side_panel_rect(Rect(0, 0, 1920, 1080)) == Rect(1000, 0, 920, 1080)


def test_side_panel_rect_windowed():
    # reference x 1000 in a 1291 px wide client = 672 px from its left edge
    assert side_panel_rect(Rect(250, 137, 1291, 726)) == Rect(250 + 672, 137, 1291 - 672, 726)


def test_side_panel_never_covers_the_game_view():
    r = side_panel_rect(Rect(0, 0, 1920, 1080))
    assert r.left >= 960  # the bot clicks at reference x 150-960
