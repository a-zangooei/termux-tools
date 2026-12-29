"""Command line interface."""

import argparse
import json
import sys
import zipfile
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import clipboard, markdown
from .extract import extract

RENDER = {
    "md": markdown.render,
    "json": lambda r: json.dumps(r, ensure_ascii=False, indent=2) + "\n",
}


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="i.dotx", description="Report on a Word template (.dotx/.docx)")
    parser.add_argument("templates", nargs="+", type=Path)
    parser.add_argument("-o", "--output", type=Path,
                        help="folder for reports (default: beside the input)")
    parser.add_argument("-f", "--format", choices=("md", "json", "both"),
                        default="both", help="which files to write")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("-c", "--copy", choices=RENDER,
                        help="also copy this report to the clipboard")
    action.add_argument("-p", "--print", choices=RENDER, dest="show",
                        help="only print this report; write no files")
    args = parser.parse_args(argv)
    if args.copy and len(args.templates) > 1:
        parser.error("-c works with a single template")

    failed = 0
    for path in args.templates:
        try:
            report = extract(path)
            if args.show:
                sys.stdout.write(RENDER[args.show](report))
                continue
            folder = args.output or path.parent
            folder.mkdir(parents=True, exist_ok=True)
            formats = RENDER if args.format == "both" else [args.format]
            for fmt in formats:
                target = folder / f"{path.stem}.report.{fmt}"
                target.write_text(RENDER[fmt](report), encoding="utf-8")
                print(f"[OK] {target}")
            if args.copy:
                problem = clipboard.copy(RENDER[args.copy](report))
                if problem:
                    print(f"[COPY FAILED] {problem}", file=sys.stderr)
                    failed += 1
                else:
                    print(f"Copied the {args.copy} report.")
        except (OSError, ValueError, KeyError, zipfile.BadZipFile,
                ParseError) as error:
            print(f"[ERROR] {path}: {error}", file=sys.stderr)
            failed += 1
    return 1 if failed else 0
