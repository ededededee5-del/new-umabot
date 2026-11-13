from umabot.platform.geometry import REF_H, REF_W, Rect, aspect_mismatch, ref_to_screen, screen_to_ref


def test_fullscreen_identity():
    client = Rect(0, 0, 1920, 1080)
    assert ref_to_screen((960, 540), client) == (960, 540)


def test_windowed_offset_and_scale():
    client = Rect(242, 141, 1307, 735)
    assert ref_to_screen((0, 0), client) == (242, 141)
    assert ref_to_screen((REF_W, REF_H), client) == (242 + 1307, 141 + 735)
    back = screen_to_ref(ref_to_screen((800, 600), client), client)
    assert abs(back[0] - 800) <= 2 and abs(back[1] - 600) <= 2


def test_non_16_9_client_maps_inside_client():
    client = Rect(0, 0, 1307, 765)
    for corner in [(0, 0), (REF_W, 0), (0, REF_H), (REF_W, REF_H)]:
        x, y = ref_to_screen(corner, client)
        assert client.left <= x <= client.left + client.width
        assert client.top <= y <= client.top + client.height
    assert aspect_mismatch(client) > 0.03


def test_16_9_has_no_mismatch():
    assert aspect_mismatch(Rect(0, 0, 1920, 1080)) < 0.001
