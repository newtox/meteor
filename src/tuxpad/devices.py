import re

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

CHANGE = re.compile(r"'(new|remove)' on (sink|source) #")


class DeviceWatcher(QObject):
    """Tells when an audio device appears or disappears, e.g. because TuxMeeter was started."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pending = QTimer(self)
        self.pending.setSingleShot(True)
        self.pending.setInterval(400)
        self.pending.timeout.connect(self.changed)
        self.retry = QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.setInterval(3000)
        self.retry.timeout.connect(self._restart)
        self.process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        # pactl translates its events.
        env.insert("LC_ALL", "C")
        self.process.setProcessEnvironment(env)
        self.process.readyReadStandardOutput.connect(self._read)
        self.process.finished.connect(lambda *_: self.retry.start())

    def start(self):
        self.process.start("pactl", ["subscribe"])

    def _restart(self):
        """Follows the audio server again after it was restarted. All devices are new then."""
        self.start()
        self.pending.start()

    def _read(self):
        while self.process.canReadLine():
            if CHANGE.search(bytes(self.process.readLine()).decode(errors="replace")):
                self.pending.start()

    def stop(self):
        self.pending.stop()
        self.process.finished.disconnect()
        self.retry.stop()
        self.process.kill()
        self.process.waitForFinished(1000)
