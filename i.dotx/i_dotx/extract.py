"""Everything known about a template, as one JSON-friendly dict."""

from pathlib import Path

from . import checks, fonts, styles
from .ooxml import NS, R, Package, attr, mm, points, toggle, val

COLORS = ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3",
          "accent4", "accent5", "accent6", "hlink", "folHlink")
ROLES = {
    "[Content_Types].xml": "content_types",
    "word/document.xml": "document", "word/styles.xml": "styles",
    "word/settings.xml": "settings", "word/theme/theme1.xml": "theme",
    "word/fontTable.xml": "font_table", "word/numbering.xml": "numbering",
    "word/webSettings.xml": "web", "word/footnotes.xml": "footnotes",
    "word/endnotes.xml": "endnotes", "word/comments.xml": "comments",
    "word/vbaProject.bin": "macros",
    "word/glossary/document.xml": "building_blocks",
}


def _text(node):
    return "".join(t.text or "" for t in node.iter()
                   if t.tag.endswith("}t"))


def _on(node):
    return node is not None and attr(node, "val") not in ("0", "false", "off")


def _sections(document, package):
    rels = {rel.get("Id"): "word/" + rel.get("Target").lstrip("/")
            for rel in package.xml("word/_rels/document.xml.rels")}
    result = []
    for sect in document.iter():
        if not sect.tag.endswith("}sectPr"):
            continue
        size = sect.find("w:pgSz", NS)
        margin = sect.find("w:pgMar", NS)
        columns = sect.find("w:cols", NS)
        item = {
            "width_mm": mm(attr(size, "w")), "height_mm": mm(attr(size, "h")),
            "orientation": attr(size, "orient") or "portrait",
            "paper_code": attr(size, "code"),
            "margins_mm": {side: mm(attr(margin, side))
                           for side in ("top", "bottom", "left", "right",
                                        "header", "footer", "gutter")},
            "columns": int(attr(columns, "num") or 1),
            "rtl": _on(sect.find("w:bidi", NS)),
            "title_page": _on(sect.find("w:titlePg", NS)),
            "page_number_format": attr(sect.find("w:pgNumType", NS), "fmt"),
            "headers": [], "footers": [],
        }
        for tag, key in (("headerReference", "headers"),
                         ("footerReference", "footers")):
            for ref in sect.findall(f"w:{tag}", NS):
                part = package.xml(rels.get(attr(ref, "id", R), ""))
                fields = [i.text.split()[0] for i in part.iter()
                          if i.tag.endswith("}instrText") and i.text
                          and i.text.split()]
                fields += [attr(f, "instr").split()[0]
                           for f in part.findall(".//w:fldSimple", NS)
                           if (attr(f, "instr") or "").split()]
                item[key].append({"type": attr(ref, "type"),
                                  "text": _text(part).strip(),
                                  "fields": fields})
        result.append(item)
    return result


def _theme(theme):
    colors = {}
    scheme = theme.find(".//a:clrScheme", NS)
    for name in COLORS:
        node = None if scheme is None else scheme.find(f"a:{name}", NS)
        if node is not None and len(node):
            colors[name] = node[0].get("lastClr") or node[0].get("val")
    return colors


def _numbering(root):
    abstract = {attr(a, "abstractNumId"): a
                for a in root.findall("w:abstractNum", NS)}
    lists = []
    for num in root.findall("w:num", NS):
        source = abstract.get(val(num, "w:abstractNumId"))
        if source is None:
            continue
        lists.append({"id": attr(num, "numId"), "levels": [
            {"level": int(attr(level, "ilvl")) + 1,
             "format": val(level, "w:numFmt"),
             "text": val(level, "w:lvlText"),
             "style": val(level, "w:pStyle")}
            for level in source.findall("w:lvl", NS)]})
    return lists


def extract(path):
    package = Package(path)
    document = package.xml("word/document.xml")
    if "word/styles.xml" not in package.names:
        raise ValueError("not a Word document or template")
    settings = package.xml("word/settings.xml")
    theme_root = package.xml("word/theme/theme1.xml")
    theme_fonts = styles.theme_fonts(theme_root)
    styles_root = package.xml("word/styles.xml")
    defaults, all_styles, latent = styles.collect(styles_root, theme_fonts)
    types = package.bytes("[Content_Types].xml") or b""
    language = styles_root.find(
        "w:docDefaults/w:rPrDefault/w:rPr/w:lang", NS)

    properties = {}
    for part in ("docProps/core.xml", "docProps/app.xml"):
        for node in package.xml(part):
            key = node.tag.split("}")[-1]
            if key in ("title", "subject", "creator", "keywords", "description",
                       "lastModifiedBy", "created", "modified", "category",
                       "Application"):
                properties[key] = (node.text or "").strip()

    paragraphs = [
        {"style": val(p, "w:pPr/w:pStyle"), "text": _text(p)}
        for p in document.findall("w:body//w:p", NS)]
    protection = settings.find("w:documentProtection", NS)

    report = {
        "file": Path(path).name,
        "is_template": b"template.main" in types
        or b"macroEnabledTemplate.main" in types,
        "parts": [{"name": n, "role": ROLES.get(n, ""),
                   "bytes": package.zip.getinfo(n).file_size}
                  for n in package.names],
        "properties": properties,
        "sections": _sections(document, package),
        "defaults": defaults,
        "language": {"latin": attr(language, "val"),
                     "bidi": attr(language, "bidi")},
        "settings": {
            "compatibility_mode": next(
                (attr(c, "val") for c in
                 settings.findall("w:compat/w:compatSetting", NS)
                 if attr(c, "name") == "compatibilityMode"), None),
            "zoom_percent": attr(settings.find("w:zoom", NS), "percent"),
            "embed_fonts": bool(toggle(settings, "w:embedTrueTypeFonts")),
            "subset_fonts": bool(toggle(settings, "w:saveSubsetFonts")),
            "default_tab_mm": mm(val(settings, "w:defaultTabStop")),
            "decimal_symbol": val(settings, "w:decimalSymbol"),
            "list_separator": val(settings, "w:listSeparator"),
            "track_changes": bool(toggle(settings, "w:trackRevisions")),
            "protection": attr(protection, "edit"),
            "update_fields_on_open": bool(toggle(settings, "w:updateFields")),
            "even_odd_headers": bool(toggle(settings, "w:evenAndOddHeaders")),
            "auto_hyphenation": bool(toggle(settings, "w:autoHyphenation")),
        },
        "theme": {"fonts": theme_fonts, "colors": _theme(theme_root)},
        "fonts": [attr(f, "name") for f in
                  package.xml("word/fontTable.xml").findall("w:font", NS)],
        "embedded_fonts": fonts.embedded(package),
        "styles": all_styles,
        "latent_styles": latent,
        "numbering": _numbering(package.xml("word/numbering.xml")),
        "content": {
            "paragraphs": paragraphs,
            "tables": len(document.findall(".//w:tbl", NS)),
            "images": sum(n.startswith("word/media/") for n in package.names),
            "content_controls": len(document.findall(".//w:sdt", NS)),
        },
    }
    report["issues"] = checks.issues(report)
    report["checklist"] = checks.checklist(report)
    return report
