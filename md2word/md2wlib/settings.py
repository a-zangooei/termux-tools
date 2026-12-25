"""The saved template and element -> style mapping."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DIRECTIONS = ("auto", "rtl", "ltr")


@dataclass
class Settings:
    template: str = ""
    direction: str = "auto"
    styles: dict = field(default_factory=dict)  # key -> {"id":, "name":}


def default_path():
    custom = os.environ.get("MD2W_CONFIG")
    return Path(custom) if custom else Path.home() / ".config/md2word/config.json"


def load(path):
    if not path.exists():
        return Settings()
    data = json.loads(path.read_text(encoding="utf-8"))
    return Settings(data.get("template", ""), data.get("direction", "auto"),
                    data.get("styles", {}))


def save(settings, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(
        json.dumps(vars(settings), ensure_ascii=False, indent=2),
        encoding="utf-8")
    os.replace(partial, path)
