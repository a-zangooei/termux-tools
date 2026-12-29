"""Reading a .sla file (XML, optionally gzipped)."""

import gzip
import re
import xml.etree.ElementTree as ET
from pathlib import Path


# Old Scribus versions store control codes (5 = new paragraph, 4 = tab) that
# XML 1.0 forbids. They are moved to the private use area before parsing.
CONTROL = 0xE000
_REFERENCE = re.compile(rb"&#(x[0-9a-fA-F]+|[0-9]+);")
_RAW = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _private(code):
    return f"&#x{CONTROL + code:X};".encode()


def _clean(data):
    def reference(match):
        text = match[1]
        code = int(text[1:], 16) if text[:1] == b"x" else int(text)
        return _private(code) if code < 32 and code not in (9, 10, 13) \
            else match[0]

    data = _REFERENCE.sub(reference, data)
    return _RAW.sub(lambda m: _private(m[0][0]), data)


def load(path):
    """Return (version, DOCUMENT element)."""
    data = Path(path).read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    root = ET.fromstring(_clean(data))
    document = root.find("DOCUMENT")
    if not root.tag.startswith("SCRIBUS") or document is None:
        raise ValueError("not a Scribus document")
    return root.get("Version", ""), document


def number(node, name, default=0.0):
    try:
        return float(node.get(name, default))
    except ValueError:
        return default


def mm(points):
    return round(points * 25.4 / 72, 1)
