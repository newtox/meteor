APP_NAME = "TuxPad"
APP_ID = "tuxpad"

# These two keep the names from before the program was renamed, because Discord, games and mixers
# remember the microphone by them.
MIX_SINK = "soundpad_linux_mix"
MIX_SINK_LABEL = "TuxPad-Mix"
VIRTUAL_MIC = "soundpad_linux_mic"
VIRTUAL_MIC_LABEL = "TuxPad-Mic"
DEFAULT_SINK = "@DEFAULT_SINK@"
EASYEFFECTS_SOURCE = "easyeffects_source"

AUDIO_EXT = frozenset({
    ".mp3", ".wav", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".aac",
    ".wma", ".webm", ".mp4", ".aiff", ".aif", ".mka", ".ac3",
})

INJECT_NODE_PREFIX = "tuxpad_inject_"
ROUTING_VIRTUAL = "virtual"
ROUTING_INJECT = "inject"
