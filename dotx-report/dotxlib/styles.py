"""Styles with their effective (inherited) properties."""

from .ooxml import NS, attr, mm, points, toggle, val

SIDES = ("top", "left", "bottom", "right", "start", "end", "between", "bar")


def theme_fonts(theme, bidi_script="Arab"):
    """{'major'/'minor': {'latin': name, 'cs': name}}"""
    result = {}
    for kind in ("major", "minor"):
        node = theme.find(f".//a:{kind}Font", NS)
        latin = cs = ""
        if node is not None:
            latin = (node.find("a:latin", NS).get("typeface", "")
                     if node.find("a:latin", NS) is not None else "")
            cs = (node.find("a:cs", NS).get("typeface", "")
                  if node.find("a:cs", NS) is not None else "")
            if not cs:
                for font in node.findall("a:font", NS):
                    if font.get("script") == bidi_script:
                        cs = font.get("typeface", "")
        result[kind] = {"latin": latin, "cs": cs}
    return result


def run_properties(rpr, theme):
    """Only the properties that this w:rPr sets."""
    out = {}
    if rpr is None:
        return out
    fonts = rpr.find("w:rFonts", NS)
    for key, explicit, themed, script in (
            ("font_latin", "ascii", "asciiTheme", "latin"),
            ("font_cs", "cs", "cstheme", "cs")):
        reference = attr(fonts, themed)
        if reference:
            kind = "major" if reference.startswith("major") else "minor"
            out[key] = theme.get(kind, {}).get(script) or None
            out[key + "_theme"] = True
        elif attr(fonts, explicit):
            out[key] = attr(fonts, explicit)
            out[key + "_theme"] = False
    for key, tag in (("size", "sz"), ("size_cs", "szCs")):
        if val(rpr, f"w:{tag}"):
            out[key] = int(val(rpr, f"w:{tag}")) / 2
    for key, tag in (("bold", "b"), ("bold_cs", "bCs"), ("italic", "i"),
                     ("italic_cs", "iCs"), ("small_caps", "smallCaps")):
        state = toggle(rpr, f"w:{tag}")
        if state is not None:
            out[key] = state
    color = val(rpr, "w:color")
    if color:
        out["color"] = color
    if val(rpr, "w:u"):
        out["underline"] = val(rpr, "w:u")
    if val(rpr, "w:spacing"):
        out["character_spacing_pt"] = points(val(rpr, "w:spacing"))
    if val(rpr, "w:kern"):
        out["kerning_from_pt"] = int(val(rpr, "w:kern")) / 2
    shade = attr(rpr.find("w:shd", NS), "fill")
    if shade:
        out["shading"] = shade
    return out


def paragraph_properties(ppr):
    """Only the properties that this w:pPr sets."""
    out = {}
    if ppr is None:
        return out
    if val(ppr, "w:jc"):
        out["alignment"] = val(ppr, "w:jc")
    spacing = ppr.find("w:spacing", NS)
    for key, name in (("space_before_pt", "before"), ("space_after_pt", "after")):
        if attr(spacing, name) is not None:
            out[key] = points(attr(spacing, name))
    line = attr(spacing, "line")
    if line:
        if attr(spacing, "lineRule") in (None, "auto"):
            out["line_spacing"] = round(int(line) / 240, 2)
        else:
            out["line_spacing"] = f"{points(line)}pt"
    ind = ppr.find("w:ind", NS)
    for key, names in (("indent_start_mm", ("start", "left")),
                       ("indent_end_mm", ("end", "right")),
                       ("first_line_mm", ("firstLine",)),
                       ("hanging_mm", ("hanging",))):
        for name in names:
            if attr(ind, name) is not None:
                out[key] = mm(attr(ind, name))
                break
    for key, tag in (("keep_next", "keepNext"), ("keep_lines", "keepLines"),
                     ("widow_control", "widowControl"), ("rtl", "bidi"),
                     ("page_break_before", "pageBreakBefore")):
        state = toggle(ppr, f"w:{tag}")
        if state is not None:
            out[key] = state
    if val(ppr, "w:outlineLvl") is not None:
        level = int(val(ppr, "w:outlineLvl"))
        out["outline_level"] = level + 1 if level < 9 else None
    if val(ppr, "w:numPr/w:numId"):
        out["numbering_id"] = val(ppr, "w:numPr/w:numId")
    borders = ppr.find("w:pBdr", NS)
    if borders is not None:
        out["borders"] = [
            {"side": side, "style": attr(node, "val"),
             "size_pt": int(attr(node, "sz") or 0) / 8}
            for side in SIDES
            for node in [borders.find(f"w:{side}", NS)]
            if node is not None and attr(node, "val") not in ("nil", "none")]
    shade = attr(ppr.find("w:shd", NS), "fill")
    if shade:
        out["shading"] = shade
    return out


def collect(styles_root, theme):
    """Return (defaults, styles, latent_count)."""
    defaults = {
        "paragraph": paragraph_properties(
            styles_root.find("w:docDefaults/w:pPrDefault/w:pPr", NS)),
        "run": run_properties(
            styles_root.find("w:docDefaults/w:rPrDefault/w:rPr", NS), theme),
    }
    raw = {attr(s, "styleId"): s
           for s in styles_root.findall("w:style", NS)}

    def chain(style_id):
        seen = []
        while style_id in raw and style_id not in seen:
            seen.append(style_id)
            style_id = val(raw[style_id], "w:basedOn")
        return [raw[i] for i in reversed(seen)]

    styles = []
    for style_id, node in raw.items():
        kind = attr(node, "type")
        paragraph, run = {}, {}
        if kind == "paragraph":
            paragraph.update(defaults["paragraph"])
        if kind in ("paragraph", "character"):
            run.update(defaults["run"] if kind == "paragraph" else {})
        for level in chain(style_id):
            paragraph.update(paragraph_properties(level.find("w:pPr", NS)))
            run.update(run_properties(level.find("w:rPr", NS), theme))
        own_run = run_properties(node.find("w:rPr", NS), theme)
        styles.append({
            "id": style_id,
            "name": val(node, "w:name") or style_id,
            "type": kind,
            "custom": attr(node, "customStyle") in ("1", "true"),
            "default": attr(node, "default") in ("1", "true"),
            "based_on": val(node, "w:basedOn"),
            "next": val(node, "w:next"),
            "linked": val(node, "w:link"),
            "quick_style": bool(toggle(node, "w:qFormat")),
            "auto_update": bool(toggle(node, "w:autoRedefine")),
            "hidden": bool(toggle(node, "w:semiHidden")),
            "paragraph": paragraph,
            "run": run,
            "own_run": own_run,
        })
    latent = len(styles_root.findall("w:latentStyles/w:lsdException", NS))
    return defaults, styles, latent
