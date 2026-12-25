"""Applying the chosen styles and text direction to pandoc's .docx."""

import re
import zipfile
from xml.dom import minidom

from .elements import BY_KEY, CALLOUTS, ELEMENTS
from .styles import parse

PARTS = ("word/document.xml", "word/footnotes.xml")

# Schema order: these children come before the new one.
BEFORE_BIDI = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl "
               "numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens "
               "kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE "
               "autoSpaceDN").split()
AFTER_RTL = "cs em lang eastAsianLayout specVanish oMath rPrChange".split()
BEFORE_BIDI_VISUAL = "tblStyle tblpPr tblOverlap".split()

ARABIC = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]")
LATIN = re.compile("[A-Za-z\u00c0-\u024f]")


def _norm(name):
    return name.replace(" ", "").lower()


def _replacements(output_styles, chosen):
    """Map pandoc's style ids to the chosen ids."""
    by_name = {_norm(s.name): s.id for s in output_styles}
    quote = chosen.get("quote") or by_name.get("blocktext", "BlockText")

    targets = {_norm(e.pandoc): chosen[e.key]
               for e in ELEMENTS if e.key in chosen}
    if "body" in chosen:
        targets.setdefault(_norm(BY_KEY["first"].pandoc), chosen["body"])
    for kind in CALLOUTS:
        style = chosen.get(f"callout_{kind}", quote)
        targets[_norm(f"md2w callout {kind}")] = style
        targets[_norm(f"md2w callout title {kind}")] = \
            chosen.get("callout_title", style)

    names = {s.id: _norm(s.name) for s in output_styles}
    return lambda old: targets.get(names.get(old, _norm(old)), old)


def _child(dom, parent, tag):
    for node in parent.childNodes:
        if node.nodeName == tag:
            return node
    node = dom.createElement(tag)
    parent.insertBefore(node, parent.firstChild)
    return node


def _add(dom, parent, tag, before=None, after=None):
    """Add an empty element to `parent` at its schema position."""
    if any(n.nodeName == tag for n in parent.childNodes):
        return
    anchor = None
    for node in parent.childNodes:
        local = node.nodeName.split(":")[-1]
        if (before is not None and local not in before) or \
                (after is not None and local in after):
            anchor = node
            break
    parent.insertBefore(dom.createElement(tag), anchor)


def _style_of(node, tag):
    found = node.getElementsByTagName(tag)
    return found[0].getAttribute("w:val") if found else ""


def _make_rtl(dom, code_ids):
    for paragraph in dom.getElementsByTagName("w:p"):
        if _style_of(paragraph, "w:pStyle") in code_ids:
            continue
        properties = _child(dom, paragraph, "w:pPr")
        _add(dom, properties, "w:bidi", before=BEFORE_BIDI)

    for run in dom.getElementsByTagName("w:r"):
        if _style_of(run, "w:rStyle") in code_ids:
            continue
        paragraph = run.parentNode
        while paragraph and paragraph.nodeName != "w:p":
            paragraph = paragraph.parentNode
        if paragraph and _style_of(paragraph, "w:pStyle") in code_ids:
            continue
        text = "".join(t.firstChild.data
                       for t in run.getElementsByTagName("w:t") if t.firstChild)
        if ARABIC.search(text) or not LATIN.search(text):
            _add(dom, _child(dom, run, "w:rPr"), "w:rtl", after=AFTER_RTL)

    for table in dom.getElementsByTagName("w:tblPr"):
        _add(dom, table, "w:bidiVisual", before=BEFORE_BIDI_VISUAL)


def detect_direction(text):
    return "rtl" if len(ARABIC.findall(text)) > len(LATIN.findall(text)) \
        else "ltr"


def apply(source, target, chosen, direction):
    """Write a copy of `source` to `target` with `chosen` {key: style id}."""
    with zipfile.ZipFile(source) as zin:
        styles_xml = zin.read("word/styles.xml")
        output_styles = parse(styles_xml)
        replace = _replacements(output_styles, chosen)
        code_names = {"sourcecode", "verbatimchar"}
        code_ids = {s.id for s in output_styles if _norm(s.name) in code_names}
        code_ids |= {chosen[k] for k in ("code_block", "inline_code")
                     if k in chosen}

        documents = {}
        for part in PARTS:
            if part not in zin.namelist():
                continue
            dom = minidom.parseString(zin.read(part))
            for tag in ("w:pStyle", "w:rStyle", "w:tblStyle"):
                for node in dom.getElementsByTagName(tag):
                    node.setAttribute("w:val",
                                      replace(node.getAttribute("w:val")))
            documents[part] = dom

        if direction == "auto":
            main = documents["word/document.xml"]
            direction = detect_direction("".join(
                t.firstChild.data
                for t in main.getElementsByTagName("w:t") if t.firstChild))
        if direction == "rtl":
            for dom in documents.values():
                _make_rtl(dom, code_ids)

        # drop the placeholder styles pandoc created
        styles_dom = minidom.parseString(styles_xml)
        for node in list(styles_dom.getElementsByTagName("w:style")):
            if _style_of(node, "w:name").startswith("md2w "):
                node.parentNode.removeChild(node)
        documents["word/styles.xml"] = styles_dom

        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                dom = documents.get(info.filename)
                data = dom.toxml(encoding="UTF-8") if dom \
                    else zin.read(info.filename)
                zout.writestr(info, data)
