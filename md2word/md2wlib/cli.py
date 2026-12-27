"""Command line interface."""

import argparse
import locale
import shutil
import sys
from pathlib import Path

from . import convert, settings, styles
from .elements import BY_KEY


def parse_args(argv):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-c", "--config", type=Path,
                        help="settings file (for several profiles)")
    common.add_argument("-t", "--template", help="reference .dotx/.docx")

    if argv and argv[0] in ("config", "styles"):
        parser = argparse.ArgumentParser(prog=f"md2w {argv[0]}",
                                         parents=[common])
        args = parser.parse_args(argv[1:])
        args.command = argv[0]
        return args

    parser = argparse.ArgumentParser(
        prog="md2w", parents=[common],
        description="Convert Markdown to Word with a template's styles",
        epilog="md2w config: choose styles (TUI) | md2w styles: list them")
    parser.add_argument("inputs", nargs="+", type=Path, help="Markdown files")
    parser.add_argument("-o", "--output", type=Path,
                        help="output .docx (one input only)")
    parser.add_argument("-d", "--dir", choices=settings.DIRECTIONS,
                        help="text direction")
    parser.add_argument("-T", "--toc", action="store_true",
                        help="add a table of contents")
    parser.add_argument("-F", "--fix", action="store_true",
                        help="fix Persian letters, digits and punctuation")
    parser.add_argument("-f", "--overwrite", action="store_true",
                        help="replace existing outputs")
    args = parser.parse_args(argv)
    args.command = "convert"
    if args.output and len(args.inputs) > 1:
        parser.error("-o works with a single input")
    return args


def main(argv=None):
    locale.setlocale(locale.LC_ALL, "")
    args = parse_args(sys.argv[1:] if argv is None else argv)
    path = args.config or settings.default_path()
    try:
        config = settings.load(path)
        if args.template:
            config.template = str(Path(args.template).expanduser().resolve())

        if args.command == "config":
            from . import tui
            tui.run(config, path)
            return 0
        if args.command == "styles":
            if not config.template:
                print("No template. Use -t or: md2w config", file=sys.stderr)
                return 1
            for style in styles.load(config.template):
                print(f"{style.type:<10} {style.id:<20} {style.name}")
            return 0
        return _convert(args, config)
    except (styles.TemplateError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def _convert(args, config):
    if not shutil.which("pandoc"):
        print("Pandoc not found. Run: pkg install pandoc", file=sys.stderr)
        return 1
    if args.dir:
        config.direction = args.dir
    if not config.template:
        print("Note: no template yet (md2w config); using pandoc's styles.")
    chosen, missing = convert.chosen_styles(config)
    for key in missing:
        label = BY_KEY[key].label if key in BY_KEY else key
        print(f"Warning: style for '{label}' is not in the template")

    failed = 0
    for source in args.inputs:
        target = args.output or source.with_suffix(".docx")
        if not source.is_file():
            print(f"[NOT FOUND] {source}")
        elif target.resolve() == source.resolve():
            print(f"[ERROR] output would overwrite the input: {source}")
        elif target.exists() and not args.overwrite:
            print(f"[SKIP] {target} exists (use -f to replace)")
            continue
        else:
            try:
                warnings = convert.convert(source, target, config, chosen,
                                           args.toc, args.fix)
                if warnings:
                    print(warnings)
                print(f"[OK] {target}")
                continue
            except (convert.ConversionError, OSError) as error:
                print(f"[ERROR] {source}: {error}")
        failed += 1
    return 1 if failed else 0
