"""Reading the styles of a Word template."""

import zipfile
from dataclasses import dataclass
from xml.dom import minidom


@dataclass(frozen=True)
class Style:
    id: str
    name: str
    type: str


class TemplateError(Exception):
    pass


def parse(xml):
    styles = []
    for node in minidom.parseString(xml).getElementsByTagName("w:style"):
        names = node.getElementsByTagName("w:name")
        style_id = node.getAttribute("w:styleId")
        name = names[0].getAttribute("w:val") if names else style_id
        styles.append(Style(style_id, name, node.getAttribute("w:type")))
    return styles


def load(path):
    try:
        with zipfile.ZipFile(path) as archive:
            return parse(archive.read("word/styles.xml"))
    except (OSError, KeyError, zipfile.BadZipFile) as error:
        raise TemplateError(f"cannot read template {path}: {error}")


def resolve(saved, styles, kind):
    """Find a saved {id, name} choice in a template, or None.

    The name wins over the id, because Word ids can change between templates.
    """
    same_kind = [s for s in styles if s.type == kind]
    for field in ("name", "id"):
        for style in same_kind:
            if getattr(style, field) == saved.get(field):
                return style
    return None
