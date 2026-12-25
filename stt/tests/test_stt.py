import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sttlib import cli, ffmpeg, plan, scan  # noqa: E402


def run(*args):
    with contextlib.redirect_stdout(io.StringIO()) as out, \
            contextlib.redirect_stderr(out):
        code = cli.main([str(a) for a in args])
    return code, out.getvalue()


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
class SttTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "STT_Output"

    def audio(self, name, seconds=1):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-nostdin", "-f", "lavfi",
             "-i", f"sine=duration={seconds}", str(path)], check=True)
        return path

    def names(self, folder):
        return sorted(p.relative_to(folder).as_posix()
                      for p in folder.rglob("*") if p.is_file())

    def test_all_formats(self):
        source = self.audio("a.wav")
        for fmt in ("m4a", "mp3", "ogg", "opus", "wav", "flac"):
            code, text = run(source, "-f", fmt, "-o", self.out)
            self.assertEqual(code, 0, text)
            self.assertTrue((self.out / f"a.{fmt}").stat().st_size)

    def test_same_stem_and_tree(self):
        self.audio("a.wav")
        self.audio("a.mp3")
        self.audio("sub/a.wav")
        run(self.root, "-r", "-o", self.out)
        expected = ["a_mp3.m4a", "a_wav.m4a", "sub/a.m4a"]
        self.assertEqual(self.names(self.out), expected)
        code, text = run(self.root, "-r", "-o", self.out)  # idempotent
        self.assertIn("Done: 0 | Skipped: 3", text)

    def test_same_dir_is_idempotent(self):
        self.audio("x.m4a")
        for _ in range(2):
            run(self.root, "--same-dir")
        self.assertEqual(self.names(self.root), ["x.m4a", "x_stt.m4a"])

    def test_split(self):
        self.audio("long.wav", seconds=7)
        for fmt in ("m4a", "wav"):
            out = self.root / fmt
            code, text = run(self.root / "long.wav", "--split", "0.05",
                             "-f", fmt, "-o", out)
            self.assertEqual(code, 0, text)
            self.assertEqual(self.names(out / "long_parts"),
                             [f"{n:03d}.{fmt}" for n in (1, 2, 3)])

    def test_interrupt_leaves_nothing(self):
        source = self.audio("a.wav")

        def interrupted(args):
            Path(args[-1]).write_bytes(b"half")
            raise KeyboardInterrupt

        with mock.patch.object(ffmpeg, "_run", interrupted):
            code, _ = run(source, "-o", self.out)
        self.assertEqual(code, 130)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_failure_keeps_old_output(self):
        bad = self.root / "bad.mp3"
        bad.write_text("not audio")
        self.out.mkdir()
        (self.out / "bad.m4a").write_text("old")
        code, _ = run(bad, "-o", self.out, "--overwrite")
        self.assertEqual(code, 1)
        self.assertEqual((self.out / "bad.m4a").read_text(), "old")

    def test_output_into_input_folder_never_overwrites_source(self):
        source = self.audio("a.m4a")
        before = source.read_bytes()
        run(source, "-o", self.root, "--overwrite")
        self.assertEqual(source.read_bytes(), before)
        self.assertTrue((self.root / "a_2.m4a").exists())

    def test_dry_run_writes_nothing(self):
        run(self.audio("a.wav"), "-n", "-o", self.out)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
