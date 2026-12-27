"""Command line interface."""

import argparse
import re
import shutil
import sys
from pathlib import Path

from . import config, ffmpeg, plan, scan


def _bitrate(value):
    if not re.fullmatch(r"[1-9]\d*[kK]?", value):
        raise argparse.ArgumentTypeError("use a value like 48k")
    return value.lower()


def _positive(kind):
    def parse(value):
        try:
            number = kind(value)
        except ValueError:
            number = 0
        if not 0 < number < float("inf"):
            raise argparse.ArgumentTypeError("must be a positive number")
        return number
    return parse


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="stt", description="Prepare audio/video files for STT")
    parser.add_argument("inputs", nargs="+", help="input files or directories")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("-o", "--output", default=config.DEFAULT_OUTPUT,
                       help="output directory (default: %(default)s)")
    where.add_argument("-d", "--same-dir", action="store_true",
                       help="save beside each input, as name_stt.ext")
    parser.add_argument("-f", "--format", choices=config.FORMATS,
                        default=config.DEFAULT_FORMAT,
                        help="output format (default: %(default)s)")
    parser.add_argument("-b", "--bitrate", type=_bitrate,
                        default=config.DEFAULT_BITRATE,
                        help="bitrate of lossy formats (default: %(default)s)")
    parser.add_argument("-s", "--sample-rate", type=_positive(int),
                        default=config.DEFAULT_SAMPLE_RATE,
                        help="sample rate in Hz (default: %(default)s)")
    parser.add_argument("-p", "--split", type=_positive(float), metavar="MINUTES",
                        help="cut the output into parts of this length")
    parser.add_argument("-r", "--recursive", action="store_true",
                        help="scan directories recursively")
    parser.add_argument("-y", "--overwrite", action="store_true",
                        help="replace existing outputs")
    parser.add_argument("-n", "--dry-run", action="store_true",
                        help="only show what would be done")
    return parser.parse_args(argv)


def human_size(size):
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def main(argv=None):
    args = parse_args(argv)

    if not args.dry_run and not shutil.which("ffmpeg"):
        print("FFmpeg not found. Run: pkg install ffmpeg", file=sys.stderr)
        return 1

    output_dir = Path(args.output).expanduser()
    files, missing = scan.collect(args.inputs, args.recursive,
                                  None if args.same_dir else output_dir)
    for path in missing:
        print(f"[NOT FOUND] {path}")
    if not files:
        print("No supported files found.", file=sys.stderr)
        return 1

    jobs = plan.build(files, output_dir, args.format,
                      args.same_dir, bool(args.split))
    split_seconds = args.split * 60 if args.split else None

    bitrate = args.bitrate if config.FORMATS[args.format].lossy else "lossless"
    split = f" | parts of {args.split:g} min" if args.split else ""
    print(f"{len(jobs)} file(s) | {args.format} | {bitrate} | mono | "
          f"{args.sample_rate} Hz{split}")

    done = skipped = bytes_in = bytes_out = 0
    failed = []
    interrupted = False

    try:
        for index, job in enumerate(jobs, 1):
            tag = f"[{index}/{len(jobs)}]"
            if job.target.exists() and not args.overwrite:
                print(f"{tag} SKIP (exists): {job.target}")
                skipped += 1
                continue
            if args.dry_run:
                print(f"{tag} {job.source} -> {job.target}")
                continue

            print(f"{tag} {job.source.name} ...", flush=True)
            try:
                size_in = job.source.stat().st_size
                size_out = ffmpeg.convert(job, args.format, args.bitrate,
                                          args.sample_rate, split_seconds)
            except (ffmpeg.ConversionError, OSError) as error:
                print(f"  ERROR: {error}")
                failed.append(job.source)
                continue

            done += 1
            bytes_in += size_in
            bytes_out += size_out
            print(f"  OK: {job.target} "
                  f"({human_size(size_in)} -> {human_size(size_out)})")
    except KeyboardInterrupt:
        interrupted = True
        print("\nInterrupted; the unfinished file was removed.")

    if not args.dry_run:
        print(f"\nDone: {done} | Skipped: {skipped} | Failed: {len(failed)}")
        if done:
            print(f"Size: {human_size(bytes_in)} -> {human_size(bytes_out)}")
        for source in failed:
            print(f"  failed: {source}")

    if interrupted:
        return 130
    return 1 if failed or missing else 0
