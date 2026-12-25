"""The human-readable report (Persian Markdown)."""

YES, NO = "بله", "خیر"
ALIGN = {"left": "ابتدای سطر", "start": "ابتدای سطر", "center": "وسط",
         "right": "انتهای سطر", "end": "انتهای سطر", "both": "دوطرفه",
         "distribute": "توزیع‌شده", None: "پیش‌فرض"}
SETTINGS = {
    "compatibility_mode": "حالت سازگاری", "zoom_percent": "بزرگ‌نمایی (٪)",
    "embed_fonts": "جاسازی فونت", "subset_fonts": "فقط نویسه‌های استفاده‌شده",
    "default_tab_mm": "Tab پیش‌فرض (mm)", "decimal_symbol": "جداکنندهٔ اعشار",
    "list_separator": "جداکنندهٔ فهرست", "track_changes": "Track changes",
    "protection": "محافظت سند", "update_fields_on_open": "به‌روزرسانی فیلدها هنگام باز شدن",
    "even_odd_headers": "سرصفحهٔ زوج و فرد متفاوت",
    "auto_hyphenation": "شکستن خودکار واژه",
}
ROLES = {
    "content_types": "نوع محتوا", "document": "متن سند",
    "styles": "استایل‌ها", "settings": "تنظیمات", "theme": "تم",
    "font_table": "فهرست فونت‌ها", "numbering": "شماره‌گذاری و فهرست‌ها",
    "web": "تنظیمات وب", "footnotes": "پاورقی", "endnotes": "پی‌نوشت",
    "comments": "توضیحات (Comments)", "macros": "ماکرو",
    "building_blocks": "Building Blocks",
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
    weight = " ضخیم" if run.get("bold_cs") or run.get("bold") else ""
    italic = " ایتالیک" if run.get("italic_cs") or run.get("italic") else ""
    color = f"، `{run['color']}`" if run.get("color") not in (None, "auto") else ""
    extra = []
    if par.get("first_line_mm"):
        extra.append(f"تورفتگی سطر اول {_num(par['first_line_mm'])}mm")
    if par.get("indent_start_mm"):
        extra.append(f"تورفتگی {_num(par['indent_start_mm'])}mm")
    for border in par.get("borders", []):
        extra.append(f"خط {border['side']} ({border['style']} "
                     f"{_num(border['size_pt'])}pt)")
    if par.get("shading") not in (None, "auto"):
        extra.append(f"زمینه `{par['shading']}`")
    if par.get("keep_next"):
        extra.append("Keep with next")
    return [
        f"{style['name']} (`{style['id']}`)", style["based_on"],
        style["next"], f"{_cell(run.get('font_cs'))} / {_cell(run.get('font_latin'))}",
        size + weight + italic + color, ALIGN.get(par.get("alignment"), par.get("alignment")),
        f"{_num(par.get('space_before_pt', 0))} / {_num(par.get('space_after_pt', 0))}pt",
        par.get("line_spacing"), par.get("outline_level") or "متن",
        "، ".join(extra),
    ]


PARAGRAPH_HEADER = [
    "استایل (شناسه)", "مبنا", "بعدی", "فونت فارسی / لاتین", "اندازه و وزن",
    "تراز", "فاصلهٔ قبل / بعد", "فاصلهٔ سطر", "سطح", "سایر"]


def render(report):
    out = [f"# گزارش قالب {report['file']}", ""]

    def section(title, body, level=2):
        out.extend([f"{'#' * level} {title}", "", body, ""])

    styles = report["styles"]
    counts = {}
    for style in styles:
        counts[style["type"]] = counts.get(style["type"], 0) + 1
    kind = "Template" if report["is_template"] else "سند معمولی (Template نیست)"
    high = sum(i["priority"] == "بالا" for i in report["issues"])
    out.extend([f"نوع فایل: {kind}. {len(styles)} استایل تعریف‌شده و "
                f"{len(report['issues'])} ایراد احتمالی ({high} مورد با اولویت بالا).", ""])

    section("ساختار فایل", _table(["بخش داخل بسته", "نقش", "حجم (بایت)"], [
        [f"`{p['name']}`", ROLES.get(p["role"], ""), p["bytes"]]
        for p in report["parts"]]))
    section("مشخصات فایل", _table(["ویژگی", "مقدار"],
                                  list(map(list, report["properties"].items()))))

    for number, s in enumerate(report["sections"], 1):
        m = s["margins_mm"]
        rows = [
            ["اندازهٔ کاغذ", f"{_num(s['width_mm'])} × {_num(s['height_mm'])} mm، {s['orientation']}"],
            ["حاشیهٔ بالا / پایین", f"{_num(m['top'])} / {_num(m['bottom'])} mm"],
            ["حاشیهٔ چپ / راست", f"{_num(m['left'])} / {_num(m['right'])} mm"],
            ["سرصفحه / پاصفحه", f"{_num(m['header'])} / {_num(m['footer'])} mm"],
            ["عطف", f"{_num(m['gutter'])} mm"], ["ستون", s["columns"]],
            ["راست‌به‌چپ", s["rtl"]], ["صفحهٔ اول متفاوت", s["title_page"]],
            ["قالب شمارهٔ صفحه", s["page_number_format"]],
        ]
        for key, label in (("headers", "سرصفحه"), ("footers", "پاصفحه")):
            for part in s[key]:
                content = " ".join(filter(None, [part["text"], *part["fields"]]))
                rows.append([f"{label} ({part['type']})", content or "خالی"])
        title = "تنظیمات صفحه" + (f" (بخش {number})" if len(report["sections"]) > 1 else "")
        section(title, _table(["ویژگی", "مقدار"], rows))

    run, par = report["defaults"]["run"], report["defaults"]["paragraph"]
    section("پیش‌فرض‌های سند", _table(["ویژگی", "مقدار"], [
        ["جهت پاراگراف", "راست‌به‌چپ" if par.get("rtl") else "چپ‌به‌راست / تعیین‌نشده"],
        ["فونت فارسی / لاتین", f"{_cell(run.get('font_cs'))} / {_cell(run.get('font_latin'))}"],
        ["اندازهٔ فارسی / لاتین", f"{_num(run.get('size_cs'))} / {_num(run.get('size'))} pt"],
        ["فاصله بعد از پاراگراف", f"{_num(par.get('space_after_pt'))} pt"],
        ["فاصلهٔ سطرها", par.get("line_spacing")],
        ["Kerning از", run.get("kerning_from_pt")],
        ["زبان / دوسویه", f"{_cell(report['language']['latin'])} / {_cell(report['language']['bidi'])}"],
    ]))

    theme = report["theme"]
    rows = [[SETTINGS.get(k, k), v] for k, v in report["settings"].items()]
    rows += [[f"فونت تم ({k})", f"لاتین {_cell(v['latin'])}، عربی {_cell(v['cs'])}"]
             for k, v in theme["fonts"].items()]
    rows += [[f"رنگ {k}", f"`{v}`"] for k, v in theme["colors"].items()]
    section("تنظیمات و تم", _table(["ویژگی", "مقدار"], rows))

    fonts = "فهرست: " + ("، ".join(report["fonts"]) or "ندارد") + "\n\n"
    fonts += _table(["فونت جاسازی‌شده", "نوع", "تعداد نویسه", "نویسه‌های فارسی ناموجود"], [
        [f["font"], f["variant"], f["characters"],
         "نامشخص" if f["missing_persian"] is None else
         " ".join("نیم‌فاصله" if c == "\u200c" else c for c in f["missing_persian"]) or "هیچ"]
        for f in report["embedded_fonts"]])
    section("فونت‌ها", fonts)

    names = {"paragraph": "پاراگرافی", "character": "کاراکتری",
             "table": "جدول", "numbering": "شماره‌گذاری"}
    section("استایل‌ها", f"{len(styles)} استایل تعریف‌شده (" + "، ".join(
        f"{v} {names.get(k, k)}" for k, v in counts.items())
        + f") و {report['latent_styles']} استایل نهفته (Latent).")

    paragraphs = [s for s in styles if s["type"] == "paragraph"]
    for title, custom in (("استایل‌های پاراگرافی سفارشی", True),
                          ("استایل‌های پاراگرافی داخلی Word", False)):
        section(title, _table(PARAGRAPH_HEADER, [
            _describe(s) for s in paragraphs if s["custom"] is custom]), 3)

    section("رفتار استایل‌ها", _table(
        ["استایل", "گالری", "Auto update", "پنهان", "پیوند"],
        [[s["name"], s["quick_style"], s["auto_update"], s["hidden"], s["linked"]]
         for s in paragraphs]), 3)

    section("استایل‌های کاراکتری", _table(
        ["استایل (شناسه)", "سفارشی", "ویژگی‌های خودش", "پیوند"],
        [[f"{s['name']} (`{s['id']}`)", s["custom"],
          "، ".join(f"{k}={v}" for k, v in s["own_run"].items()
                    if not k.endswith("_theme")), s["linked"]]
         for s in styles if s["type"] == "character"]), 3)
    section("استایل‌های جدول و فهرست", _table(
        ["استایل (شناسه)", "نوع", "سفارشی", "مبنا"],
        [[f"{s['name']} (`{s['id']}`)", names.get(s["type"], s["type"]),
          s["custom"], s["based_on"]]
         for s in styles if s["type"] in ("table", "numbering")]), 3)

    section("فهرست‌ها (Numbering)", _table(
        ["شمارهٔ فهرست", "سطح", "قالب", "نشانه", "استایل"],
        [[item["id"], lv["level"], lv["format"], lv["text"], lv["style"]]
         for item in report["numbering"] for lv in item["levels"]]))

    content = report["content"]
    body = (f"{len(content['paragraphs'])} پاراگراف، {content['tables']} جدول، "
            f"{content['images']} تصویر، {content['content_controls']} Content Control.\n\n")
    body += _table(["استایل", "متن"], [
        [p["style"] or "پیش‌فرض", p["text"][:80]] for p in content["paragraphs"][:30]])
    section("محتوای نمونه", body)

    section("ایرادها و پیشنهادها", _table(["اولویت", "ایراد", "پیامد", "اصلاح"], [
        [i["priority"], i["problem"], i["effect"], i["fix"]]
        for i in report["issues"]]))
    section("چک‌لیست", "علامت‌خورده یعنی در فایل تشخیص داده شد.\n\n" + "\n".join(
        f"- [{'x' if c['done'] else ' '}] {c['item']}" for c in report["checklist"]))
    return "\n".join(out).rstrip() + "\n"
