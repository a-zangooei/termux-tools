"""The human-readable report: Persian text with Word's English terms."""

YES, NO = "Yes", "No"
ALIGN = {"left": "Start", "start": "Start", "center": "Center",
         "right": "End", "end": "End", "both": "Justified",
         "distribute": "Distributed", None: "Default"}
SETTINGS = {
    "compatibility_mode": "Compatibility Mode", "zoom_percent": "Zoom (%)",
    "embed_fonts": "Embed TrueType fonts",
    "subset_fonts": "Embed only the characters used (Subset)",
    "default_tab_mm": "Default Tab Stop (mm)",
    "decimal_symbol": "Decimal Symbol", "list_separator": "List Separator",
    "track_changes": "Track Changes", "protection": "Document Protection",
    "update_fields_on_open": "Update Fields on Open",
    "even_odd_headers": "Different Odd & Even Pages",
    "auto_hyphenation": "Automatic Hyphenation",
}
ROLES = {
    "content_types": "Content Types", "document": "Main Document",
    "styles": "Styles", "settings": "Settings", "theme": "Theme",
    "font_table": "Font Table", "numbering": "Numbering",
    "web": "Web Settings", "footnotes": "Footnotes", "endnotes": "Endnotes",
    "comments": "Comments", "macros": "VBA Macros",
    "building_blocks": "Building Blocks (Glossary)",
}


def _cell(value):
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return YES if value else NO
    return str(value).replace("|", "\\|").replace("\n", " ")


def _table(header, rows):
    if not rows:
        return "ندارد."
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(_cell(c) for c in line) + " |"
                     for line in lines)


def _num(value):
    return f"{value:g}" if isinstance(value, (int, float)) else "—"


def _describe(style):
    """Table cells for one paragraph style."""
    run, par = style["run"], style["paragraph"]
    size = f"{_num(run.get('size_cs'))}pt"
    if run.get("size") != run.get("size_cs"):
        size = f"{_num(run.get('size'))} / {size}"
    weight = " Bold" if run.get("bold_cs") or run.get("bold") else ""
    italic = " Italic" if run.get("italic_cs") or run.get("italic") else ""
    color = f", `{run['color']}`" if run.get("color") not in (None, "auto") else ""
    extra = []
    if par.get("first_line_mm"):
        extra.append(f"First line indent {_num(par['first_line_mm'])}mm")
    if par.get("indent_start_mm"):
        extra.append(f"Indent {_num(par['indent_start_mm'])}mm")
    for border in par.get("borders", []):
        extra.append(f"Border {border['side']} ({border['style']} "
                     f"{_num(border['size_pt'])}pt)")
    if par.get("shading") not in (None, "auto"):
        extra.append(f"Shading `{par['shading']}`")
    if par.get("keep_next"):
        extra.append("Keep with next")
    return [
        f"{style['name']} (`{style['id']}`)", style["based_on"],
        style["next"], f"{_cell(run.get('font_cs'))} / {_cell(run.get('font_latin'))}",
        size + weight + italic + color, ALIGN.get(par.get("alignment"), par.get("alignment")),
        f"{_num(par.get('space_before_pt', 0))} / {_num(par.get('space_after_pt', 0))}pt",
        par.get("line_spacing"), par.get("outline_level") or "Body Text",
        ", ".join(extra),
    ]


PARAGRAPH_HEADER = [
    "Style (ID)", "Based on", "Next style", "Font (Complex / Latin)",
    "Size & Weight", "Alignment", "Space Before / After", "Line Spacing",
    "Outline Level", "Other"]


def render(report):
    out = [f"# گزارش قالب {report['file']}", ""]

    def section(title, body, level=2):
        out.extend([f"{'#' * level} {title}", "", body, ""])

    styles = report["styles"]
    counts = {}
    for style in styles:
        counts[style["type"]] = counts.get(style["type"], 0) + 1
    kind = "Template" if report["is_template"] else "Document (Template نیست)"
    high = sum(i["priority"] == "High" for i in report["issues"])
    out.extend([f"نوع فایل: {kind}. {len(styles)} Style تعریف‌شده و "
                f"{len(report['issues'])} ایراد احتمالی ({high} مورد با اولویت High).", ""])

    section("ساختار فایل (Package)", _table(["Part", "Role", "Size (bytes)"], [
        [f"`{p['name']}`", ROLES.get(p["role"], ""), p["bytes"]]
        for p in report["parts"]]))
    section("مشخصات فایل (Document Properties)", _table(["Property", "Value"],
                                  list(map(list, report["properties"].items()))))

    for number, s in enumerate(report["sections"], 1):
        m = s["margins_mm"]
        rows = [
            ["Paper Size", f"{_num(s['width_mm'])} × {_num(s['height_mm'])} mm"],
            ["Orientation", s["orientation"].title()],
            ["Margins (Top / Bottom)", f"{_num(m['top'])} / {_num(m['bottom'])} mm"],
            ["Margins (Left / Right)", f"{_num(m['left'])} / {_num(m['right'])} mm"],
            ["Header / Footer distance", f"{_num(m['header'])} / {_num(m['footer'])} mm"],
            ["Gutter", f"{_num(m['gutter'])} mm"], ["Columns", s["columns"]],
            ["Section direction", "Right-to-left" if s["rtl"] else "Left-to-right"],
            ["Different First Page", s["title_page"]],
            ["Page Number Format", s["page_number_format"]],
        ]
        for key, label in (("headers", "Header"), ("footers", "Footer")):
            for part in s[key]:
                content = " ".join(filter(None, [part["text"], *part["fields"]]))
                rows.append([f"{label} ({part['type']})", content or "Empty"])
        title = "تنظیمات صفحه (Page Setup)" + (
            f" (Section {number})" if len(report["sections"]) > 1 else "")
        section(title, _table(["Setting", "Value"], rows))

    run, par = report["defaults"]["run"], report["defaults"]["paragraph"]
    section("پیش‌فرض‌های سند (Document Defaults)", _table(["Property", "Value"], [
        ["Paragraph direction", "Right-to-left" if par.get("rtl") else "Left-to-right / Not set"],
        ["Font (Complex / Latin)", f"{_cell(run.get('font_cs'))} / {_cell(run.get('font_latin'))}"],
        ["Font size (Complex / Latin)", f"{_num(run.get('size_cs'))} / {_num(run.get('size'))} pt"],
        ["Space After", f"{_num(par.get('space_after_pt'))} pt"],
        ["Line Spacing", par.get("line_spacing")],
        ["Kerning from", run.get("kerning_from_pt")],
        ["Language (Latin / Bidi)", f"{_cell(report['language']['latin'])} / {_cell(report['language']['bidi'])}"],
    ]))

    theme = report["theme"]
    rows = [[SETTINGS.get(k, k), v] for k, v in report["settings"].items()]
    rows += [[f"Theme Font ({k.title()})", f"Latin: {_cell(v['latin'])}, Complex Script: {_cell(v['cs'])}"]
             for k, v in theme["fonts"].items()]
    rows += [[f"Theme Color ({k})", f"`{v}`"] for k, v in theme["colors"].items()]
    section("تنظیمات و تم (Settings & Theme)", _table(["Setting", "Value"], rows))

    fonts = "فهرست: " + ("، ".join(report["fonts"]) or "ندارد") + "\n\n"
    fonts += _table(["Embedded Font", "Variant", "Glyph characters", "Missing Persian characters"], [
        [f["font"], f["variant"], f["characters"],
         "Unknown" if f["missing_persian"] is None else
         " ".join("ZWNJ" if c == "\u200c" else c for c in f["missing_persian"]) or "None"]
        for f in report["embedded_fonts"]])
    section("فونت‌ها (Fonts)", fonts)

    names = {"paragraph": "Paragraph", "character": "Character",
             "table": "Table", "numbering": "Numbering"}
    section("استایل‌ها (Styles)", f"{len(styles)} Style تعریف‌شده (" + ", ".join(
        f"{v} {names.get(k, k)}" for k, v in counts.items())
        + f") و {report['latent_styles']} Latent Style.")

    paragraphs = [s for s in styles if s["type"] == "paragraph"]
    for title, custom in (("Custom Paragraph Styles", True),
                          ("Built-in Paragraph Styles", False)):
        section(title, _table(PARAGRAPH_HEADER, [
            _describe(s) for s in paragraphs if s["custom"] is custom]), 3)

    section("Style Behavior", _table(
        ["Style", "Quick Style Gallery", "Automatically update", "Hidden",
         "Linked style"],
        [[s["name"], s["quick_style"], s["auto_update"], s["hidden"], s["linked"]]
         for s in paragraphs]), 3)

    section("Character Styles", _table(
        ["Style (ID)", "Custom", "Own properties", "Linked style"],
        [[f"{s['name']} (`{s['id']}`)", s["custom"],
          ", ".join(f"{k}={v}" for k, v in s["own_run"].items()
                    if not k.endswith("_theme")), s["linked"]]
         for s in styles if s["type"] == "character"]), 3)
    section("Table & List Styles", _table(
        ["Style (ID)", "Type", "Custom", "Based on"],
        [[f"{s['name']} (`{s['id']}`)", names.get(s["type"], s["type"]),
          s["custom"], s["based_on"]]
         for s in styles if s["type"] in ("table", "numbering")]), 3)

    section("فهرست‌ها (Numbering)", _table(
        ["List ID", "Level", "Number Format", "Level Text", "Style"],
        [[item["id"], lv["level"], lv["format"], lv["text"], lv["style"]]
         for item in report["numbering"] for lv in item["levels"]]))

    content = report["content"]
    body = (f"{len(content['paragraphs'])} پاراگراف، {content['tables']} Table، "
            f"{content['images']} Image، {content['content_controls']} Content Control.\n\n")
    body += _table(["Style", "Text"], [
        [p["style"] or "Default", p["text"][:80]] for p in content["paragraphs"][:30]])
    section("محتوای نمونه (Sample Content)", body)

    section("ایرادها و پیشنهادها (Issues)", _table(["Priority", "Issue", "Impact", "Fix"], [
        [i["priority"], i["problem"], i["effect"], i["fix"]]
        for i in report["issues"]]))
    section("چک‌لیست (Checklist)", "علامت‌خورده یعنی در فایل تشخیص داده شد.\n\n" + "\n".join(
        f"- [{'x' if c['done'] else ' '}] {c['item']}" for c in report["checklist"]))
    return "\n".join(out).rstrip() + "\n"
