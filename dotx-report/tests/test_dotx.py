import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotxlib import cli, fonts  # noqa: E402

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
KEY = "{00112233-4455-6677-8899-AABBCCDDEEFF}"


def font(first, last):
    """A minimal font: a table directory and a format 4 cmap."""
    sub = struct.pack(">7H", 4, 32, 0, 4, 4, 1, 0)
    sub += struct.pack(">9H", last, 0xFFFF, 0, first, 0xFFFF, 0, 1, 0, 0)
    cmap = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + sub
    return (struct.pack(">IHHHH", 0x00010000, 1, 16, 0, 0)
            + struct.pack(">4sIII", b"cmap", 0, 28, len(cmap)) + cmap)


PARTS = {
    "[Content_Types].xml": "<Types>template.main+xml</Types>",
    "word/document.xml": f"""<w:document {NS}><w:body>
      <w:p><w:pPr><w:pStyle w:val="a0"/></w:pPr><w:r><w:t>تیتر | یک</w:t></w:r></w:p>
      <w:sectPr><w:pgSz w:w="7938" w:h="11907" w:code="9"/>
      <w:pgMar w:top="283" w:bottom="283" w:left="680" w:right="680"
       w:header="709" w:footer="709" w:gutter="0"/></w:sectPr></w:body></w:document>""",
    "word/styles.xml": f"""<w:styles {NS}><w:docDefaults>
      <w:rPrDefault><w:rPr><w:rFonts w:ascii="Vazirmatn" w:cs="Vazirmatn"/>
      <w:szCs w:val="28"/><w:lang w:val="en-US" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>
      <w:pPrDefault><w:pPr><w:bidi/><w:spacing w:after="160"/></w:pPr></w:pPrDefault>
      </w:docDefaults>
      <w:style w:type="paragraph" w:styleId="H1"><w:name w:val="heading 1"/>
      <w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:bCs/></w:rPr></w:style>
      <w:style w:type="paragraph" w:customStyle="1" w:styleId="a0"><w:name w:val="عنوان ۱"/>
      <w:basedOn w:val="H1"/><w:autoRedefine/><w:pPr><w:keepNext w:val="0"/>
      <w:jc w:val="center"/></w:pPr><w:rPr><w:szCs w:val="56"/></w:rPr></w:style>
      </w:styles>""",
    "word/fontTable.xml": f"""<w:fonts {NS}><w:font w:name="Vazirmatn">
      <w:embedRegular r:id="rId1" w:fontKey="{KEY}"/></w:font></w:fonts>""",
    "word/_rels/fontTable.xml.rels":
        '<Relationships><Relationship Id="rId1" Target="fonts/f.odttf"/></Relationships>',
}


class DotxTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.template = self.root / "t.dotx"
        with zipfile.ZipFile(self.template, "w") as archive:
            for name, data in PARTS.items():
                archive.writestr(name, data)
            # XOR is its own inverse, so this also obfuscates
            archive.writestr("word/fonts/f.odttf",
                             fonts.deobfuscate(font(0x0600, 0x0698), KEY))

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(out):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue()

    def test_reports(self):
        code, text = self.run_cli(self.template)
        self.assertEqual(code, 0, text)
        report = json.loads((self.root / "t.report.json").read_text("utf-8"))
        style = next(s for s in report["styles"] if s["id"] == "a0")
        self.assertEqual(style["run"]["size_cs"], 28)
        self.assertTrue(style["run"]["bold_cs"])  # inherited
        self.assertFalse(style["paragraph"]["keep_next"])  # overridden
        self.assertEqual(style["paragraph"]["outline_level"], 1)
        self.assertTrue(report["is_template"])
        self.assertEqual(report["sections"][0]["width_mm"], 140.0)
        missing = report["embedded_fonts"][0]["missing_persian"]
        self.assertIn("گ", missing)
        self.assertIn("پ", fonts.PERSIAN)
        self.assertNotIn("پ", missing)
        problems = " ".join(i["problem"] for i in report["issues"])
        for expected in ("Keep with next", "Automatically update", "ar-SA",
                         "Next style", "Paper code"):
            self.assertIn(expected, problems)
        md = (self.root / "t.report.md").read_text("utf-8")
        self.assertIn("تیتر \\| یک", md)

    def test_print_writes_nothing_and_bad_file(self):
        code, text = self.run_cli(self.template, "-p", "json")
        self.assertEqual(json.loads(text)["file"], "t.dotx")
        self.assertFalse(list(self.root.glob("*.report.*")))
        bad = self.root / "bad.dotx"
        bad.write_text("x")
        self.assertEqual(self.run_cli(bad)[0], 1)


if __name__ == "__main__":
    unittest.main()
