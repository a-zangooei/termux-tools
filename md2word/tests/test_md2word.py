import contextlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.dom import minidom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from md2wlib import cli, elements, settings, styles  # noqa: E402

CUSTOM = {  # key: (id, name, type)
    "h2": ("a1", "Heading main 2", "paragraph"),
    "body": ("a2", "متن من", "paragraph"),
    "callout_warning": ("a3", "Callout Warning", "paragraph"),
    "bullet_list": ("a4", "My Bullet", "paragraph"),
    "table_cell": ("a5", "My Cell", "paragraph"),
    "strong": ("a6", "My Strong", "character"),
}

SOURCE = """## عنوان دوم

متن اول با **تأکید**.

متن دوم و `code`.

> [!WARNING] دقت
> بدنه
> - مورد کادر

> [!NOTE]
> نکته

- مورد

| الف |
|-----|
| یک |
"""


@unittest.skipUnless(shutil.which("pandoc"), "pandoc required")
class Md2wordTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.template = self.root / "my template.dotx"
        self.make_template()
        self.config = self.root / "config.json"
        settings.save(settings.Settings(
            str(self.template), "auto",
            {k: {"id": i, "name": n} for k, (i, n, _) in CUSTOM.items()}),
            self.config)

    def make_template(self):
        default = self.root / "default.docx"
        subprocess.run(["pandoc", "-o", str(default),
                        "--print-default-data-file", "reference.docx"],
                       check=True)
        extra = "".join(
            f'<w:style w:type="{t}" w:customStyle="1" w:styleId="{i}">'
            f'<w:name w:val="{n}"/></w:style>'
            for i, n, t in CUSTOM.values())
        with zipfile.ZipFile(default) as zin, \
                zipfile.ZipFile(self.template, "w") as zout:
            for info in zin.infolist():
                data = zin.read(info)
                if info.filename == "word/styles.xml":
                    data = data.decode().replace(
                        "</w:styles>", extra + "</w:styles>").encode()
                if info.filename == "[Content_Types].xml":
                    data = data.replace(b"document.main+xml",
                                        b"template.main+xml")
                zout.writestr(info, data)

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = cli.main(["-c", str(self.config), *map(str, args)])
        return code, out.getvalue()

    def paragraphs(self, path):
        with zipfile.ZipFile(path) as archive:
            dom = minidom.parseString(archive.read("word/document.xml"))
            types = archive.read("[Content_Types].xml")
            ids = [s.id for s in styles.parse(archive.read("word/styles.xml"))]
        self.assertNotIn(b"template.main", types)
        self.assertFalse([i for i in ids if i.startswith("md2w")])
        found = {}
        for p in dom.getElementsByTagName("w:p"):
            text = "".join(t.firstChild.data
                           for t in p.getElementsByTagName("w:t")
                           if t.firstChild)
            style = p.getElementsByTagName("w:pStyle")
            found[text] = (style[0].getAttribute("w:val"), p.toxml())
        return found

    def test_styles_and_rtl(self):
        source = self.root / "a.md"
        source.write_text(SOURCE, encoding="utf-8")
        code, text = self.run_cli(source)
        self.assertEqual(code, 0, text)
        found = self.paragraphs(self.root / "a.docx")
        style = {k: v[0] for k, v in found.items()}

        self.assertEqual(style["عنوان دوم"], "a1")
        self.assertEqual(style["متن اول با تأکید."], "a2")  # first paragraph
        self.assertEqual(style["متن دوم و code."], "a2")
        self.assertEqual(style["دقت"], "a3")
        self.assertEqual(style["بدنه"], "a3")
        self.assertEqual(style["مورد کادر"], "a3")
        self.assertIn("w:numId", found["مورد کادر"][1])
        self.assertEqual(style["نکته"], "BlockText")  # unmapped callout
        self.assertEqual(style["مورد"], "a4")
        self.assertIn("w:numId", found["مورد"][1])
        self.assertEqual(style["یک"], "a5")
        self.assertIn('w:rStyle w:val="a6"', found["متن اول با تأکید."][1])
        self.assertIn("<w:bidi/>", found["بدنه"][1])
        self.assertTrue(re.search(r"<w:rtl/>", found["بدنه"][1]))

    def test_fix_persian(self):
        source = self.root / "f.md"
        source.write_text(
            "عليك ٤٥ و 12 , خوب **است** . آيا `ك , ي` از Word, است?\n\n"
            "Hello, world? عدد 1,000 و فایل .env\n\n"
            "> [!ayah]\n> ذلك الكتاب , فيه\n", encoding="utf-8")
        code, text = self.run_cli(source, "-F")
        self.assertEqual(code, 0, text)
        found = self.paragraphs(self.root / "f.docx")
        self.assertIn("علیک ۴۵ و 12، خوب است. آیا ك , ي از Word، است؟", found)
        self.assertIn("Hello, world? عدد 1,000 و فایل .env", found)
        self.assertIn("ذلك الكتاب , فيه", found)

    def test_arabic_quotes_and_translations(self):
        saved = settings.load(self.config)
        saved.styles["ayah"] = {"id": "a6", "name": "My Strong"}
        settings.save(saved, self.config)
        source = self.root / "q.md"
        source.write_text(
            "آيه [ذلك ٤ , فيه]{.ayah} و [قال , كذا]{.hadith} و "
            "[متن , عربي]{.arabic} يعني [يك , دو]{.ayah-tr} .\n\n"
            "> [!hadith]\n> قال , ذلك\n\n"
            "> [!hadith-tr]\n> گفت , كه\n", encoding="utf-8")
        code, text = self.run_cli(source, "-F")
        self.assertEqual(code, 0, text)
        found = self.paragraphs(self.root / "q.docx")
        line = "آیه ذلك ٤ , فيه و قال , كذا و متن , عربي یعنی یک، دو."
        self.assertIn(line, found)
        self.assertIn('w:rStyle w:val="a6"', found[line][1])
        self.assertIn("قال , ذلك", found)
        self.assertIn("گفت، که", found)
        self.assertNotIn("حدیث", found)  # no automatic title

    def test_ai_guide_lists_every_marker(self):
        guide = (Path(__file__).resolve().parents[1]
                 / "AI_GUIDE.md").read_text(encoding="utf-8")
        for kind in elements.CALLOUTS:
            self.assertIn(f"[!{kind}]", guide)
        for name in elements.INLINE:
            self.assertIn(f"{{.{name}}}", guide)

    def test_ltr_and_no_silent_overwrite(self):
        source = self.root / "b.md"
        source.write_text("Hello\n", encoding="utf-8")
        self.assertEqual(self.run_cli(source)[0], 0)
        self.assertNotIn("bidi", self.paragraphs(
            self.root / "b.docx")["Hello"][1])
        self.assertIn("SKIP", self.run_cli(source)[1])


if __name__ == "__main__":
    unittest.main()
