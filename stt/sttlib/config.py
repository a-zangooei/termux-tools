"""Supported formats and defaults."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Format:
    codec: str
    lossy: bool
    extra: tuple = ()
    muxer_options: str = ""  # passed to each part when splitting


FORMATS = {
    "m4a": Format("aac", True, ("-profile:a", "aac_low"), "movflags=+faststart"),
    "mp3": Format("libmp3lame", True),
    "ogg": Format("libopus", True),
    "opus": Format("libopus", True),
    "wav": Format("pcm_s16le", False, ("-sample_fmt", "s16")),
    "flac": Format("flac", False),
}

INPUT_EXTENSIONS = frozenset(
    ".mp3 .wav .m4a .aac .ogg .opus .flac .wma .amr .aiff .ac3 "
    ".mp4 .mkv .webm .avi .mov .3gp .ts .mpeg .m4v .wmv".split()
)

DEFAULT_FORMAT = "m4a"
DEFAULT_BITRATE = "48k"
DEFAULT_SAMPLE_RATE = 16000
DEFAULT_OUTPUT = "STT_Output"

# Marks outputs saved beside their source, so scans do not pick them up again.
OUTPUT_SUFFIX = "_stt"
PARTS_SUFFIX = "_parts"
TEMP_PREFIX = ".stt-tmp-"
