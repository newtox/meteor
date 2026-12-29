from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QGridLayout, QLabel, QToolButton, QVBoxLayout

from ..i18n import tr
from ..kde_shortcuts import ShortcutError, key_label, to_key, to_text
from .icons import icon
from .key_field import KeyField, blocks_typing


class HotkeyDialog(QDialog):
    """Sets the global hotkeys of a sound or of the general actions. Changes apply right away."""

    def __init__(self, window, title, rows):
        """
        Args:
            window: The main window, which stores the hotkeys.
            title: The window title.
            rows: The ID and label of each hotkey.
        """
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        self.fields = {}
        for row, (sid, label) in enumerate(rows):
            text = QLabel(label)
            text.setTextFormat(Qt.PlainText)
            text.setWordWrap(True)
            field = KeyField()
            field.setMinimumWidth(190)
            field.recorded.connect(lambda key, s=sid: self._set_key(s, to_text(key)))
            field.recording.connect(lambda on, s=sid: self._recording(s, on))
            clear = QToolButton()
            clear.setIcon(icon("delete"))
            clear.setToolTip(tr("Remove hotkey"))
            clear.clicked.connect(lambda _checked=False, s=sid: self._set_key(s, ""))
            grid.addWidget(text, row, 0)
            grid.addWidget(field, row, 1)
            grid.addWidget(clear, row, 2)
            self.fields[sid] = field
        layout.addLayout(grid)
        self.hint = QLabel()
        self.hint.setObjectName("muted")
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText(tr("Close"))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh()

    def _refresh(self, message=""):
        self.hint.setText(message or tr("Click a key and press the new combination. "
                                        "Hotkeys also work while a game or another window has the focus."))
        for sid, field in self.fields.items():
            field.set_keys(key_label(self.window_.hotkey(sid)))

    def _recording(self, sid, on):
        """While keys are recorded, a pressed hotkey must not play its sound. KDE keeps its keys from us,
        so pressing one only shows what it's used for.
        """
        self.window_.hotkey_recorder = (lambda pressed: self._already_used(sid, pressed)) if on else None
        self._refresh()

    def _already_used(self, sid, pressed):
        self.fields[sid].stop()
        if pressed != sid:
            self._refresh(tr("{key} is already used by: {name}", key=key_label(self.window_.hotkey(pressed)),
                             name=self.window_.hotkey_name(pressed)))

    def _set_key(self, sid, text):
        message = ""
        if text and blocks_typing(to_key(text)):
            message = tr("This key is needed for typing. Please combine it with Ctrl, Alt or Meta, "
                         "or use a function key or the number pad.")
        else:
            try:
                user = self.window_.shortcuts.conflict(sid, text) if text else None
            except ShortcutError as e:
                user, message = None, str(e)
            if user:
                message = tr("{key} is already used by: {name}", key=key_label(text), name=user)
            elif not message:
                self.window_.set_hotkey(sid, text)
        self._refresh(message)
