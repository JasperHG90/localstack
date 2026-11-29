"""Tests for scripts/export_drawio.py: the prek hook that keeps each .drawio.png in step
with its .drawio. Ported from initech-internal/knowledge-management."""

import base64
import importlib.util
import os
import pathlib
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import urllib.parse
import zlib

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / "scripts" / "export_drawio.py"


def _load() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("export_drawio", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ed = _load()

SOURCE = """<mxfile host="app.diagrams.net" type="device">
  <diagram id="d" name="Page-1">
    <mxGraphModel dx="800" dy="600" grid="1">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
        <mxCell id="a" value="km-search" style="rounded=1;" vertex="1" parent="1">
          <mxGeometry x="10" y="10" width="120" height="60" as="geometry" />
        </mxCell>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
"""

# A page whose compressed text is valid base64 but not deflate data.
CORRUPT = '<mxfile host="x"><diagram id="d" name="Page-1">AAAA</diagram></mxfile>'


def with_type(value: str) -> str:
    """SOURCE with a cell attribute named type, as a draw.io object or custom property carries."""
    return SOURCE.replace('<mxCell id="a" value', f'<mxCell id="a" type="{value}" value')


def chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def png_with(
    xml: str, kind: bytes = b"zTXt", key: bytes = b"mxGraphModel", raw_deflate: bool = False
) -> bytes:
    """A 1x1 PNG embedding xml the way draw.io does."""
    text = urllib.parse.quote(xml).encode()
    if kind == b"zTXt":
        if raw_deflate:
            c = zlib.compressobj(9, zlib.DEFLATED, -15)
            packed = c.compress(text) + c.flush()
        else:
            packed = zlib.compress(text)
        data = key + b"\0\0" + packed
    else:
        data = key + b"\0" + text
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    idat = zlib.compress(b"\0\0")
    return (
        bytes(ed.SIGNATURE)
        + chunk(b"IHDR", ihdr)
        + chunk(kind, data)
        + chunk(b"IDAT", idat)
        + chunk(b"IEND", b"")
    )


FAKE_CLI = """#!{python}
# A stand-in for the draw.io CLI: -x -f png -e -o OUT SRC writes a PNG embedding SRC.
import sys
sys.path.insert(0, {tests!r})
import test_export_drawio as t
args = sys.argv[1:]
out = args[args.index("-o") + 1]
src = args[-1]
open(out, "wb").write(t.png_with(open(src).read()))
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.src = self.dir / "arch.drawio"
        self.src.write_text(SOURCE)
        self.png = self.dir / "arch.drawio.png"
        cli = self.dir / "fake-drawio"
        cli.write_text(FAKE_CLI.format(python=sys.executable, tests=str(HERE)))
        cli.chmod(cli.stat().st_mode | stat.S_IEXEC)
        self.cli = cli

    def run_hook(self, *args: str, cli: str = "fake") -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["DRAWIO_CLI"] = str(self.cli) if cli == "fake" else cli
        env["PATH"] = "/usr/bin:/bin"  # no drawio on PATH unless DRAWIO_CLI names one
        if cli == "fake":
            env["DISPLAY"] = ":fake"  # the stand-in needs no xvfb-run wrapper
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )


class Decode(Base):
    def test_reads_zlib_and_raw_deflate_ztxt_and_text_chunks(self) -> None:
        for png in (
            png_with(SOURCE),
            png_with(SOURCE, raw_deflate=True),
            png_with(SOURCE, kind=b"tEXt", key=b"mxfile"),
        ):
            self.assertEqual(ed.embedded_xml(png), SOURCE)

    def test_a_plain_png_has_no_diagram(self) -> None:
        self.assertIsNone(ed.embedded_xml(png_with("", key=b"Software")))

    def test_compressed_and_plain_sources_compare_equal(self) -> None:
        model = SOURCE.split('<diagram id="d" name="Page-1">')[1].split("</diagram>")[0].strip()
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        packed = base64.b64encode(
            c.compress(urllib.parse.quote(model).encode()) + c.flush()
        ).decode()
        compressed = (
            '<mxfile host="x" modified="y" agent="z">'
            f'<diagram id="d" name="Page-1">{packed}</diagram></mxfile>'
        )
        self.assertEqual(ed.normalize(compressed), ed.normalize(SOURCE))

    def test_a_changed_label_compares_different(self) -> None:
        self.assertNotEqual(
            ed.normalize(SOURCE.replace("km-search", "km-other")), ed.normalize(SOURCE)
        )

    def test_a_changed_cell_attribute_named_type_or_version_compares_different(self) -> None:
        self.assertNotEqual(ed.normalize(with_type("old")), ed.normalize(with_type("new")))
        self.assertNotEqual(
            ed.normalize(
                SOURCE.replace('<mxCell id="a" value', '<mxCell id="a" version="2" value')
            ),
            ed.normalize(SOURCE),
        )

    def test_a_corrupt_compressed_page_raises_corrupt_page(self) -> None:
        with self.assertRaises(ed.CorruptPage):
            ed.normalize(CORRUPT)


class Hook(Base):
    def test_a_missing_png_is_exported_and_embeds_its_source(self) -> None:
        r = self.run_hook(str(self.src))
        self.assertEqual(
            r.returncode, 1, r.stdout + r.stderr
        )  # a file was written: prek asks to stage it
        self.assertIn("exported", r.stdout)
        self.assertTrue(ed.is_current(self.src))

    def test_a_stale_png_is_exported_again(self) -> None:
        self.png.write_bytes(png_with(SOURCE.replace("km-search", "old label")))
        r = self.run_hook(str(self.png))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(ed.is_current(self.src))

    def test_a_current_png_is_not_rewritten(self) -> None:
        self.png.write_bytes(png_with(SOURCE, raw_deflate=True))
        before = self.png.read_bytes()
        r = self.run_hook(str(self.src), str(self.png), cli="/nonexistent/drawio")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.png.read_bytes(), before)

    def test_a_due_export_without_the_cli_fails_naming_the_install(self) -> None:
        r = self.run_hook(str(self.src), cli="/nonexistent/drawio")
        self.assertEqual(r.returncode, 1)
        self.assertIn("just install_drawio", r.stdout + r.stderr)
        self.assertFalse(self.png.exists())

    def test_a_png_without_a_source_fails(self) -> None:
        self.src.unlink()
        self.png.write_bytes(png_with(SOURCE))
        r = self.run_hook(str(self.png))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no .drawio", r.stdout + r.stderr)

    def test_check_reports_a_stale_png_and_writes_nothing(self) -> None:
        self.png.write_bytes(png_with(SOURCE.replace("km-search", "old label")))
        before = self.png.read_bytes()
        r = self.run_hook("--check", str(self.src))
        self.assertEqual(r.returncode, 1)
        self.assertIn("stale", r.stdout)
        self.assertEqual(self.png.read_bytes(), before)

    def test_a_png_differing_only_in_a_cell_type_attribute_is_stale(self) -> None:
        self.src.write_text(with_type("new"))
        self.png.write_bytes(png_with(with_type("old")))
        self.assertFalse(ed.is_current(self.src))
        r = self.run_hook(str(self.src))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(ed.is_current(self.src))

    def test_a_png_with_a_corrupt_page_is_stale_and_exported_again(self) -> None:
        self.png.write_bytes(png_with(CORRUPT))
        self.assertFalse(ed.is_current(self.src))
        r = self.run_hook(str(self.src))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("exported", r.stdout)
        self.assertTrue(ed.is_current(self.src))

    def test_a_corrupt_source_fails_in_one_line_without_a_traceback(self) -> None:
        self.src.write_text(CORRUPT)
        for args in ((str(self.src),), ("--check", str(self.src))):
            with self.subTest(args=args):
                r = self.run_hook(*args)
                self.assertEqual(r.returncode, 1)
                self.assertNotIn("Traceback", r.stderr)
                lines = r.stdout.strip().splitlines()
                self.assertEqual(len(lines), 1, r.stdout)
                self.assertIn(str(self.src), lines[0])
                self.assertIn("corrupt", lines[0])
                self.assertFalse(self.png.exists())

    def test_check_passes_a_current_png(self) -> None:
        self.png.write_bytes(png_with(SOURCE))
        self.assertEqual(self.run_hook("--check", str(self.src)).returncode, 0)


@unittest.skipUnless(ed.find_cli(), "draw.io Desktop is not installed")
class RealCli(Base):
    def test_the_real_cli_export_is_current_and_stable(self) -> None:
        cli = ed.find_cli()
        self.assertEqual(self.run_hook(str(self.src), cli=cli).returncode, 1)
        first = self.png.read_bytes()
        self.assertTrue(ed.is_current(self.src))
        self.assertEqual(self.run_hook(str(self.src), cli=cli).returncode, 0)
        self.assertEqual(self.png.read_bytes(), first)


if __name__ == "__main__":
    unittest.main()
