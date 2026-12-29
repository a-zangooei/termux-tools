"""Everything known about a document, as one JSON-friendly dict."""

import xml.etree.ElementTree as ET
from pathlib import Path

from . import checks, story
from .document import load, mm, number

TYPES = {"2": "image", "4": "text", "5": "line", "6": "shape",
         "7": "polyline", "8": "text_on_path", "9": "latex",
         "11": "symbol", "12": "group", "13": "regular_polygon", "14": "arc",
         "15": "spiral", "16": "table"}
from .story import ALIGN, LINE_MODE
SHAPES = {"0": "Rectangle", "1": "Ellipse", "2": "Rounded Rectangle",
          "3": "Free Shape"}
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


def _extras(node):
    """Drop caps, lists, tabs and keep options of a paragraph style."""
    out = {}
    if node.get("DROP") == "1":
        out["drop_cap_lines"] = int(number(node, "DROPLIN", 2))
    if node.get("Bullet") == "1":
        out["bullet"] = node.get("BulletStr", "")
    if node.get("Numeration") == "1":
        out["numbering"] = True
    for key, attr in (("keep_together", "keepTogether"),
                      ("keep_with_next", "keepWithNext")):
        if node.get(attr) == "1":
            out[key] = True
    tabs = [mm(number(t, "Pos")) for t in node.findall("Tabs")]
    if tabs:
        out["tab_stops_mm"] = tabs
    return out


def _named(document, tag, *keys):
    for key in keys:
        names = [n.get(key) for n in document.iter(tag) if n.get(key)]
        if names:
            return names
    return []


def _document_extras(document, raw):
    def rows(tag):
        return [_raw(n) for n in document.iter(tag)]

    notes = []
    for note in document.iter("Note"):
        try:
            inner = ET.fromstring(note.get("Text", ""))
            text = "".join(n.get("CH", "") for n in inner.iter("ITEXT"))
        except ET.ParseError:
            text = note.get("Text", "")
        notes.append({"mark": note.get("Master"), "style": note.get("NStyle"),
                      "text": text})
    pdf = document.find("PDF")
    extras = {
        "bookmarks": [{"title": n.get("Title") or n.get("Text"),
                       "object_id": n.get("Element")}
                      for n in document.iter("Bookmark")],
        "sections": rows("Section"),
        "notes": notes,
        "marks": rows("Mark"),
        "table_styles": _named(document, "TableStyle", "NAME"),
        "cell_styles": _named(document, "CellStyle", "NAME"),
        "line_styles": _named(document, "MultiLine", "Name", "NAME"),
        "gradients": _named(document, "Gradient", "Name", "NAME"),
        "patterns": _named(document, "Pattern", "Name", "NAME"),
        "pdf_export": None if pdf is None else {
            k: pdf.get(k) for k in
            ("Version", "Resolution", "PicRes", "Compress", "Quality",
             "Bookmarks", "Grayscale", "RGBMode", "UseProfiles",
             "FontEmbedding", "EmbedPDF", "useDocBleeds", "BTop", "BBottom",
             "BLeft", "BRight", "cropMarks", "bleedMarks",
             "registrationMarks", "colorMarks", "docInfoMarks")
            if pdf.get(k) is not None},
    }
    if raw:
        extras["raw_document"] = _raw(document)
        extras["raw_pdf_export"] = None if pdf is None else _raw(pdf)
    return extras


def _styles(document, raw=False):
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
            **_extras(next(n for n in document.findall("STYLE")
                           if n.get("NAME") == name)),
            **({"raw": paras[name]} if raw else {}),
        })
    character_styles = [
        {"name": name, "parent": chars[name].get("CPARENT"),
         **look({**base, **full}),
         **({"raw": chars[name]} if raw else {})}
        for name, full in char_full.items()]
    return paragraph_styles, character_styles


TEXT_FLOW = {"1": "Frame Shape", "2": "Bounding Box", "3": "Contour Line",
             "4": "Image Clipping Path"}
V_ALIGN = {"1": "Center", "2": "Bottom"}


def _raw(node):
    """Every attribute, except embedded image data."""
    return {k: v for k, v in node.attrib.items() if k != "ImageData"}


def _look(node):
    """Appearance and behaviour that differ from a plain object."""
    out = {}
    for key, attr in (("fill", "PCOLOR"), ("line_color", "PCOLOR2")):
        if node.get(attr) not in (None, "", "None"):
            out[key] = node.get(attr)
    for key, attr, neutral in (("fill_shade", "SHADE", 100),
                               ("line_shade", "SHADE2", 100),
                               ("fill_transparency", "TransValue", 0),
                               ("line_transparency", "TransValueS", 0)):
        # without a colour the value is meaningless (Scribus may store junk)
        colour = "fill" if key.startswith("fill") else "line_color"
        if colour in out and node.get(attr) is not None \
                and number(node, attr) != neutral:
            out[key] = number(node, attr)
    if "line_color" in out:
        out["line_width_pt"] = number(node, "PWIDTH")
    if node.get("NAMEDLST"):
        out["line_style"] = node.get("NAMEDLST")
    for key, attr in (("locked", "LOCK"), ("size_locked", "LOCKR"),
                      ("flipped_horizontal", "FLIPPEDH"),
                      ("flipped_vertical", "FLIPPEDV"),
                      ("soft_shadow", "HASSOFTSHADOW")):
        if node.get(attr) == "1":
            out[key] = True
    if node.get("PRINTABLE") == "0":
        out["non_printing"] = True
    if node.get("TEXTFLOWMODE") in TEXT_FLOW:
        out["text_flow"] = TEXT_FLOW[node.get("TEXTFLOWMODE")]
    return out


def _annotation(node):
    if node.get("ANNOTATION") != "1":
        return None
    found = {"url": node.get("ANEXTERN"), "tooltip": node.get("ANTOOLTIP"),
             "action": node.get("ANACTION"),
             "target_page_index": node.get("ANZIEL"),
             "type_code": node.get("ANTYPE"),
             "action_code": node.get("ANACTYP")}
    return {k: v for k, v in found.items() if v}


def _lengths(node, name):
    return [mm(float(v)) for v in node.get(name, "").split()]


def _object(node, origin, base_dir, pages_layers, raw=False):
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
    item.update(_look(node))
    if _annotation(node) is not None:
        item["annotation"] = _annotation(node)
    if raw:
        item["raw"] = _raw(node)

    if kind in ("text", "text_on_path"):
        item["columns"] = int(number(node, "COLUMNS", 1))
        item["paragraphs"] = story.paragraphs(node)
        item["column_gap_mm"] = mm(number(node, "COLGAP"))
        item["text_distances_mm"] = {
            side: mm(number(node, attr)) for side, attr in
            (("left", "EXTRA"), ("right", "REXTRA"),
             ("top", "TEXTRA"), ("bottom", "BEXTRA"))}
        item["vertical_align"] = V_ALIGN.get(node.get("VAlign"), "Top")
    elif kind == "image":
        free = node.get("SCALETYPE") != "0"
        name = node.get("PFILE", "")
        scale_x = number(node, "LOCALSCX", 1.0)
        scale_y = number(node, "LOCALSCY", scale_x)
        embedded = node.get("isInlineImage") == "1"
        item["image"] = {
            "file": name, "embedded": embedded,
            "found": embedded or bool(name) and (base_dir / name).is_file(),
            "effective_ppi": round(72 / scale_x) if name and scale_x else None,
            "distorted": bool(name) and abs(scale_x - scale_y) > 0.001,
            "scaling": "Free" if free else "Auto fit to frame",
            "keep_proportions": None if free else node.get("RATIO") == "1",
            "offset_mm": [mm(number(node, "LOCALX") * scale_x),
                          mm(number(node, "LOCALY") * scale_y)],
        }
    elif kind == "table":
        item["rows"] = int(number(node, "Rows"))
        item["columns"] = int(number(node, "Columns"))
        item["table_style"] = node.get("TableStyle")
        item["column_widths_mm"] = _lengths(node, "ColumnWidths")
        item["row_heights_mm"] = _lengths(node, "RowHeights")
        item["merged_areas"] = node.get("CellAreas") or None
        item["cells"] = [
            {"row": int(number(c, "Row")), "column": int(number(c, "Column")),
             "text": "\n".join(p["text"] for p in story.paragraphs(c))}
            for c in node.findall("TableData/Cell")]
    if kind == "shape":
        item["shape"] = SHAPES.get(node.get("FRTYPE", "0"))
        if number(node, "RADRECT"):
            item["corner_radius_mm"] = mm(number(node, "RADRECT"))
    children = node.findall("PAGEOBJECT")
    if children:
        item["children"] = [_object(c, origin, base_dir, pages_layers, raw)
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


def extract(path, with_text=True, raw=False):
    version, document = load(path)
    base_dir = Path(path).resolve().parent
    layers = [{"id": n.get("NUMMER"), "name": n.get("NAME"),
               "visible": n.get("SICHTBAR") == "1",
               "printable": n.get("DRUCKEN") == "1",
               "level": int(number(n, "LEVEL")),
               "locked": n.get("EDIT") == "0",
               "text_flow_around": n.get("FLOW") == "1",
               "outline_mode": n.get("OUTL") == "1",
               "opacity": number(n, "TRANS", 1.0),
               "color": n.get("LAYERC")}
              for n in document.findall("LAYERS")]
    layer_names = {layer["id"]: layer["name"] for layer in layers}

    def pages(tag, object_tag, key_of):
        result, origins = [], {}
        for index, node in enumerate(document.findall(tag)):
            guides = {
                key: _lengths(node, attr) for key, attr in
                (("vertical_guides_mm", "VerticalGuides"),
                 ("horizontal_guides_mm", "HorizontalGuides"))
                if node.get(attr, "").strip()}
            page = {**guides, "number": int(number(node, "NUM")) + 1,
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
                           layer_names, raw)
            (result[found[0]]["objects"] if found else orphans).append(item)
        return result, orphans

    page_list, pasteboard = pages("PAGE", "PAGEOBJECT",
                                  lambda n, i: n.get("NUM"))
    masters, _ = pages("MASTERPAGE", "MASTEROBJECT",
                       lambda n, i: n.get("NAM"))
    paragraph_styles, character_styles = _styles(document, raw)

    fonts = {document.get("DFONT")}
    for node in document.iter():
        if node.tag in ("ITEXT", "CHARSTYLE", "STYLE", "DefaultStyle"):
            fonts.add(node.get("FONT"))

    report = {
        "file": Path(path).name,
        "scribus_version": version,
        "properties": {k.lower(): document.get(k) for k in
                       ("TITLE", "AUTHOR", "SUBJECT", "KEYWORDS", "COMMENTS",
                        "PUBLISHER", "DOCDATE", "DOCTYPE", "DOCFORMAT",
                        "DOCIDENT", "DOCSOURCE", "DOCLANGINFO", "DOCRELATION",
                        "DOCCOVER", "DOCRIGHTS", "DOCCONTRIB")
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
            "language": document.get("LANGUAGE"),
            "auto_line_spacing_percent": number(document, "AUTOL"),
            "baseline_grid_pt": number(document, "BASEGRID"),
            "baseline_offset_pt": number(document, "BASEO"),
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
        "inline_objects": [
            {"inline_id": n.get("InID"),
             **_object(n, (0, 0), base_dir, layer_names, raw)}
            for n in document.findall("FRAMEOBJECT")],
        **_document_extras(document, raw),
        "text_included": with_text,
    }
    report["issues"] = checks.issues(report)
    if not with_text:
        for page in report["pages"] + report["master_pages"]:
            _strip(page["objects"])
        _strip(report["pasteboard"])
        _strip(report["inline_objects"])
        for note in report["notes"]:
            note.pop("text")
    return report


def _strip(objects):
    for item in walk(objects):
        item.pop("paragraphs", None)
        item.pop("cells", None)
