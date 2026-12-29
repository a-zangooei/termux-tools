"""Flags must have a short form and be in the tool's Tab completion."""

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = [("stt", "stt_prepare.py", "_stt"), ("md2word", "md2word.py", "_md2w"),
         ("dotx-report", "dotx_report.py", "_dotx"),
         ("sla-info", "sla_info.py", "_slainfo")]


class CompletionTest(unittest.TestCase):
    def test_flags(self):
        for folder, script, completion in TOOLS:
            help_text = subprocess.run(
                [sys.executable, str(ROOT / folder / script), "--help"],
                capture_output=True, text=True, check=True).stdout
            text = (ROOT / folder / completion).read_text(encoding="utf-8")
            for flag in re.findall(r"(?<![\w-])--[a-z][a-z-]+", help_text):
                with self.subTest(tool=folder, flag=flag):
                    self.assertIn(flag, text)
                    short = re.search(
                        rf"(?<![\w-])(-[A-Za-z])(?: [^\s,]+)?,\s+{flag}(?![\w-])",
                        help_text)
                    self.assertIsNotNone(short, "no short form")
                    self.assertIn(f"{{{short[1]},{flag}}}", text)


if __name__ == "__main__":
    unittest.main()
