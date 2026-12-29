import json
import zipfile

import pytest

from meteor import backup, desktop_entry, legacy


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(legacy, "CONFIG_HOME", tmp_path)
    monkeypatch.setattr(legacy, "CONFIG_DIR", tmp_path / "meteor")
    monkeypatch.setattr(legacy, "CONFIG_FILE", tmp_path / "meteor" / "config.json")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def old_config(home, app_id):
    (home / app_id / "icons").mkdir(parents=True)
    (home / app_id / "config.json").write_text(json.dumps({"from": app_id}))
    (home / app_id / "icons" / "a.png").write_bytes(b"png")


def test_newest_old_config_is_copied_once(home):
    assert not legacy.take_over_config()
    old_config(home, "klangpad")
    old_config(home, "soundpad_linux")
    old_config(home, "tuxpad")
    assert legacy.take_over_config()
    assert json.loads((home / "meteor" / "config.json").read_text()) == {"from": "tuxpad"}
    assert (home / "meteor" / "icons" / "a.png").is_file()
    assert (home / "tuxpad" / "config.json").is_file()
    (home / "meteor" / "config.json").write_text("{}")
    assert not legacy.take_over_config()
    assert (home / "meteor" / "config.json").read_text() == "{}"


@pytest.mark.parametrize(("old", "new"), [("violet", "orange"), ("green", "green")])
def test_only_the_old_default_accent_changes(home, old, new):
    (home / "tuxpad").mkdir()
    (home / "tuxpad" / "config.json").write_text(json.dumps({"settings": {"accent": old}}))
    assert legacy.take_over_config()
    assert json.loads((home / "meteor" / "config.json").read_text()) == {"settings": {"accent": new}}


@pytest.mark.parametrize("app_id", ["tuxpad", "soundpad_linux"])
def test_autostart_is_taken_over(home, app_id):
    legacy.take_over_autostart()
    assert not desktop_entry.autostart_enabled()
    (home / "autostart").mkdir()
    (home / "autostart" / f"{app_id}.desktop").write_text("[Desktop Entry]\n")
    legacy.take_over_autostart()
    assert [path.name for path in (home / "autostart").iterdir()] == ["meteor.desktop"]


@pytest.mark.parametrize("app_id", ["tuxpad", "soundpad_linux"])
def test_menu_entry_of_an_appimage_is_replaced(home, app_id):
    icon = home / "icon.png"
    icon.write_bytes(b"png")
    old = home / "share" / "applications" / f"{app_id}.desktop"
    old.parent.mkdir(parents=True)
    old.write_text("[Desktop Entry]\nExec=/usr/bin/soundpad_linux\n")
    legacy.take_over_menu_entry("/opt/Meteor.AppImage", icon)
    assert old.exists() and not desktop_entry.entry_path().exists()
    old.write_text("[Desktop Entry]\nX-AppImage-Version=0.9.0\n")
    legacy.take_over_menu_entry("/opt/Meteor.AppImage", icon)
    assert not old.exists() and desktop_entry.is_installed("/opt/Meteor.AppImage")


@pytest.mark.parametrize("name", ["soundpad_linux_backup.json", "tuxpad_backup.json"])
def test_backup_from_before_the_rename(tmp_path, name):
    path = tmp_path / "old.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(name, json.dumps({"sounds": [{"title": "Bruh", "path": "/a.mp3"}]}))
    assert backup.read_backup(path)["sounds"][0]["title"] == "Bruh"
