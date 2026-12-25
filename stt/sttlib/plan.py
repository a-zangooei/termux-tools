"""Deciding where each output goes, before anything is converted."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .config import OUTPUT_SUFFIX, PARTS_SUFFIX


@dataclass(frozen=True)
class Job:
    source: Path
    target: Path  # a file, or a folder when splitting


def _key(path):
    # Android shared storage is case-insensitive.
    return str(path.resolve()).casefold()


def build(files, output_dir, ext, same_dir=False, split=False):
    """Give every source its own target, never one of the sources."""

    def target(source, folder, stem):
        if split:
            return folder / f"{stem}{PARTS_SUFFIX}"
        return folder / f"{stem}.{ext}"

    items = []
    for source, subfolder in files:
        folder = source.parent if same_dir else output_dir / subfolder
        stem = source.stem + (OUTPUT_SUFFIX if same_dir and not split else "")
        items.append((source, folder, stem))

    wanted = Counter(_key(target(*item)) for item in items)
    sources = {_key(source) for source, _, _ in items}
    used, jobs = set(), []

    for source, folder, stem in items:
        if wanted[_key(target(source, folder, stem))] > 1:
            # a.mp3 and a.mp4 become a_mp3 and a_mp4
            stem = f"{source.stem}_{source.suffix.lstrip('.').lower()}"
            if same_dir and not split:
                stem += OUTPUT_SUFFIX

        candidate, number = target(source, folder, stem), 1
        while _key(candidate) in used or _key(candidate) in sources:
            number += 1
            candidate = target(source, folder, f"{stem}_{number}")

        used.add(_key(candidate))
        jobs.append(Job(source, candidate))

    return jobs
