"""Markdown elements that can be given a Word style."""

from dataclasses import dataclass

PARAGRAPH, CHARACTER, TABLE = "paragraph", "character", "table"

# Obsidian callout types (plus a few for religious texts) -> default title.
# Keep in sync with TITLES and ALIASES in filter.lua.
CALLOUTS = {
    "note": "نکته", "info": "اطلاعات", "tip": "پیشنهاد", "idea": "ایده",
    "success": "نتیجه", "warning": "هشدار", "danger": "خطر",
    "important": "مطلب مهم", "example": "مثال", "definition": "تعریف",
    "question": "پرسش", "abstract": "خلاصه", "quote": "نقل‌قول",
    "ayah": "آیه", "hadith": "حدیث", "translation": "ترجمه",
    "ayah-tr": "ترجمه آیه", "hadith-tr": "ترجمه حدیث", "arabic": "متن عربی",
}

# Classes for inline text, as in [متن]{.ayah}. Keep in sync with filter.lua.
INLINE = ("ayah", "ayah-tr", "hadith", "hadith-tr", "arabic")


@dataclass(frozen=True)
class Element:
    key: str
    label: str
    kind: str
    # Name of the style pandoc gives this element; "md2w ..." names are
    # placeholders added by filter.lua.
    pandoc: str


def _placeholder(key, label, kind):
    return Element(key, label, kind, "md2w " + key.replace("_", " "))


ELEMENTS = [
    Element("title", "Title (YAML)", PARAGRAPH, "title"),
    Element("subtitle", "Subtitle (YAML)", PARAGRAPH, "subtitle"),
    Element("author", "Author (YAML)", PARAGRAPH, "author"),
    Element("date", "Date (YAML)", PARAGRAPH, "date"),
    *[Element(f"h{n}", f"{'#' * n} Heading {n}", PARAGRAPH, f"heading {n}")
      for n in range(1, 7)],
    Element("body", "Body text", PARAGRAPH, "body text"),
    Element("first", "First paragraph", PARAGRAPH, "first paragraph"),
    Element("quote", "> Quote", PARAGRAPH, "block text"),
    _placeholder("bullet_list", "- Bullet list", PARAGRAPH),
    _placeholder("ordered_list", "1. Numbered list", PARAGRAPH),
    Element("code_block", "``` Code block", PARAGRAPH, "source code"),
    Element("inline_code", "`Inline code`", CHARACTER, "verbatim char"),
    _placeholder("strong", "**Bold**", CHARACTER),
    _placeholder("emph", "*Italic*", CHARACTER),
    _placeholder("highlight", "==Highlight==", CHARACTER),
    *[_placeholder(name.replace("-", "_"), f"[...]{{.{name}}}", CHARACTER)
      for name in INLINE],
    Element("link", "[Link](url)", CHARACTER, "hyperlink"),
    Element("table", "Table (table style)", TABLE, "table"),
    _placeholder("table_header", "Table header text", PARAGRAPH),
    _placeholder("table_cell", "Table cell text", PARAGRAPH),
    Element("table_caption", "Table caption", PARAGRAPH, "table caption"),
    Element("image", "Image", PARAGRAPH, "captioned figure"),
    Element("image_caption", "Image caption", PARAGRAPH, "image caption"),
    Element("footnote", "Footnote text", PARAGRAPH, "footnote text"),
    Element("footnote_ref", "Footnote number", CHARACTER,
            "footnote reference"),
    Element("toc_heading", "TOC heading", PARAGRAPH, "toc heading"),
    _placeholder("callout_title", "Callout title", PARAGRAPH),
    *[_placeholder(f"callout_{t}", f"> [!{t.upper()}]", PARAGRAPH)
      for t in CALLOUTS],
]

BY_KEY = {element.key: element for element in ELEMENTS}
