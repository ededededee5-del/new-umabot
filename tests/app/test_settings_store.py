import json

from umabot.app.settings_store import AppSettings, SettingsStore


def test_defaults():
    s = AppSettings()
    assert (s.theme, s.accent, s.background, s.dim, s.blur, s.glass) == ("Midnight", "#4ade80", "none", 45, 2, True)
    assert s.density == "comfortable" and s.hide_names is False and s.sound_on_stop is True
    assert s.keep_over_side_panel is False and s.icon is None and s.active_profile == "maruzensky-mile"


def test_round_trip(tmp_path):
    store = SettingsStore(tmp_path / "app_settings.json")
    store.save(AppSettings(theme="Navy", accent="#60a5fa", dim=30))
    s = store.load()
    assert (s.theme, s.accent, s.dim) == ("Navy", "#60a5fa", 30)


def test_values_clamped():
    s = AppSettings.from_dict({"dim": 200, "blur": -3, "theme": "Pink", "accent": "red",
                               "background": "video", "density": "huge"})
    assert (s.dim, s.blur, s.theme, s.accent, s.background, s.density) == (85, 0, "Midnight", "#4ade80", "none",
                                                                          "comfortable")


def test_unknown_keys_dropped():
    s = AppSettings.from_dict({"theme": "Forest", "evil": "x"})
    assert s.theme == "Forest" and "evil" not in s.to_dict()


def test_corrupt_file_gives_defaults(tmp_path):
    p = tmp_path / "app_settings.json"
    p.write_text("{not json", encoding="utf-8")
    assert SettingsStore(p).load() == AppSettings()


def test_update_saves(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.update({"glass": False, "background_file": "abc.png"})
    raw = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert raw["glass"] is False and raw["background_file"] == "abc.png"


def test_concurrent_updates_keep_both_changes(tmp_path):
    import threading

    store = SettingsStore(tmp_path / "app.json")
    errors = []

    def dims():
        try:
            for i in range(40):
                store.update({"dim": i})
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    def hide():
        try:
            for _ in range(40):
                store.update({"hide_names": True})
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=dims), threading.Thread(target=hide)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert errors == []
    s = store.load()
    assert s.dim == 39 and s.hide_names is True
