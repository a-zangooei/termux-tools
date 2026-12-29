"""Small helpers for reading Office Open XML."""

import zipfile
import xml.etree.ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W, "a": A, "r": R}


class Package:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.names = self.zip.namelist()

    def bytes(self, name):
        return self.zip.read(name) if name in self.names else None

    def xml(self, name):
        """The root element of a part; an empty element if it is absent."""
        data = self.bytes(name)
        return ET.fromstring(data) if data else ET.Element("missing")


def attr(node, name, namespace=W):
    return None if node is None else node.get(f"{{{namespace}}}{name}")


def val(parent, path):
    """w:val of the child at `path`, or None."""
    return None if parent is None else attr(parent.find(path, NS), "val")


def toggle(parent, path):
    """An on/off property: True, False, or None when not set."""
    node = None if parent is None else parent.find(path, NS)
    if node is None:
        return None
    return attr(node, "val") not in ("0", "false", "off", "none")


def points(twips):
    return None if twips is None else round(int(twips) / 20, 2)


def mm(twips):
    return None if twips is None else round(int(twips) * 25.4 / 1440, 1)
