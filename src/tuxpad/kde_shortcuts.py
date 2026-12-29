import os
from collections import deque

from PySide6.QtCore import QKeyCombination, QObject, QSocketNotifier, Signal
from PySide6.QtGui import QKeySequence

from .constants import APP_ID, APP_NAME
from .i18n import tr
from .legacy import OLD_IDS

try:
    from jeepney import DBusAddress, DBusErrorResponse, MatchRule, message_bus, new_method_call
    from jeepney.io.blocking import Proxy, open_dbus_connection
except ImportError:
    open_dbus_connection = None

SERVICE = "org.kde.kglobalaccel"
PATH = "/kglobalaccel"
INTERFACE = "org.kde.KGlobalAccel"

SET_PRESENT = 2
NO_AUTOLOADING = 4


class ShortcutError(Exception):
    pass


def to_key(text):
    """The number Qt and KDE use for a stored key combination like "Ctrl+F5". None if it's empty or invalid."""
    sequence = QKeySequence.fromString(text or "", QKeySequence.PortableText)
    return sequence[0].toCombined() if sequence.count() == 1 else None


def to_text(key):
    """The key combination in the form it's stored in, see to_key()."""
    return QKeySequence(QKeyCombination.fromCombined(key)).toString(QKeySequence.PortableText) if key else ""


def key_label(text):
    """The stored key combination as shown in the window."""
    key = to_key(text)
    if key is None:
        return ""
    label = QKeySequence(QKeyCombination.fromCombined(key)).toString(QKeySequence.NativeText)
    # Qt's own translations aren't part of the AppImage.
    return label.replace("Ctrl+", tr("Ctrl") + "+").replace("Shift+", tr("Shift") + "+")


class KdeShortcuts(QObject):
    """Global hotkeys through KDE's own shortcut service. available is False on other desktops."""

    pressed = Signal(str)
    changed = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active = {}
        self.taken = {}
        self.conn = None
        self.notifier = None
        self.signals = deque()
        if open_dbus_connection is None or "KDE" not in os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":"):
            return
        try:
            self._connect()
        except (OSError, ShortcutError, DBusErrorResponse):
            self.close()

    @property
    def available(self):
        return self.conn is not None

    def _connect(self):
        self.conn = open_dbus_connection(bus="SESSION")
        bus = Proxy(message_bus, self.conn, timeout=3)
        if not bus.NameHasOwner(SERVICE)[0]:
            raise ShortcutError("KDE's shortcut service isn't running")
        for interface, member in (("org.kde.kglobalaccel.Component", "globalShortcutPressed"),
                                  (INTERFACE, "yourShortcutsChanged")):
            rule = MatchRule(type="signal", sender=SERVICE, interface=interface, member=member)
            bus.AddMatch(rule)
            # The signals carry the service's unique name as sender, which the filter doesn't know.
            self.conn.filter(MatchRule(type="signal", interface=interface, member=member), queue=self.signals)
        # Hotkeys left over from sounds that were removed while KDE wasn't reachable, or from the old name.
        for component in (APP_ID, OLD_IDS[0]):
            for action in self._call("allActionsForComponent", "as", [component, "", "", ""]):
                self._call("unregister", "ss", component, action[1])
        self.notifier = QSocketNotifier(self.conn.sock.fileno(), QSocketNotifier.Read, self)
        self.notifier.activated.connect(self._receive)

    def _call(self, method, signature, *args):
        """Calls the service and returns the first value of its answer."""
        message = new_method_call(DBusAddress(PATH, SERVICE, INTERFACE), method, signature, args)
        try:
            reply = self.conn.send_and_get_reply(message, timeout=3)
        except (OSError, TimeoutError) as e:
            raise ShortcutError(str(e) or e.__class__.__name__) from e
        if reply.header.message_type.name == "error":
            raise ShortcutError(str(reply.body[0]) if reply.body else method)
        return reply.body[0] if reply.body else None

    def _receive(self):
        """Reads what arrived on the connection and reports pressed and changed hotkeys."""
        try:
            while True:
                self.conn.recv_messages(timeout=0)
        except TimeoutError:
            pass
        except (OSError, EOFError):
            self.close()
            return
        self._deliver()

    def _deliver(self):
        while self.signals:
            message = self.signals.popleft()
            if len(message.body) == 3:
                component, sid, _timestamp = message.body
                if component == APP_ID and sid in self.active:
                    self.pressed.emit(sid)
                continue
            action, keys = message.body
            key = next((sequence[0][0] for sequence in keys if sequence[0]), 0)
            if action[0] == APP_ID and action[1] in self.active and to_text(key) != self.active[action[1]][1]:
                self.active[action[1]] = (self.active[action[1]][0], to_text(key))
                self.changed.emit(action[1], to_text(key))

    def conflict(self, sid, text):
        """Who already uses the key, as "action (program)". None if it's free or used by this hotkey."""
        for unique, name, component, component_name, *_rest in self._call(
                "globalShortcutsByKey", "(ai)(i)", ([to_key(text), 0, 0, 0],), (0,)):
            if (component, unique) != (APP_ID, sid):
                return f"{name} ({component_name})"
        return None

    def sync(self, wanted):
        """Registers exactly these hotkeys. Ones that another program uses by now are skipped and kept in taken.

        Args:
            wanted: The name and key of each hotkey by its ID, e.g. {"play-12": ("Bruh", "Ctrl+F5")}.
        """
        if not self.available:
            return
        wanted = {sid: value for sid, value in wanted.items() if to_key(value[1]) is not None}
        self.taken = {}
        try:
            for sid in self.active.keys() - wanted.keys():
                self._call("unregister", "ss", APP_ID, sid)
                del self.active[sid]
            for sid, (name, text) in wanted.items():
                if self.active.get(sid) == (name, text):
                    continue
                user = self.conflict(sid, text)
                if user:
                    self.taken[sid] = user
                    continue
                action = [APP_ID, sid, APP_NAME, name]
                self._call("doRegister", "as", action)
                self.active[sid] = (name, text)
                self._call("setShortcutKeys", "asa(ai)u", action, [([to_key(text), 0, 0, 0],)],
                           SET_PRESENT | NO_AUTOLOADING)
        except ShortcutError:
            self.close()
            return
        self._deliver()

    def close(self):
        """Releases the hotkeys, so other programs get the keys while TuxPad isn't running."""
        if self.notifier is not None:
            self.notifier.setEnabled(False)
            self.notifier = None
        if self.conn is None:
            return
        conn = self.conn
        try:
            for sid, (name, _text) in self.active.items():
                self._call("setInactive", "as", [APP_ID, sid, APP_NAME, name])
        except ShortcutError:
            pass
        self.conn = None
        conn.close()
