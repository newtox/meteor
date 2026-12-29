import json
import subprocess

import pytest

from soundpad_linux.audio import AudioRouter
from soundpad_linux.constants import DEFAULT_SINK, MIX_SINK
from soundpad_linux.devices import CHANGE


class FakePactl:
    """Loads and unloads modules like pactl. A freed index is given to the next module."""

    def __init__(self):
        self.modules = {}
        self.sources = {"mic": 5}

    def __call__(self, *args):
        out = ""
        if args[0] == "load-module":
            out = str(next(i for i in range(1, 99) if str(i) not in self.modules))
            self.modules[out] = " ".join(args[2:])
        elif args[0] == "unload-module":
            self.modules.pop(args[1])
        elif args[:2] == ("list", "modules"):
            out = "\n".join(f"{index}\tmodule\t{text}" for index, text in self.modules.items())
        elif args[:3] == ("-f", "json", "list"):
            names = self.sources if args[3] == "sources" else {"speakers": 9}
            out = json.dumps([{"name": name, "index": index, "description": name} for name, index in names.items()])
        return subprocess.CompletedProcess(args, 0, out, "")


@pytest.fixture
def router(monkeypatch):
    router = AudioRouter()
    router.pactl = FakePactl()
    monkeypatch.setattr(AudioRouter, "available", staticmethod(lambda: True))
    router.list_devices("sources")
    router.list_devices("sinks")
    assert router.setup()
    return router


def test_reused_index_of_another_program_is_left_alone(router):
    assert router.set_mic("mic")
    loop = router.modules["loop"]
    router.pactl.modules[loop] = "sink_name=tuxmeeter_v1"
    assert router.set_mic("mic")
    assert router.pactl.modules[loop] == "sink_name=tuxmeeter_v1"
    router.teardown()
    assert list(router.pactl.modules.values()) == ["sink_name=tuxmeeter_v1"]


def test_missing_microphone_is_not_replaced_by_the_default(router):
    assert not router.set_mic("tuxmeeter_b1")
    assert router.error and "loop" not in router.modules
    router.pactl.sources["tuxmeeter_b1"] = 7
    router.list_devices("sources")
    assert router.set_mic("tuxmeeter_b1")


def test_missing_devices(router):
    assert router.is_missing("sinks", "tuxmeeter_v1")
    assert not router.is_missing("sinks", "speakers")
    assert not router.is_missing("sinks", DEFAULT_SINK)
    router.present["sinks"] = {}
    assert not router.is_missing("sinks", MIX_SINK)


@pytest.mark.parametrize("line, wanted", [
    ("Event 'new' on sink #70", True), ("Event 'remove' on source #60", True),
    ("Event 'new' on sink-input #71", False), ("Event 'change' on sink #70", False),
    ("Event 'new' on client #90", False),
])
def test_only_devices_count_as_changes(line, wanted):
    assert bool(CHANGE.search(line)) is wanted
