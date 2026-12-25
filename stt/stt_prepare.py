#!/usr/bin/env python3

"""
STT Prepare
Lightweight audio/video converter for Termux.

Default:
M4A | AAC | 48kbps | Mono | 16kHz

Requires:
pkg install python ffmpeg
"""

import argparse
import subprocess
import shutil
import sys
from pathlib import Path


INPUT_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".aac", ".ogg",
    ".opus", ".flac", ".wma", ".amr",
    ".mp4", ".mkv", ".webm", ".avi",
    ".mov", ".3gp", ".ts", ".mpeg",
    ".m4v", ".wmv", ".aiff", ".ac3"
}


FORMATS = {
    "m4a": {
        "codec": "aac",
        "ext": "m4a"
    },
    "mp3": {
        "codec": "libmp3lame",
        "ext": "mp3"
    },
    "ogg": {
        "codec": "libopus",
        "ext": "ogg"
    },
    "opus": {
        "codec": "libopus",
        "ext": "opus"
    },
    "wav": {
        "codec": "pcm_s16le",
        "ext": "wav"
    },
    "flac": {
        "codec": "flac",
        "ext": "flac"
    }
}


def convert(
    source,
    output,
    fmt,
    bitrate,
    sample_rate,
    overwrite=False
):

    if output.exists() and not overwrite:
        print(f"[SKIP] Already exists: {output.name}")
        return False

    codec = FORMATS[fmt]["codec"]

    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-nostdin",
        "-y" if overwrite else "-n",
        "-i", str(source),
        "-map", "0:a:0",
        "-vn",
        "-sn",
        "-dn",
        "-ac", "1",
        "-ar", str(sample_rate),
        "-c:a", codec
    ]

    # Lossy formats
    if fmt in ("m4a", "mp3", "ogg", "opus"):
        command += ["-b:a", bitrate]

    # WAV: 16-bit PCM
    elif fmt == "wav":
        command += ["-sample_fmt", "s16"]

    # AAC settings
    if fmt == "m4a":
        command += [
            "-profile:a", "aac_low",
            "-movflags", "+faststart"
        ]

    command += [
        "-map_metadata", "-1",
        str(output)
    ]

    print(f"\n[PROCESS] {source.name}")

    try:
        result = subprocess.run(command)

        if result.returncode == 0 and output.exists():
            print(f"[OK] {output}")
            return True

        print(f"[ERROR] Failed: {source.name}")

        if output.exists():
            output.unlink()

        return False

    except KeyboardInterrupt:
        raise


def collect_files(paths, recursive):

    files = []

    for item in paths:

        path = Path(item).expanduser()

        if not path.exists():
            print(f"[NOT FOUND] {path}")
            continue

        if path.is_file():
            files.append(path)

        elif path.is_dir():

            iterator = (
                path.rglob("*")
                if recursive
                else path.iterdir()
            )

            files.extend(
                f for f in iterator
                if f.is_file()
                and f.suffix.lower() in INPUT_EXTENSIONS
            )

    return sorted(set(files))


def main():

    parser = argparse.ArgumentParser(
        description="Prepare audio/video files for STT"
    )

    parser.add_argument(
        "inputs",
        nargs="+",
        help="Input files or directories"
    )

    parser.add_argument(
        "-o", "--output",
        default="STT_Output",
        help="Output directory"
    )

    parser.add_argument(
        "-f", "--format",
        choices=FORMATS.keys(),
        default="m4a",
        help="Output format (default: m4a)"
    )

    parser.add_argument(
        "-b", "--bitrate",
        default="48k",
        help="Audio bitrate (default: 48k)"
    )

    parser.add_argument(
        "-s", "--sample-rate",
        type=int,
        default=16000,
        help="Sample rate (default: 16000)"
    )

    parser.add_argument(
        "-r", "--recursive",
        action="store_true",
        help="Scan directories recursively"
    )

    parser.add_argument(
        "--same-dir",
        action="store_true",
        help="Save output beside each input file"
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output files"
    )

    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit(
            "FFmpeg not found. Run: pkg install ffmpeg"
        )

    if args.sample_rate <= 0:
        sys.exit("Sample rate must be positive.")

    output_dir = Path(args.output).expanduser()

    if not args.same_dir:
        output_dir.mkdir(parents=True, exist_ok=True)

    files = collect_files(
        args.inputs,
        args.recursive
    )

    if not files:
        sys.exit("No supported files found.")

    ext = FORMATS[args.format]["ext"]

    print("\n========== STT PREPARE ==========")
    print(f"Files:       {len(files)}")
    print(f"Format:      {args.format}")
    print(f"Bitrate:     {args.bitrate}")
    print(f"Sample rate: {args.sample_rate} Hz")
    print("Channels:    Mono")
    print(f"Same dir:    {args.same_dir}")
    print("================================\n")

    success = 0
    failed = 0
    skipped = 0

    for source in files:

        destination_dir = (
            source.parent
            if args.same_dir
            else output_dir
        )

        destination_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        destination = destination_dir / (
            f"{source.stem}.{ext}"
        )

        if source.resolve() == destination.resolve():
            print(f"[SKIP] Same input/output: {source.name}")
            skipped += 1
            continue

        try:

            result = convert(
                source,
                destination,
                args.format,
                args.bitrate,
                args.sample_rate,
                args.overwrite
            )

            if result:
                success += 1
            elif destination.exists():
                skipped += 1
            else:
                failed += 1

        except KeyboardInterrupt:
            print("\n[STOP] Interrupted by user.")
            break

    print("\n========== SUMMARY ==========")
    print(f"Total:   {len(files)}")
    print(f"Success: {success}")
    print(f"Failed:  {failed}")
    print(f"Skipped: {skipped}")
    print("=============================")


if __name__ == "__main__":
    main()
