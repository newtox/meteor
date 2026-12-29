import json
import os
import shutil
import socket
import tempfile
import time

from . import __version__, desktop_entry
from .accents import DEFAULT_ACCENT
from .config import CONFIG_DIR, CONFIG_FILE, CONFIG_HOME

# The names Meteor had before, newest first.
OLD_IDS = ("tuxpad", "soundpad_linux", "klangpad")


def _ask_to_quit(app_id):
    """Asks a running old version to make way, like an update does. Returns whether one was running."""
    path = os.path.join(tempfile.gettempdir(), f"{app_id}-{os.getuid()}")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(1)
            sock.connect(path)
            sock.sendall(json.dumps({"cmd": "show", "version": __version__}).encode() + b"\n")
    except OSError:
        return False
    return True


def stop_old_version(seconds=5):
    """Quits the program under its old name, because both would use the same virtual microphone."""
    deadline = time.monotonic() + seconds
    while any([_ask_to_quit(app_id) for app_id in OLD_IDS]) and time.monotonic() < deadline:
        time.sleep(0.25)


def take_over_config():
    """Copies the settings, sounds and icons from an old name on the first start.
    The old folder stays as it is. Returns whether there was something to copy.
    """
    if CONFIG_FILE.exists():
        return False
    for app_id in OLD_IDS:
        folder = CONFIG_HOME / app_id
        if (folder / CONFIG_FILE.name).is_file():
            shutil.copytree(folder, CONFIG_DIR, dirs_exist_ok=True)
            _use_new_accent()
            return True
    return False


def _use_new_accent():
    """Violet was the default while it was the color of the icon. Now the icon and the default are orange."""
    try:
        data = json.loads(CONFIG_FILE.read_text("utf-8"))
        if data["settings"]["accent"] == "violet":
            data["settings"]["accent"] = DEFAULT_ACCENT
            CONFIG_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
    except (OSError, ValueError, KeyError, TypeError):
        pass


def take_over_autostart():
    """Replaces the autostart entry from an old name."""
    for app_id in OLD_IDS:
        old = desktop_entry.autostart_path().with_name(f"{app_id}.desktop")
        if old.is_file():
            desktop_entry.enable_autostart()
            old.unlink()


def take_over_menu_entry(appimage, icon_source):
    """Replaces the menu entry an AppImage created under an old name."""
    for app_id in OLD_IDS:
        old = desktop_entry.entry_path().with_name(f"{app_id}.desktop")
        if old.is_file() and "X-AppImage-Version=" in old.read_text("utf-8"):
            desktop_entry.install(appimage, icon_source)
            old.unlink()
            desktop_entry.icon_path().with_name(f"{app_id}.png").unlink(missing_ok=True)
