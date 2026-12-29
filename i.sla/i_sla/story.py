"""Text of a frame or table cell, paragraph by paragraph."""

from .document import CONTROL

SPECIAL = {"tab": "\t", "breakline": "\n", "breakcol": "\n[column break]\n",
           "breakframe": "\n[frame break]\n", "nbhyphen": "\u2011",
           "nbspace": "\u00a0", "zwnbspace": "\u2060", "zwspace": "\u200b"}
VARIABLES = {"pgno": "[page number]", "pgco": "[page count]"}
# ITEXT attributes that are direct (local) formatting
OVERRIDES = {"FONT": "font", "FONTSIZE": "size", "FCOLOR": "color",
             "FEATURES": "features", "CPARENT": "character_style",
             "FSHADE": "shade", "SCOLOR": "stroke_color",
             "BGCOLOR": "background", "KERN": "tracking",
             "SCALEH": "scale_h", "SCALEV": "scale_v",
             "BASEO": "baseline_offset", "LANGUAGE": "language"}
ALIGN = {"0": "Left", "1": "Center", "2": "Right", "3": "Justified",
         "4": "Forced Justified"}
LINE_MODE = {"0": "Fixed", "1": "Automatic", "2": "Baseline Grid"}
# paragraph attributes set directly on the paragraph, not through a style
PARAGRAPH = (("ALIGN", "alignment", ALIGN.get),
             ("DIRECTION", "direction", {"0": "LTR", "1": "RTL"}.get),
             ("LINESPMode", "line_spacing_mode", LINE_MODE.get),
             ("LINESP", "line_spacing_pt", float),
             ("VOR", "space_above_pt", float),
             ("NACH", "space_below_pt", float),
             ("INDENT", "indent_pt", float),
             ("RMARGIN", "right_indent_pt", float),
             ("FIRST", "first_line_indent_pt", float))


def _readable(text):
    text = text.replace(chr(CONTROL + 4), "\t")
    return "".join(c for c in text if not CONTROL <= ord(c) < CONTROL + 32)


def paragraphs(owner):
    """[{style, text, local_formatting}] for a PAGEOBJECT or Cell."""
    story = owner.find("StoryText")
    nodes = list(story if story is not None else owner)
    default, base = None, {}
    for node in nodes:
        if node.tag == "DefaultStyle":
            default, base = node.get("PARENT"), dict(node.attrib)

    result, text, local = [], [], []

    def close(node):
        attributes = {**base, **(node.attrib if node is not None
                                 and node.tag != "ITEXT" else {})}
        style = node.get("PARENT") if node is not None else None
        result.append({"style": style or default, "text": "".join(text),
                       "paragraph_formatting": {
                           name: convert(attributes[key])
                           for key, name, convert in PARAGRAPH
                           if key in attributes},
                       "local_formatting": list(local)})
        text.clear()
        local.clear()

    for node in nodes:
        if node.tag == "ITEXT" and node.get("COBJ") is not None:
            text.append(f"[inline object {node.get('COBJ')}]")
        elif node.tag == "ITEXT" and node.get("Unicode"):
            text.append(_readable(chr(int(node.get("Unicode")))))
        elif node.tag == "MARK":
            text.append(f"[mark: {node.get('label', '')}]")
        elif node.tag == "ITEXT":
            # old files keep paragraph breaks and tabs inside the text
            chunks = node.get("CH", "").replace(
                chr(CONTROL + 13), chr(CONTROL + 5)).split(chr(CONTROL + 5))
            for chunk in chunks[:-1]:
                text.append(_readable(chunk))
                close(node)
            piece = _readable(chunks[-1])
            text.append(piece)
            own = {name: node.get(key) for key, name in OVERRIDES.items()
                   if node.get(key) not in (None, "", "inherit")}
            if own:
                local.append({"text": piece, **own})
        elif node.tag in SPECIAL:
            text.append(SPECIAL[node.tag])
        elif node.tag == "var":
            text.append(VARIABLES.get(node.get("name"), "[variable]"))
        elif node.tag in ("para", "trail"):
            close(node)
    if text:
        close(None)
    # an empty frame still has one empty paragraph
    return [] if all(not p["text"] for p in result) else result
