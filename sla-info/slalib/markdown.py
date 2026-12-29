"""The Markdown report: Persian headings with Scribus's English terms."""


def _cell(value):
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        value = f"{value:g}"
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def _table(header, rows):
    if not rows:
        return "ندارد."
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(_cell(c) for c in line) + " |"
                     for line in lines)


def _margins(m):
    return f"{m['top']:g} / {m['bottom']:g} / {m['left']:g} / {m['right']:g}"


def _objects(objects, depth=0):
    rows = []
    for item in objects:
        note = []
        if item.get("image"):
            image = item["image"]
            note.append(image["file"] or "empty")
            if image["effective_ppi"]:
                note.append(f"{image['effective_ppi']} ppi")
        if item["type"] == "table":
            note.append(f"{item['rows']}×{item['columns']}")
        if "next_id" in item or "previous_id" in item:
            note.append("Linked frame")
        if item["rotation"]:
            note.append(f"Rotation {item['rotation']:g}°")
        rows.append([("↳ " * depth) + (item["name"] or "—"), item["type"],
                     item["x_mm"], item["y_mm"], item["width_mm"],
                     item["height_mm"], item["layer"], ", ".join(note)])
        rows += _objects(item.get("children", []), depth + 1)
    return rows


def _content(report):
    """Stories and tables in page order; each linked story appears once."""
    from .extract import walk

    places = [(f"Page {p['number']}", p["objects"]) for p in report["pages"]]
    places += [(f"Master Page {p['name']}", p["objects"])
               for p in report["master_pages"]]
    places.append(("Pasteboard", report["pasteboard"]))
    names = {item["id"]: item["name"] for _, objects in places
             for item in walk(objects)}
    by_id = {item["id"]: item for _, objects in places
             for item in walk(objects)}

    out = []
    for label, objects in places:
        for item in walk(objects):
            if item.get("paragraphs"):
                chain, following = [item["name"]], item.get("next_id")
                seen = {item["id"]}
                while following in names and following not in seen:
                    seen.add(following)
                    chain.append(names[following])
                    following = by_id[following].get("next_id")
                out += [f"### {label}: {' → '.join(chain)}", ""]
                for p in item["paragraphs"]:
                    out += [f"`[{p['style'] or 'Default'}]` {p['text']}", ""]
            elif item.get("cells") is not None:
                grid = [[""] * item["columns"] for _ in range(item["rows"])]
                for cell in item["cells"]:
                    grid[cell["row"]][cell["column"]] = cell["text"]
                header = [f"C{n}" for n in range(1, item["columns"] + 1)]
                out += [f"### {label}: {item['name']} (Table)", "",
                        _table(header, grid), ""]
    return out


def render(report):
    out = [f"# گزارش سند Scribus: {report['file']}", ""]

    def section(title, body):
        out.extend([f"## {title}", "", body, ""])

    setup = report["setup"]
    out += [f"Scribus {report['scribus_version']}، {len(report['pages'])} صفحه. "
            "مختصات و اندازه‌ها به mm و نسبت به گوشهٔ بالا-چپ هر صفحه‌اند. "
            "Text Overflow از روی فایل قابل تشخیص نیست.", ""]

    rows = [["Page Size", f"{setup['page_size']}: {setup['width_mm']:g} × {setup['height_mm']:g} mm"],
            ["Margins (Top / Bottom / Left / Right)", _margins(setup["margins_mm"])],
            ["Bleed (Top / Bottom / Left / Right)", _margins(setup["bleed_mm"])],
            ["Facing Pages", setup["facing_pages"]],
            ["First Page Number", setup["first_page_number"]],
            ["Default Font", f"{setup['default_font']}, {setup['default_font_size_pt']:g}pt"],
            *[[k.title(), v] for k, v in report["properties"].items()]]
    section("مشخصات (Document Setup)", _table(["Setting", "Value"], rows))
    section("لایه‌ها (Layers)", _table(
        ["Name", "Visible", "Printable"],
        [[x["name"], x["visible"], x["printable"]] for x in report["layers"]]))

    header = ["Name", "Type", "X", "Y", "W", "H", "Layer", "Notes"]
    for title, pages, label in (
            ("Master Pages", report["master_pages"], lambda p: p["name"]),
            ("صفحه‌ها (Pages)", report["pages"],
             lambda p: f"Page {p['number']} (Master: {p['master_page'] or '—'})")):
        body = "\n\n".join(
            f"### {label(p)}\n\n" + _table(header, _objects(p["objects"]))
            for p in pages)
        section(title, body or "ندارد.")
    if report["pasteboard"]:
        section("Pasteboard", _table(header, _objects(report["pasteboard"])))

    if report["text_included"]:
        section("متن (Content)", "\n".join(_content(report)).strip() or "ندارد.")

    section("Paragraph Styles", _table(
        ["Name", "Parent", "Font", "Size", "Color", "Alignment", "Direction",
         "Line Spacing", "Space Above / Below", "Indent / First Line"],
        [[s["name"], s["parent"], s["font"], s["size_pt"], s["color"],
          s["alignment"], s["direction"],
          s["line_spacing_pt"] or s["line_spacing_mode"],
          f"{s['space_above_pt']:g} / {s['space_below_pt']:g}",
          f"{s['indent_pt']:g} / {s['first_line_indent_pt']:g}"]
         for s in report["paragraph_styles"]]))
    section("Character Styles", _table(
        ["Name", "Parent", "Font", "Size", "Color"],
        [[s["name"], s["parent"], s["font"], s["size_pt"], s["color"]]
         for s in report["character_styles"]]))
    section("Fonts", "، ".join(report["fonts"]) or "ندارد.")
    section("Colors", _table(
        ["Name", "Space", "Values", "Spot"],
        [[c["name"], c["space"],
          " ".join(f"{k}={v:g}" for k, v in c["values"].items()), c["spot"]]
         for c in report["colors"]]))
    section("ایرادها (Issues)", _table(
        ["Priority", "Where", "Issue"],
        [[i["priority"], i["where"], i["problem"]] for i in report["issues"]]))
    return "\n".join(out).rstrip() + "\n"
