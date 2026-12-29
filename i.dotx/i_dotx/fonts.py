"""Embedded fonts: which Persian characters does each one contain?"""

import struct

from .ooxml import NS, R, attr

PERSIAN = "پچژگکی۰۱۲۳۴۵۶۷۸۹\u200c"
SLOTS = {"embedRegular": "Regular", "embedBold": "Bold",
         "embedItalic": "Italic", "embedBoldItalic": "Bold Italic"}


def deobfuscate(data, key):
    """Undo Word's XOR of the first 32 bytes with the font key GUID."""
    mask = bytes.fromhex(key.strip("{}").replace("-", ""))[::-1]
    head = bytes(b ^ mask[i % 16] for i, b in enumerate(data[:32]))
    return head + data[32:]


def characters(font):
    """Code points mapped by a TrueType/OpenType font (cmap 4 and 12)."""
    count = struct.unpack_from(">H", font, 4)[0]
    tables = {}
    for i in range(count):
        tag, _, offset, _ = struct.unpack_from(">4sIII", font, 12 + 16 * i)
        tables[tag] = offset
    base, found = tables[b"cmap"], set()
    for i in range(struct.unpack_from(">H", font, base + 2)[0]):
        offset = base + struct.unpack_from(">I", font, base + 8 + 8 * i)[0]
        kind = struct.unpack_from(">H", font, offset)[0]
        if kind == 4:
            segments = struct.unpack_from(">H", font, offset + 6)[0] // 2
            ends = struct.unpack_from(f">{segments}H", font, offset + 14)
            starts = struct.unpack_from(f">{segments}H", font,
                                        offset + 16 + 2 * segments)
            for start, end in zip(starts, ends):
                if start != 0xFFFF:
                    found.update(range(start, end + 1))
        elif kind == 12:
            for g in range(struct.unpack_from(">I", font, offset + 12)[0]):
                start, end, _ = struct.unpack_from(">III", font,
                                                   offset + 16 + 12 * g)
                found.update(range(start, min(end, 0x10FFFF) + 1))
    return found


def embedded(package):
    targets = {rel.get("Id"): "word/" + rel.get("Target").lstrip("/")
               for rel in package.xml("word/_rels/fontTable.xml.rels")}
    result = []
    for font in package.xml("word/fontTable.xml").findall("w:font", NS):
        for tag, variant in SLOTS.items():
            node = font.find(f"w:{tag}", NS)
            if node is None:
                continue
            item = {"font": attr(font, "name"), "variant": variant,
                    "characters": None, "missing_persian": None}
            data = package.bytes(targets.get(attr(node, "id", R), ""))
            key = attr(node, "fontKey")
            try:
                found = characters(deobfuscate(data, key) if key else data)
                item["characters"] = len(found)
                item["missing_persian"] = [c for c in PERSIAN
                                           if ord(c) not in found]
            except (TypeError, ValueError, KeyError, struct.error):
                pass  # unreadable font: report it without coverage
            result.append(item)
    return result
