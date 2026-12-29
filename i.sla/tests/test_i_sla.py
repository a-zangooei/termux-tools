import contextlib
import gzip
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from i_sla import cli  # noqa: E402


class SlaTest(unittest.TestCase):
    """sample.sla was saved by Scribus 1.6.1."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copy(HERE / "sample.sla", self.root)
        shutil.copy(HERE / "pic.png", self.root)

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(out):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue()

    def test_report(self):
        code, text = self.run_cli(self.root / "sample.sla")
        self.assertEqual(code, 0, text)
        report = json.loads(
            (self.root / "sample.report.json").read_text("utf-8"))
        self.assertEqual(len(report["pages"]), 3)
        objects = {o["name"]: o for o in report["pages"][0]["objects"]}
        first = objects["first"]
        self.assertEqual(first["x_mm"], 12.7)  # 36pt from the page edge
        self.assertEqual([p["text"] for p in first["paragraphs"]],
                         ["سلام دنیا", "سطر دوم متن\tتب"])
        self.assertEqual(first["paragraphs"][0]["style"], "Body")
        self.assertEqual(first["next_id"], objects["second"]["id"])
        self.assertTrue(objects["img"]["image"]["found"])
        self.assertEqual(objects["tbl"]["cells"][0]["text"], "خانه یک")
        self.assertEqual(len(objects["Group1"]["children"]), 2)
        body = next(s for s in report["paragraph_styles"] if s["name"] == "Body")
        self.assertEqual((body["size_pt"], body["color"], body["alignment"]),
                         (14, "MyRed", "Justified"))
        master = next(p for p in report["master_pages"] if p["name"] == "Normal")
        self.assertEqual(master["objects"][0]["name"], "footer")
        where = [i["where"] for i in report["issues"]]
        self.assertIn("Page 1: empty", where)
        self.assertIn("Page 1: noimg", where)
        md = (self.root / "sample.report.md").read_text("utf-8")
        self.assertIn("### Page 1: first → second", md)

    def test_gzip_no_text_and_missing_image(self):
        packed = self.root / "doc.sla.gz"
        packed.write_bytes(gzip.compress(
            (self.root / "sample.sla").read_bytes()))
        (self.root / "pic.png").unlink()
        code, text = self.run_cli(packed, "-n", "-p", "json")
        self.assertEqual(code, 0, text)
        self.assertNotIn("سلام", text)
        self.assertIn("High", [i["priority"] for i in json.loads(text)["issues"]])

    def test_old_control_codes(self):
        old = self.root / "old.sla"
        old.write_text(
            '<SCRIBUSUTF8><DOCUMENT PAGEWIDTH="100" PAGEHEIGHT="100">'
            '<PAGE NUM="0"/><PAGEOBJECT PTYPE="4" OwnPage="0">'
            '<ITEXT CH="one&#x5;two&#x4;x"/></PAGEOBJECT></DOCUMENT>'
            '</SCRIBUSUTF8>', encoding="utf-8")
        code, text = self.run_cli(old, "-p", "json")
        self.assertEqual(code, 0, text)
        frame = json.loads(text)["pages"][0]["objects"][0]
        self.assertEqual([p["text"] for p in frame["paragraphs"]],
                         ["one", "two\tx"])

    def test_extended_features(self):
        new = self.root / "x.sla"
        new.write_text(
            '<SCRIBUSUTF8NEW Version="1.6.1"><DOCUMENT PAGEWIDTH="200" '
            'PAGEHEIGHT="200"><PDF Version="15" Resolution="300"/>'
            '<Bookmarks/><Bookmark Title="فصل" Element="7"/>'
            '<Notes><Note Master="n1" NStyle="Foot" Text="&lt;a>&lt;ITEXT '
            'CH=&quot;پانویس&quot;/>&lt;/a>"/></Notes>'
            '<PAGE NUM="0" VerticalGuides="72 " HorizontalGuides=""/>'
            '<PAGEOBJECT PTYPE="4" OwnPage="0" ItemID="7" ANNAME="t" LOCK="1" '
            'PCOLOR="Red" ANNOTATION="1" ANEXTERN="https://example.com">'
            '<StoryText><ITEXT CH="متن"/><MARK label="n1" type="3"/>'
            '<ITEXT Unicode="65532" COBJ="5"/><trail/></StoryText>'
            '</PAGEOBJECT></DOCUMENT></SCRIBUSUTF8NEW>', encoding="utf-8")
        code, text = self.run_cli(new, "-p", "json", "-r")
        self.assertEqual(code, 0, text)
        report = json.loads(text)
        frame = report["pages"][0]["objects"][0]
        self.assertEqual(frame["paragraphs"][0]["text"],
                         "متن[mark: n1][inline object 5]")
        self.assertEqual(frame["annotation"]["url"], "https://example.com")
        self.assertTrue(frame["locked"])
        self.assertEqual(frame["raw"]["PCOLOR"], "Red")
        self.assertEqual(report["notes"][0]["text"], "پانویس")
        self.assertEqual(report["bookmarks"][0]["title"], "فصل")
        self.assertEqual(report["pages"][0]["vertical_guides_mm"], [25.4])
        self.assertEqual(report["pdf_export"]["Version"], "15")
        code, md = self.run_cli(new, "-p", "md")
        for expected in ("Footnotes", "Bookmarks", "Annotation: https://", "locked"):
            self.assertIn(expected, md)

    def test_single_paragraph_formatting_from_trail(self):
        new = self.root / "t.sla"
        new.write_text(
            '<SCRIBUSUTF8NEW><DOCUMENT PAGEWIDTH="200" PAGEHEIGHT="200">'
            '<PAGE NUM="0"/><PAGEOBJECT PTYPE="4" OwnPage="0"><StoryText>'
            '<DefaultStyle/><ITEXT FONT="Vazirmatn Bold" FONTSIZE="14" '
            'CH="عنوان"/><trail ALIGN="1" DIRECTION="1"/></StoryText>'
            '</PAGEOBJECT></DOCUMENT></SCRIBUSUTF8NEW>', encoding="utf-8")
        code, text = self.run_cli(new, "-p", "json")
        self.assertEqual(code, 0, text)
        frame = json.loads(text)["pages"][0]["objects"][0]
        self.assertEqual(frame["paragraphs"][0]["paragraph_formatting"],
                         {"alignment": "Center", "direction": "RTL"})
        md = self.run_cli(new, "-p", "md")[1]
        self.assertIn("alignment=Center, direction=RTL", md)
        self.assertIn("font=Vazirmatn Bold, size=14", md)

    def test_bad_file(self):
        bad = self.root / "bad.sla"
        bad.write_text("<x/>")
        self.assertEqual(self.run_cli(bad)[0], 1)


if __name__ == "__main__":
    unittest.main()
