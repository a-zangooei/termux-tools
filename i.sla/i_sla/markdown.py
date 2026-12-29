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


TRAITS = ("fill", "fill_shade", "fill_transparency", "line_color",
          "line_width_pt", "line_style", "text_flow", "table_style",
          "merged_areas", "shape", "corner_radius_mm")
FLAGS = ("locked", "size_locked", "non_printing", "flipped_horizontal",
         "flipped_vertical", "soft_shadow")


def _traits(item):
    notes = [f"{key}={item[key]:g}" if isinstance(item[key], float)
             else f"{key}={item[key]}" for key in TRAITS if item.get(key)]
    notes += [key for key in FLAGS if item.get(key)]
    if item.get("columns", 1) > 1 and item["type"] == "text":
        notes.append(f"{item['columns']} columns, gap {item['column_gap_mm']:g}mm")
    if item.get("vertical_align", "Top") != "Top":
        notes.append(f"Vertical align {item['vertical_align']}")
    link = item.get("annotation")
    if link is not None:
        notes.append("Annotation: " + (link.get("url") or link.get("action")
                                       or f"page index {link.get('target_page_index', '?')}"))
    return notes


def _objects(objects, depth=0):
    rows = []
    for item in objects:
        note = []
        if item.get("image"):
            image = item["image"]
            note.append(image["file"] or "empty")
            note.append(f"Scaling: {image['scaling']}"
                        + (", keep proportions" if image["keep_proportions"]
                           else ""))
            if any(image["offset_mm"]):
                note.append("Offset {:g}, {:g}mm".format(*image["offset_mm"]))
            if image["effective_ppi"]:
                note.append(f"{image['effective_ppi']} ppi")
        if item["type"] == "table":
            note.append(f"{item['rows']}×{item['columns']}")
        if any(item.get("text_distances_mm", {}).values()):
            note.append("Text distances (T/B/L/R) "
                        + _margins(item["text_distances_mm"]) + "mm")
        if "next_id" in item or "previous_id" in item:
            note.append("Linked frame")
        if item["rotation"]:
            note.append(f"Rotation {item['rotation']:g}°")
        note += _traits(item)
        rows.append([("↳ " * depth) + (item["name"] or "—"), item["type"],
                     item["x_mm"], item["y_mm"], item["width_mm"],
                     item["height_mm"], item["layer"], ", ".join(note)])
        rows += _objects(item.get("children", []), depth + 1)
    return rows


def _paragraph(p):
    """The text, then whatever was formatted directly on it."""
    lines = [f"`[{p['style'] or 'Default'}]` {p['text']}"]
    own = p["paragraph_formatting"]
    if own:
        lines.append("- Paragraph: " + ", ".join(
            f"{k}={_cell(v)}" for k, v in own.items()))
    for run in p["local_formatting"]:
        extra = ", ".join(f"{k}={v}" for k, v in run.items() if k != "text")
        label = "همهٔ متن" if run["text"] == p["text"] else f"«{run['text']}»"
        lines.append(f"- {label}: {extra}")
    return lines + [""] if len(lines) == 1 else [lines[0], "", *lines[1:], ""]


def _content(report):
    """Stories and tables in page order; each linked story appears once."""
    from .extract import walk

    places = [(f"Page {p['number']}", p["objects"]) for p in report["pages"]]
    places += [(f"Master Page {p['name']}", p["objects"])
               for p in report["master_pages"]]
    places.append(("Pasteboard", report["pasteboard"]))
    places.append(("Inline", report["inline_objects"]))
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
                    out += _paragraph(p)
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
            ["Language", setup["language"]],
            ["Auto Line Spacing", f"{setup['auto_line_spacing_percent']:g}%"],
            ["Baseline Grid / Offset (pt)", f"{setup['baseline_grid_pt']:g} / {setup['baseline_offset_pt']:g}"],
            *[[k.title(), v] for k, v in report["properties"].items()]]
    section("مشخصات (Document Setup)", _table(["Setting", "Value"], rows))
    section("لایه‌ها (Layers)", _table(
        ["Name", "Visible", "Printable", "Locked", "Text Flow", "Outline",
         "Opacity", "Color"],
        [[x["name"], x["visible"], x["printable"], x["locked"],
          x["text_flow_around"], x["outline_mode"], x["opacity"], x["color"]]
         for x in report["layers"]]))

    header = ["Name", "Type", "X", "Y", "W", "H", "Layer", "Notes"]
    out += ["ترتیب ردیف‌های هر جدول همان ترتیب اشیا در فایل است "
            "(روی هم قرار گرفتن در هر Layer، از زیر به رو).", ""]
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

    if report["inline_objects"]:
        section("Inline Objects", _table(header, _objects(report["inline_objects"])))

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
    extras = [[s["name"], ", ".join(
        f"{k}={s[k]}" for k in ("drop_cap_lines", "bullet", "numbering",
                                "keep_together", "keep_with_next",
                                "tab_stops_mm") if k in s)]
        for s in report["paragraph_styles"]]
    extras = [row for row in extras if row[1]]
    if extras:
        section("Paragraph Effects & Tabs", _table(["Style", "Options"], extras))
    for key, title in (("table_styles", "Table Styles"),
                       ("cell_styles", "Cell Styles"),
                       ("line_styles", "Line Styles"),
                       ("gradients", "Gradients"), ("patterns", "Patterns")):
        if report[key]:
            section(title, "، ".join(report[key]))
    guides = [[p["number"], p.get("vertical_guides_mm"),
               p.get("horizontal_guides_mm")] for p in report["pages"]
              if "vertical_guides_mm" in p or "horizontal_guides_mm" in p]
    if guides:
        section("Guides (mm)", _table(["Page", "Vertical", "Horizontal"], guides))
    if report["bookmarks"]:
        section("Bookmarks", _table(["Title", "Object ID"], [
            [b["title"], b["object_id"]] for b in report["bookmarks"]]))
    if report["sections"]:
        section("Sections (Page numbering)", _table(
            ["Name", "From", "To", "Type", "Start"],
            [[x.get("Name"), x.get("From"), x.get("To"), x.get("Type"),
              x.get("Start")] for x in report["sections"]]))
    if report["notes"]:
        section("Footnotes & Endnotes", _table(["Mark", "Style", "Text"], [
            [n["mark"], n["style"], n.get("text")] for n in report["notes"]]))
    if report["pdf_export"]:
        section("PDF Export Settings", _table(
            ["Setting", "Value"],
            [[k, {"13": "PDF 1.3", "14": "PDF 1.4", "15": "PDF 1.5",
                  "16": "PDF 1.6"}.get(v, v) if k == "Version" else v]
             for k, v in report["pdf_export"].items()]))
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
