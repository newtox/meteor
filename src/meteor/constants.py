APP_NAME = "Meteor"
APP_ID = "meteor"

# These two keep the names from before the program was renamed, because Discord, games and mixers
# remember the microphone by them.
MIX_SINK = "soundpad_linux_mix"
MIX_SINK_LABEL = "Meteor-Mix"
VIRTUAL_MIC = "soundpad_linux_mic"
VIRTUAL_MIC_LABEL = "Meteor-Mic"
DEFAULT_SINK = "@DEFAULT_SINK@"
EASYEFFECTS_SOURCE = "easyeffects_source"

AUDIO_EXT = frozenset({
    ".mp3", ".wav", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".aac",
    ".wma", ".webm", ".mp4", ".aiff", ".aif", ".mka", ".ac3",
})

INJECT_NODE_PREFIX = "meteor_inject_"
ROUTING_VIRTUAL = "virtual"
ROUTING_INJECT = "inject"
