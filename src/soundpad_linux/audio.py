import json
import shutil
import subprocess

from .constants import MIX_SINK, MIX_SINK_LABEL, VIRTUAL_MIC, VIRTUAL_MIC_LABEL
from .i18n import tr


class AudioRouter:
    def __init__(self):
        self.modules = {}
        self.present = {"sinks": {}, "sources": {}}
        self.ready = False
        self.error = ""

    @staticmethod
    def pactl(*args):
        """Runs pactl and returns the result. Errors starting it are returned as a failed result instead of raised."""
        try:
            return subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as e:
            return subprocess.CompletedProcess(args, 1, "", str(e))

    @staticmethod
    def available():
        return shutil.which("pactl") is not None

    def _own_modules(self):
        """The indexes of all loaded modules that belong to Soundpad_Linux."""
        r = self.pactl("list", "modules", "short")
        rows = [line.split("\t") for line in r.stdout.splitlines()]
        return [row[0] for row in rows if len(row) >= 3 and (MIX_SINK in row[2] or VIRTUAL_MIC in row[2])]

    def cleanup_stale(self):
        """Removes our modules left over from a crash or a previous run."""
        for index in self._own_modules():
            self.pactl("unload-module", index)

    def _unload(self, role):
        """Unloads the module with this role, if it's still there."""
        index = self.modules.pop(role, None)
        # The loop ends by itself when its microphone disappears, and PipeWire gives its index to the
        # next module, which may belong to another program.
        if index and index in self._own_modules():
            self.pactl("unload-module", index)

    def _load(self, role, *args):
        """Loads a PulseAudio module and remembers its index under the role, to unload it later.

        Raises:
            RuntimeError: If it can't be loaded.
        """
        r = self.pactl("load-module", *args)
        if r.returncode != 0 or not r.stdout.strip():
            raise RuntimeError(r.stderr.strip() or tr("{module} could not be loaded", module=args[0]))
        self.modules[role] = r.stdout.strip().splitlines()[-1]

    def setup(self):
        """Creates the virtual microphone: a null sink everything is mixed into,
        and a source on its monitor that apps can pick as microphone.
        Returns whether it worked. The error is kept in self.error.
        """
        self.ready = False
        if not self.available():
            self.error = tr("pactl not found – please install 'pulseaudio-utils'.")
            return False
        self.cleanup_stale()
        self.modules.clear()
        try:
            self._load(
                "sink", "module-null-sink", f"sink_name={MIX_SINK}", "rate=48000", "channels=2",
                f"sink_properties=device.description={MIX_SINK_LABEL}",
            )
            self._load(
                "source", "module-remap-source", f"source_name={VIRTUAL_MIC}",
                f"master={MIX_SINK}.monitor",
                f"source_properties=device.description={VIRTUAL_MIC_LABEL}",
            )
        except RuntimeError as e:
            self.error = tr("Could not create the virtual microphone: {error}", error=e)
            self.teardown()
            return False
        self.ready = True
        self.error = ""
        return True

    def set_mic(self, source):
        """Loops the real microphone into the mix, so others hear you and the sounds.
        Without a source the loop is only removed. Returns False if the loop couldn't be created.
        """
        self._unload("loop")
        if not self.ready or not source:
            return True
        if self.is_missing("sources", source):
            # PipeWire would take the default microphone instead.
            self.error = tr("Microphone '{source}' isn't there right now. It's connected as soon as it appears.",
                            source=source)
            return False
        try:
            self._load(
                "loop", "module-loopback", f"source={source}", f"sink={MIX_SINK}",
                "latency_msec=20", "source_dont_move=true", "sink_dont_move=true",
            )
            return True
        except RuntimeError as e:
            self.error = tr("Could not connect microphone '{source}': {error}", source=source, error=e)
            return False

    def teardown(self):
        """Removes the loop, the virtual microphone and the mix sink."""
        for role in ("loop", "source", "sink"):
            self._unload(role)
        self.modules.clear()
        self.ready = False

    def list_devices(self, kind):
        """The sinks or sources as (name, description), without our own devices.
        Falls back to the short list if pactl can't output JSON. Also remembers the indexes of all devices,
        because a device that was closed and opened again has the same name but another index.
        """
        own = {MIX_SINK, f"{MIX_SINK}.monitor", VIRTUAL_MIC}
        result = []
        present = {}
        r = self.pactl("-f", "json", "list", kind)
        try:
            for d in json.loads(r.stdout):
                name = d.get("name")
                present[name] = str(d.get("index"))
                if name and name not in own:
                    result.append((name, d.get("description") or name))
        except (ValueError, TypeError):
            r = self.pactl("list", kind, "short")
            for line in r.stdout.splitlines():
                parts = line.split("\t")
                if len(parts) > 1:
                    present[parts[1]] = parts[0]
                    if parts[1] not in own:
                        result.append((parts[1], parts[1]))
        self.present[kind] = present
        return result

    def is_missing(self, kind, name):
        """Whether the chosen device wasn't there when the devices were last listed.
        False if there is no list, e.g. because pactl didn't answer.
        """
        return bool(self.present[kind]) and not name.startswith("@") and name not in self.present[kind]

    def default_source(self):
        """The default microphone, or None if it's our own virtual microphone."""
        name = self.pactl("get-default-source").stdout.strip()
        return name if name and name != VIRTUAL_MIC else None
