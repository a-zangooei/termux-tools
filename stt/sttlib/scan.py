"""Finding input files."""

from pathlib import Path

from .config import INPUT_EXTENSIONS, OUTPUT_SUFFIX, PARTS_SUFFIX, TEMP_PREFIX


def _is_own_output(relative):
    """True for files this tool generated inside a scanned folder."""
    if any(part.startswith(TEMP_PREFIX) for part in relative.parts):
        return True
    if any(part.endswith(PARTS_SUFFIX) for part in relative.parts[:-1]):
        return True
    return relative.stem.endswith(OUTPUT_SUFFIX)


def collect(paths, recursive, output_dir=None):
    """Return (files, missing); files are (source, subfolder) pairs.

    `subfolder` is the source's folder relative to the scanned directory, used
    to mirror the tree in the output directory. Files named explicitly are
    always accepted; the filters apply to directory scans only.
    """
    found, missing, seen = [], [], set()
    skip_dir = output_dir.resolve() if output_dir else None

    def add(path, subfolder):
        key = path.resolve()
        if key not in seen:
            seen.add(key)
            found.append((path, subfolder))

    for item in paths:
        root = Path(item).expanduser()
        if root.is_file():
            add(root, Path())
        elif root.is_dir():
            # The output folder is ignored only when it is *inside* the root.
            inside = skip_dir is not None and root.resolve() in skip_dir.parents
            walk = root.rglob("*") if recursive else root.iterdir()
            for path in sorted(walk):
                if not path.is_file() or path.suffix.lower() not in INPUT_EXTENSIONS:
                    continue
                relative = path.relative_to(root)
                if _is_own_output(relative):
                    continue
                if inside and skip_dir in path.resolve().parents:
                    continue
                add(path, relative.parent)
        else:
            missing.append(root)

    return found, missing
