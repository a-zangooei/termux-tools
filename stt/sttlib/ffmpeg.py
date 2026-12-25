"""Running ffmpeg safely: outputs appear only when complete."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .config import FORMATS, TEMP_PREFIX


class ConversionError(Exception):
    pass


def command(source, output, fmt, bitrate, sample_rate, split_seconds=None):
    spec = FORMATS[fmt]
    args = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-i", str(source),
        "-map", "0:a:0", "-vn", "-sn", "-dn",
        "-ac", "1", "-ar", str(sample_rate),
        "-c:a", spec.codec,
        *spec.extra,
        "-map_metadata", "-1",
    ]
    if spec.lossy:
        args += ["-b:a", bitrate]

    if split_seconds:
        args += ["-f", "segment", "-segment_time", str(split_seconds),
                 "-segment_start_number", "1", "-reset_timestamps", "1"]
        if spec.muxer_options:
            args += ["-segment_format_options", spec.muxer_options]
    elif spec.muxer_options:
        key, value = spec.muxer_options.split("=", 1)
        args += [f"-{key}", value]

    return args + [str(output)]


def _run(args):
    result = subprocess.run(args, stderr=subprocess.PIPE, text=True,
                            errors="replace")
    if result.returncode != 0:
        if "matches no streams" in result.stderr:
            raise ConversionError("no audio stream")
        lines = result.stderr.strip().splitlines()
        raise ConversionError("\n".join(lines[-3:]) or "ffmpeg failed")


def convert(job, fmt, bitrate, sample_rate, split_seconds=None):
    """Convert into a temporary folder, then move the result into place.

    The temporary folder is removed on errors and on Ctrl+C, so a half-written
    file is never mistaken for a finished one. Returns the output size in bytes.
    """
    job.target.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=TEMP_PREFIX,
                                     dir=job.target.parent) as tmp:
        tmp = Path(tmp)

        if split_seconds:
            parts = tmp / "parts"
            parts.mkdir()
            # "%" is special in ffmpeg's segment pattern
            pattern = f"{str(parts).replace('%', '%%')}/%03d.{fmt}"
            _run(command(job.source, pattern, fmt, bitrate, sample_rate,
                         split_seconds))
            size = sum(f.stat().st_size for f in parts.iterdir())
            if not size:
                raise ConversionError("ffmpeg produced no output")
            if job.target.exists():
                shutil.rmtree(job.target)
            os.replace(parts, job.target)
        else:
            partial = tmp / f"out.{fmt}"
            _run(command(job.source, partial, fmt, bitrate, sample_rate))
            if not partial.is_file() or not partial.stat().st_size:
                raise ConversionError("ffmpeg produced no output")
            size = partial.stat().st_size
            os.replace(partial, job.target)

    return size
