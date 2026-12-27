"""Markdown -> .docx: pandoc with our filter, then post-processing."""

import os
import subprocess
import tempfile
from pathlib import Path

from . import postprocess, styles
from .elements import BY_KEY

FILTER = Path(__file__).with_name("filter.lua")
FIX_FILTER = Path(__file__).with_name("fix.lua")
READER = "markdown+mark+lists_without_preceding_blankline"


class ConversionError(Exception):
    pass


def chosen_styles(settings):
    """Resolve saved choices: ({key: style id}, [keys missing in template])."""
    if not settings.template:
        return {}, []
    available = styles.load(settings.template)
    chosen, missing = {}, []
    for key, saved in settings.styles.items():
        element = BY_KEY.get(key)
        style = element and styles.resolve(saved, available, element.kind)
        if style:
            chosen[key] = style.id
        else:
            missing.append(key)
    return chosen, missing


def convert(source, target, settings, chosen, toc=False, fix=False):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".md2w-", dir=target.parent) as tmp:
        raw = Path(tmp) / "raw.docx"
        result_path = Path(tmp) / "out.docx"
        args = ["pandoc", str(source.resolve()), "-f", READER, "-t", "docx",
                "--lua-filter", str(FILTER), "-o", str(raw),
                "--resource-path", str(source.resolve().parent)]
        if settings.template:
            args += ["--reference-doc", settings.template]
        if toc:
            args.append("--toc")
        if fix:  # after filter.lua, which marks the ayah/hadith blocks
            args += ["--lua-filter", str(FIX_FILTER)]

        env = dict(os.environ, MD2W_MAPPED=",".join(chosen))
        result = subprocess.run(args, env=env, stderr=subprocess.PIPE,
                                text=True, errors="replace")
        if result.returncode != 0:
            raise ConversionError(result.stderr.strip() or "pandoc failed")

        postprocess.apply(raw, result_path, chosen, settings.direction)
        os.replace(result_path, target)
    return result.stderr.strip()  # warnings, e.g. a missing image
