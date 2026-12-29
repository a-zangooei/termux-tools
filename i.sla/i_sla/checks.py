"""Likely problems in a document."""

MIN_PPI = 150


def issues(report):
    from .extract import walk  # extract imports this module

    found, used = [], set()

    def add(priority, where, problem):
        found.append({"priority": priority, "where": where,
                      "problem": problem})

    places = [(f"Page {p['number']}", p) for p in report["pages"]]
    places += [(f"Master {p['name']}", p) for p in report["master_pages"]]
    hidden = {layer["name"] for layer in report["layers"]
              if not (layer["visible"] and layer["printable"])}

    for label, page in places:
        for item in walk(page["objects"]):
            where = f"{label}: {item['name']}"
            if item["layer"] in hidden:
                add("Low", where, "روی Layer پنهان یا غیرقابل چاپ است")
            image = item.get("image")
            if image:
                if not image["file"] and not image["embedded"]:
                    add("Low", where, "Image Frame خالی است")
                elif not image["found"]:
                    add("High", where, f"فایل تصویر پیدا نشد: `{image['file']}`")
                if image["effective_ppi"] and image["effective_ppi"] < MIN_PPI:
                    add("Medium", where, "Effective PPI پایین است: "
                        f"{image['effective_ppi']}")
                if image["distorted"]:
                    add("Medium", where, "مقیاس X و Y تصویر برابر نیست")
            if item["type"] == "text" and not item["paragraphs"] \
                    and "previous_id" not in item and "next_id" not in item:
                add("Low", where, "Text Frame خالی است")
            for paragraph in item.get("paragraphs", []):
                used.add(paragraph["style"])
            right, bottom = (item["x_mm"] + item["width_mm"],
                             item["y_mm"] + item["height_mm"])
            if right <= 0 or bottom <= 0 or item["x_mm"] >= page["width_mm"] \
                    or item["y_mm"] >= page["height_mm"]:
                add("Medium", where, "کاملاً بیرون از صفحه است")

    used |= {s["parent"] for s in report["paragraph_styles"]}
    unused = [s["name"] for s in report["paragraph_styles"]
              if s["name"] not in used
              and not s["name"].startswith("Default ")]
    if unused:
        add("Low", "Styles", "Paragraph Style بدون استفاده: "
            + "، ".join(f"`{n}`" for n in unused))
    if report["pasteboard"]:
        add("Low", "Pasteboard", f"{len(report['pasteboard'])} شیء خارج از صفحه‌ها")

    order = ["High", "Medium", "Low"]
    return sorted(found, key=lambda i: order.index(i["priority"]))
