"""Likely problems and a readiness checklist, mainly for Persian templates."""

HIGH, MEDIUM, LOW = "High", "Medium", "Low"


def _headings(report):
    """Paragraph styles with an outline level used in the body or gallery."""
    used = {p["style"] for p in report["content"]["paragraphs"]}
    return [s for s in report["styles"]
            if s["type"] == "paragraph" and s["paragraph"].get("outline_level")
            and (s["custom"] or s["id"] in used)]


def _names(styles):
    return "، ".join(f"`{s['name']}`" for s in styles)


def issues(report):
    found = []

    def add(priority, problem, effect, fix):
        found.append({"priority": priority, "problem": problem,
                      "effect": effect, "fix": fix})

    partial = [f for f in report["embedded_fonts"] if f["missing_persian"]]
    if partial:
        detail = "؛ ".join(
            f"{f['font']} {f['variant']}: {' '.join(c for c in f['missing_persian'] if c.strip()) or 'ZWNJ'}"
            for f in partial)
        add(HIGH, f"Embedded Font همهٔ نویسه‌های فارسی را ندارد ({detail})",
            "روی دستگاه بدون این فونت، متن تازه با فونت دیگری دیده می‌شود",
            "گزینهٔ Embed only the characters used را خاموش کنید")

    headings = _headings(report)
    no_next = [s for s in headings if not s["next"]]
    if no_next:
        add(HIGH, f"Next style (Style for following paragraph) ندارند: {_names(no_next)}",
            "بعد از Enter، Heading دوباره Heading می‌شود",
            "Style for following paragraph = Body Text")

    by_id = {s["id"]: s for s in report["styles"]}
    mismatched = []
    for style in report["styles"]:
        link = by_id.get(style["linked"])
        if style["type"] == "paragraph" and style["custom"] and link:
            keys = ("font_cs", "font_latin", "color")
            if any(style["run"].get(k) != link["run"].get(k)
                   and link["run"].get(k) for k in keys):
                mismatched.append(link)
    if mismatched:
        add(HIGH, f"Linked Character Style ناهماهنگ است: {_names(mismatched)}",
            "اعمال Heading روی بخشی از سطر، Font یا Color دیگری می‌دهد",
            "Font و Color را مثل Paragraph Style کنید")

    auto = [s for s in report["styles"] if s["auto_update"]]
    if auto:
        add(MEDIUM, f"Automatically update روشن است: {_names(auto)}",
            "هر Direct Formatting کل Style را تغییر می‌دهد", "خاموشش کنید")

    looks = {}
    for style in headings:
        key = (style["run"].get("size_cs"), style["run"].get("bold_cs"),
               style["run"].get("color"), style["paragraph"].get("alignment"))
        looks.setdefault(key, []).append(style)
    for same in looks.values():
        if len(same) > 1:
            add(MEDIUM, f"ظاهر یکسان: {_names(same)}",
                "Heading Hierarchy دیده نمی‌شود", "Font size یا Weight را متفاوت کنید")

    loose = [s for s in headings if not s["paragraph"].get("keep_next")]
    if loose:
        add(MEDIUM, f"Keep with next ندارند: {_names(loose)}",
            "Heading ممکن است تنها در پایین صفحه بماند", "روشنش کنید")

    default = report["defaults"]["run"]
    used = {p["style"] for p in report["content"]["paragraphs"]}
    mixed = [s for s in report["styles"]
             if s["type"] == "paragraph" and s["id"] in used
             and s["run"].get("font_latin") != default.get("font_latin")]
    if mixed:
        add(MEDIUM, f"Latin Font با Document Defaults فرق دارد: {_names(mixed)}",
            "متن Latin ناهماهنگ دیده می‌شود", "Latin Font را یکسان کنید")

    cs = default.get("font_cs")
    themed = [s for s in report["styles"]
              if s["type"] == "paragraph" and s["run"].get("font_cs_theme")
              and s["run"].get("font_cs") != cs]
    if themed and cs:
        add(MEDIUM, f"Theme Font دارند: {_names(themed)}",
            "متن Complex Script با Font دیگری دیده می‌شود",
            f"Theme Fonts سفارشی با {cs} بسازید")

    bidi = report["language"]["bidi"]
    if bidi and bidi != "fa-IR":
        add(LOW, f"Bidi Language روی `{bidi}` است",
            "Spell Checker و رفتارهای زبانی مناسب فارسی نیست", "`fa-IR`")

    rtl = report["defaults"]["paragraph"].get("rtl")
    for number, section in enumerate(report["sections"], 1):
        if rtl and not section["rtl"]:
            add(LOW, f"Section {number} راست‌به‌چپ نیست",
                "Columns و Gutter چپ‌به‌راست چیده می‌شوند",
                "Section direction = Right-to-left")
        margins = section["margins_mm"]
        for side, edge in (("header", "top"), ("footer", "bottom")):
            if None not in (margins[side], margins[edge]) \
                    and margins[side] >= margins[edge]:
                add(LOW, f"Section {number}: {side} distance از {edge} margin کمتر نیست",
                    "با افزودن آن، متن جابه‌جا می‌شود", "فاصله‌ها را متناسب کنید")
        a4 = (210.0, 297.0)
        size = (section["width_mm"], section["height_mm"])
        if section["paper_code"] == "9" and None not in size and any(
                abs(x - y) > 1 for x, y in zip(sorted(size), a4)):
            add(LOW, f"Section {number}: Paper code برابر A4 است ولی اندازه فرق دارد",
                "احتمال کاغذ نادرست در چاپ", "Paper size = Custom")

    order = [HIGH, MEDIUM, LOW]
    return sorted(found, key=lambda i: order.index(i["priority"]))


def checklist(report):
    """[{item, done}] detected from the file itself."""
    used_names = {s["name"].lower() for s in report["styles"]}
    custom = [s for s in report["styles"] if s["custom"]]
    sections = report["sections"]

    def has(*names):
        return any(n in used_names for n in names)

    levels = {s["paragraph"].get("outline_level") for s in report["styles"]
              if s["type"] == "paragraph"}
    embedded = report["embedded_fonts"]
    items = [
        ("ذخیره به صورت Template (.dotx)", report["is_template"]),
        ("Page Size و Margins", any(s["width_mm"] for s in sections)),
        ("Default Font و Right-to-left", bool(report["defaults"]["run"].get("font_cs"))
         and bool(report["defaults"]["paragraph"].get("rtl"))),
        ("Bidi Language = fa-IR", report["language"]["bidi"] == "fa-IR"),
        ("Document Properties (Title و Keywords)",
         bool(report["properties"].get("title")
              and report["properties"].get("keywords"))),
        ("Full Font Embedding", bool(embedded)
         and not report["settings"]["subset_fonts"]),
        ("Heading 1 تا 3 (Outline Level)", {1, 2, 3} <= levels),
        ("Bullets & Numbering", bool(report["numbering"])),
        ("Custom Table Style", any(s["type"] == "table" for s in custom)),
        ("Caption", has("caption")),
        ("TOC 1 و TOC Heading", has("toc 1") and has("toc heading")),
        ("Footnote Text و Reference",
         has("footnote text") and has("footnote reference")),
        ("Hyperlink", has("hyperlink")),
        ("Header / Footer",
         any(s["headers"] or s["footers"] for s in sections)),
        ("Page Number", any("PAGE" in part["fields"] for s in sections
                            for part in s["headers"] + s["footers"])),
        ("Content Control", report["content"]["content_controls"] > 0),
    ]
    return [{"item": item, "done": bool(done)} for item, done in items]
