import json

import pytest
from PySide6.QtCore import QElapsedTimer, QEvent
from PySide6.QtNetwork import QLocalSocket
from PySide6.QtWidgets import QApplication

from soundpad_linux import ipc


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def exchange(app, monkeypatch, name, lines, status=None):
    """Sends the lines to a command server and returns what it received and answered."""
    monkeypatch.setattr(ipc, "SERVER_NAME", name)
    server = ipc.CommandServer()
    server.status = status
    received = []
    server.received.connect(lambda cmd: received.append(cmd))
    sock = QLocalSocket()
    sock.connectToServer(name)
    assert sock.waitForConnected(1000)
    sock.write(lines)
    timer = QElapsedTimer()
    timer.start()
    while timer.elapsed() < 1000 and not (received and (status is None or sock.canReadLine())):
        app.processEvents()
    answer = bytes(sock.readAll())
    # The server's end of the connection has to be gone before the server is.
    sock.disconnectFromServer()
    for _ in range(20):
        app.processEvents()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    server.close()
    return received, answer


def test_status_is_answered_and_not_passed_on(app, monkeypatch, tmp_path):
    received, answer = exchange(
        app, monkeypatch, str(tmp_path / "a"), b'{"cmd": "status", "sounds": true}\n{"cmd": "stop"}\n',
        lambda cmd: {"playing": [3], "asked": cmd["sounds"]})
    assert received == [{"cmd": "stop"}]
    assert json.loads(answer) == {"playing": [3], "asked": True}


def test_commands_get_no_answer(app, monkeypatch, tmp_path):
    received, answer = exchange(app, monkeypatch, str(tmp_path / "b"), b'nonsense\n[1]\n{"cmd": "random"}\n')
    assert received == [{"cmd": "random"}] and answer == b""
