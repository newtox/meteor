import json
import zipfile

import pytest

from tuxpad import backup, desktop_entry, legacy


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(legacy, "CONFIG_HOME", tmp_path)
    monkeypatch.setattr(legacy, "CONFIG_DIR", tmp_path / "tuxpad")
    monkeypatch.setattr(legacy, "CONFIG_FILE", tmp_path / "tuxpad" / "config.json")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    return tmp_path


def old_config(home, app_id):
    (home / app_id / "icons").mkdir(parents=True)
    (home / app_id / "config.json").write_text(json.dumps({"from": app_id}))
    (home / app_id / "icons" / "a.png").write_bytes(b"png")


def test_newest_old_config_is_copied_once(home):
    assert not legacy.take_over_config()
    old_config(home, "klangpad")
    old_config(home, "soundpad_linux")
    assert legacy.take_over_config()
    assert json.loads((home / "tuxpad" / "config.json").read_text()) == {"from": "soundpad_linux"}
    assert (home / "tuxpad" / "icons" / "a.png").is_file()
    assert (home / "soundpad_linux" / "config.json").is_file()
    (home / "tuxpad" / "config.json").write_text("{}")
    assert not legacy.take_over_config()
    assert (home / "tuxpad" / "config.json").read_text() == "{}"


def test_menu_entry_of_an_appimage_is_replaced(home):
    icon = home / "icon.png"
    icon.write_bytes(b"png")
    old = home / "share" / "applications" / "soundpad_linux.desktop"
    old.parent.mkdir(parents=True)
    old.write_text("[Desktop Entry]\nExec=/usr/bin/soundpad_linux\n")
    legacy.take_over_menu_entry("/opt/TuxPad.AppImage", icon)
    assert old.exists() and not desktop_entry.entry_path().exists()
    old.write_text("[Desktop Entry]\nX-AppImage-Version=0.9.0\n")
    legacy.take_over_menu_entry("/opt/TuxPad.AppImage", icon)
    assert not old.exists() and desktop_entry.is_installed("/opt/TuxPad.AppImage")


def test_backup_from_before_the_rename(tmp_path):
    path = tmp_path / "old.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("soundpad_linux_backup.json", json.dumps({"sounds": [{"title": "Bruh", "path": "/a.mp3"}]}))
    assert backup.read_backup(path)["sounds"][0]["title"] == "Bruh"
