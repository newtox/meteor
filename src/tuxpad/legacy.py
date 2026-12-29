import json
import os
import shutil
import socket
import tempfile
import time

from . import __version__, desktop_entry
from .config import CONFIG_DIR, CONFIG_FILE, CONFIG_HOME

# The names TuxPad had before, newest first.
OLD_IDS = ("soundpad_linux", "klangpad")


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
    while _ask_to_quit(OLD_IDS[0]) and time.monotonic() < deadline:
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
            return True
    return False


def take_over_menu_entry(appimage, icon_source):
    """Replaces the menu entry an AppImage created under the old name."""
    old = desktop_entry.entry_path().with_name(f"{OLD_IDS[0]}.desktop")
    try:
        if "X-AppImage-Version=" not in old.read_text("utf-8"):
            return
    except OSError:
        return
    desktop_entry.install(appimage, icon_source)
    old.unlink(missing_ok=True)
    desktop_entry.icon_path().with_name(f"{OLD_IDS[0]}.png").unlink(missing_ok=True)
