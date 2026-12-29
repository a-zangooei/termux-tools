"""Everything known about a document, as one JSON-friendly dict."""

from pathlib import Path

from . import checks, story
from .document import load, mm, number

TYPES = {"2": "image", "4": "text", "5": "line", "6": "shape",
         "7": "polyline", "8": "text_on_path", "9": "latex",
         "11": "symbol", "12": "group", "13": "regular_polygon", "14": "arc",
         "15": "spiral", "16": "table"}
ALIGN = {"0": "Left", "1": "Center", "2": "Right", "3": "Justified",
         "4": "Forced Justified"}
LINE_MODE = {"0": "Fixed", "1": "Automatic", "2": "Baseline Grid"}
UNITS = {"0": "pt", "1": "mm", "2": "in", "3": "pica", "4": "cm",
         "5": "cicero"}


def _resolve(raw, parent_key):
    """Merge each style with its ancestors (the child wins)."""
    def merged(name, seen=()):
        own = raw.get(name, {})
        parent = own.get(parent_key)
        if parent and parent not in seen and parent != name:
            return {**merged(parent, (*seen, name)), **own}
        return dict(own)
    return {name: merged(name) for name in raw}


def _styles(document):
    chars = {n.get("CNAME"): dict(n.attrib)
             for n in document.findall("CHARSTYLE")}
    paras = {n.get("NAME"): dict(n.attrib) for n in document.findall("STYLE")}
    char_full = _resolve(chars, "CPARENT")
    para_full = _resolve(paras, "PARENT")

    default_char = next((n for n, a in chars.items()
                         if a.get("DefaultStyle") == "1"), None)
    base = char_full.get(default_char, {})

    def look(attributes):
        size = attributes.get("FONTSIZE")
        return {"font": attributes.get("FONT"),
                "size_pt": float(size) if size else None,
                "color": attributes.get("FCOLOR")}

    paragraph_styles = []
    for name, full in para_full.items():
        chain = {**base, **char_full.get(full.get("CPARENT"), {}), **full}
        paragraph_styles.append({
            "name": name, "parent": paras[name].get("PARENT"),
            "character_style": full.get("CPARENT"), **look(chain),
            "alignment": ALIGN.get(full.get("ALIGN"), full.get("ALIGN")),
            "direction": "RTL" if full.get("DIRECTION") == "1" else "LTR",
            "line_spacing_mode": LINE_MODE.get(full.get("LINESPMode")),
            "line_spacing_pt": number(full, "LINESP")
            if full.get("LINESPMode") == "0" else None,
            "space_above_pt": number(full, "VOR"),
            "space_below_pt": number(full, "NACH"),
            "indent_pt": number(full, "INDENT"),
            "first_line_indent_pt": number(full, "FIRST"),
        })
    character_styles = [
        {"name": name, "parent": chars[name].get("CPARENT"),
         **look({**base, **full})}
        for name, full in char_full.items()]
    return paragraph_styles, character_styles


def _object(node, origin, base_dir, pages_layers):
    kind = TYPES.get(node.get("PTYPE"), f"type_{node.get('PTYPE')}")
    item = {
        "name": node.get("ANNAME", ""), "type": kind,
        "id": node.get("ItemID"),
        "x_mm": mm(number(node, "XPOS") - origin[0]),
        "y_mm": mm(number(node, "YPOS") - origin[1]),
        "width_mm": mm(number(node, "WIDTH")),
        "height_mm": mm(number(node, "HEIGHT")),
        "rotation": number(node, "ROT"),
        "layer": pages_layers.get(node.get("LAYER", "0"), node.get("LAYER")),
    }
    links = {key: node.get(attr) for key, attr in
             (("next_id", "NEXTITEM"), ("previous_id", "BACKITEM"))}
    item.update({k: v for k, v in links.items() if v not in (None, "-1")})

    if kind in ("text", "text_on_path"):
        item["columns"] = int(number(node, "COLUMNS", 1))
        item["paragraphs"] = story.paragraphs(node)
    elif kind == "image":
        name = node.get("PFILE", "")
        scale_x = number(node, "LOCALSCX", 1.0)
        scale_y = number(node, "LOCALSCY", scale_x)
        embedded = node.get("isInlineImage") == "1"
        item["image"] = {
            "file": name, "embedded": embedded,
            "found": embedded or bool(name) and (base_dir / name).is_file(),
            "effective_ppi": round(72 / scale_x) if name and scale_x else None,
            "distorted": bool(name) and abs(scale_x - scale_y) > 0.001,
        }
    elif kind == "table":
        item["rows"] = int(number(node, "Rows"))
        item["columns"] = int(number(node, "Columns"))
        item["cells"] = [
            {"row": int(number(c, "Row")), "column": int(number(c, "Column")),
             "text": "\n".join(p["text"] for p in story.paragraphs(c))}
            for c in node.findall("TableData/Cell")]
    children = node.findall("PAGEOBJECT")
    if children:
        item["children"] = [_object(c, origin, base_dir, pages_layers)
                            for c in children]
    return item


def walk(objects):
    for item in objects:
        yield item
        yield from walk(item.get("children", []))


def _page(node):
    return {
        "width_mm": mm(number(node, "PAGEWIDTH")),
        "height_mm": mm(number(node, "PAGEHEIGHT")),
        "margins_mm": {s.lower(): mm(number(node, f"BORDER{s}"))
                       for s in ("TOP", "BOTTOM", "LEFT", "RIGHT")},
    }


def extract(path, with_text=True):
    version, document = load(path)
    base_dir = Path(path).resolve().parent
    layers = [{"id": n.get("NUMMER"), "name": n.get("NAME"),
               "visible": n.get("SICHTBAR") == "1",
               "printable": n.get("DRUCKEN") == "1",
               "level": int(number(n, "LEVEL"))}
              for n in document.findall("LAYERS")]
    layer_names = {layer["id"]: layer["name"] for layer in layers}

    def pages(tag, object_tag, key_of):
        result, origins = [], {}
        for index, node in enumerate(document.findall(tag)):
            page = {"number": int(number(node, "NUM")) + 1,
                    "name": node.get("NAM", ""),
                    "master_page": node.get("MNAM", ""),
                    **_page(node), "objects": []}
            result.append(page)
            origins[key_of(node, index)] = (
                len(result) - 1,
                (number(node, "PAGEXPOS"), number(node, "PAGEYPOS")))
        orphans = []
        for node in document.findall(object_tag):
            key = node.get("OnMasterPage") if tag == "MASTERPAGE" \
                else node.get("OwnPage")
            found = origins.get(key)
            item = _object(node, found[1] if found else (0, 0), base_dir,
                           layer_names)
            (result[found[0]]["objects"] if found else orphans).append(item)
        return result, orphans

    page_list, pasteboard = pages("PAGE", "PAGEOBJECT",
                                  lambda n, i: n.get("NUM"))
    masters, _ = pages("MASTERPAGE", "MASTEROBJECT",
                       lambda n, i: n.get("NAM"))
    paragraph_styles, character_styles = _styles(document)

    fonts = {document.get("DFONT")}
    for node in document.iter():
        if node.tag in ("ITEXT", "CHARSTYLE", "STYLE", "DefaultStyle"):
            fonts.add(node.get("FONT"))

    report = {
        "file": Path(path).name,
        "scribus_version": version,
        "properties": {k.lower(): document.get(k) for k in
                       ("TITLE", "AUTHOR", "SUBJECT", "KEYWORDS", "COMMENTS")
                       if document.get(k)},
        "setup": {
            **_page(document),
            "page_size": document.get("PAGESIZE"),
            "unit": UNITS.get(document.get("UNITS")),
            "facing_pages": document.get("BOOK") == "1",
            "first_page_number": int(number(document, "FIRSTNUM", 1)),
            "bleed_mm": {s.lower(): mm(number(document, f"Bleed{s}"))
                         for s in ("Top", "Bottom", "Left", "Right")},
            "default_font": document.get("DFONT"),
            "default_font_size_pt": number(document, "DSIZE"),
        },
        "layers": layers,
        "master_pages": masters,
        "pages": page_list,
        "pasteboard": pasteboard,
        "paragraph_styles": paragraph_styles,
        "character_styles": character_styles,
        "colors": [{"name": c.get("NAME"), "space": c.get("SPACE"),
                    "values": {k: float(v) for k, v in c.attrib.items()
                               if k in ("C", "M", "Y", "K", "R", "G", "B",
                                        "L", "A")},
                    "spot": c.get("Spot") == "1"}
                   for c in document.findall("COLOR")],
        "fonts": sorted(f for f in fonts if f),
        "text_included": with_text,
    }
    report["issues"] = checks.issues(report)
    if not with_text:
        for page in report["pages"] + report["master_pages"]:
            _strip(page["objects"])
        _strip(report["pasteboard"])
    return report


def _strip(objects):
    for item in walk(objects):
        item.pop("paragraphs", None)
        item.pop("cells", None)
