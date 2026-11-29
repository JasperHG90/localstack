"""Export each changed .drawio diagram to the .drawio.png beside it.

A diagram's source is its .drawio file; the .drawio.png is draw.io's PNG
export with that source embedded, so the PNG renders on GitHub and opens in
draw.io again. Ported from initech-internal/knowledge-management. prek passes the
changed .drawio and .drawio.png files. For each diagram this decodes the XML
the PNG embeds and compares it with the source; when they differ, or the PNG
is missing, it runs the draw.io Desktop CLI and exits 1 so the new PNG gets
staged. A current PNG is left alone, so a run where every pair is current,
as in CI, needs no draw.io.

  python3 scripts/export_drawio.py [--check] FILE...

--check reports a missing or stale PNG and writes nothing. The CLI is
$DRAWIO_CLI, else drawio on PATH, else the macOS app; install it with
`just install_drawio`. On Linux without a display the export runs under
xvfb-run, with --no-sandbox because Electron refuses to start as root
without it. Standard library only.
"""

import argparse
import base64
import binascii
import os
import pathlib
import platform
import shutil
import struct
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Sequence
from typing import Any

SIGNATURE = b"\x89PNG\r\n\x1a\n"
KEYS = (b"mxGraphModel", b"mxfile")
MAC_APP = "/Applications/draw.io.app/Contents/MacOS/draw.io"
INSTALL = "just install_drawio"


class CorruptPage(Exception):
    """A compressed page whose text cannot be decoded."""


def embedded_xml(data: bytes) -> str | None:
    """The draw.io XML a PNG embeds, or None.

    draw.io Desktop writes a zlib zTXt chunk keyed mxGraphModel; the
    diagrams.net web app writes raw deflate. Both are read.
    """
    if not data.startswith(SIGNATURE):
        return None
    i = len(SIGNATURE)
    while i + 8 <= len(data):
        (length,) = struct.unpack(">I", data[i : i + 4])
        kind, body = data[i + 4 : i + 8], data[i + 8 : i + 8 + length]
        i += 12 + length
        if kind not in (b"tEXt", b"zTXt", b"iTXt") or b"\0" not in body:
            continue
        key, rest = body.split(b"\0", 1)
        if key not in KEYS:
            continue
        try:
            if kind == b"tEXt":
                text = rest
            elif kind == b"zTXt":
                text = inflate(rest[1:])
            else:
                compressed, rest = rest[0], rest[2:]
                text = rest.split(b"\0", 2)[2]
                if compressed:
                    text = inflate(text)
        except (zlib.error, IndexError):
            continue
        xml = urllib.parse.unquote(text.decode("utf-8", "replace"))
        if "<mxfile" in xml or "<mxGraphModel" in xml:
            return xml
    return None


def inflate(data: bytes) -> bytes:
    try:
        return zlib.decompress(data)
    except zlib.error:
        return zlib.decompress(data, -15)


def normalize(xml: str) -> list[tuple[tuple[str | None, str | None] | None, Any]]:
    """A canonical form of a diagram: each page's model, with attribute order,
    whitespace and page compression ignored.

    Only the pages are compared, never the mxfile root, so the attributes
    draw.io rewrites on save (host, modified, agent, etag, version) do not
    count; every attribute inside a page does. A compressed page that cannot
    be decoded raises CorruptPage."""
    root = ET.fromstring(xml.strip())
    pages = root.findall("diagram") if root.tag == "mxfile" else [root]
    out: list[tuple[tuple[str | None, str | None] | None, Any]] = []
    for page in pages:
        model = page if page.tag == "mxGraphModel" else page.find("mxGraphModel")
        page_text = (page.text or "").strip()
        if model is None and page_text:
            try:
                packed = base64.b64decode(page_text)
                text = zlib.decompress(packed, -15).decode()
            except (binascii.Error, zlib.error, UnicodeDecodeError) as error:
                raise CorruptPage(
                    f"page {page.get('name') or page.get('id')!r} cannot be decoded ({error})"
                ) from None
            model = ET.fromstring(urllib.parse.unquote(text))
        name = (page.get("id"), page.get("name")) if page.tag == "diagram" else None
        out.append((name, canon(model) if model is not None else None))
    return out


def canon(element: ET.Element) -> tuple[Any, ...]:
    attrs = tuple(sorted(element.attrib.items()))
    return (
        element.tag,
        attrs,
        (element.text or "").strip(),
        tuple(canon(c) for c in element),
    )


def is_current(source: pathlib.Path) -> bool:
    """Whether the PNG beside source embeds the same diagram.

    A source that cannot be decoded raises CorruptPage: exporting cannot fix
    it. A PNG whose copy cannot be read is stale, and exporting fixes it."""
    try:
        text = source.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise CorruptPage(f"not UTF-8 ({error})") from None
    try:
        want = normalize(text)
    except ET.ParseError:
        return False
    png = png_of(source)
    if not png.exists():
        return False
    xml = embedded_xml(png.read_bytes())
    try:
        return xml is not None and normalize(xml) == want
    except (ET.ParseError, CorruptPage):
        return False


def png_of(source: pathlib.Path) -> pathlib.Path:
    return source.with_name(source.name + ".png")


def find_cli() -> str | None:
    """$DRAWIO_CLI when set (and only it), else drawio on PATH, else the macOS app."""
    if os.environ.get("DRAWIO_CLI"):
        cli = os.environ["DRAWIO_CLI"]
        return cli if os.access(cli, os.X_OK) else None
    for candidate in (shutil.which("drawio"), MAC_APP):
        if candidate and os.access(candidate, os.X_OK):
            return candidate
    return None


def sources_of(paths: Sequence[str]) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """The .drawio sources behind the given files, and the PNGs that have none."""
    sources: list[pathlib.Path] = []
    orphans: list[pathlib.Path] = []
    for name in paths:
        path = pathlib.Path(name)
        if path.name.endswith(".drawio.png"):
            source = path.with_name(path.name[: -len(".png")])
            if not source.exists():
                orphans.append(path)
                continue
        elif path.name.endswith(".drawio"):
            source = path
        else:
            continue
        if source not in sources:
            sources.append(source)
    return sources, orphans


def export_command(cli: str, source: pathlib.Path, png: pathlib.Path) -> list[str]:
    """The draw.io CLI call that writes png from source, wrapped for a headless Linux."""
    cmd = [cli, "-x", "-f", "png", "-e", "-o", str(png)]
    if platform.system() == "Linux":
        cmd.append("--no-sandbox")
    cmd.append(str(source))
    if (
        platform.system() == "Linux"
        and not os.environ.get("DISPLAY")
        and shutil.which("xvfb-run")
    ):
        cmd = ["xvfb-run", "-a", *cmd]
    return cmd


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="report a missing or stale PNG; write nothing",
    )
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)

    sources, orphans = sources_of(args.files)
    failed = False
    for png in orphans:
        print(
            f"{png}: no .drawio source beside it; commit the diagram's .drawio and let this hook export the PNG"
        )
        failed = True

    due: list[pathlib.Path] = []
    for source in sources:
        try:
            if not is_current(source):
                due.append(source)
        except CorruptPage as error:
            print(f"{source}: corrupt diagram: {error}; fix or re-save it in draw.io")
            failed = True
    if args.check:
        for source in due:
            print(
                f"{png_of(source)}: missing or stale against {source}; run python3 scripts/export_drawio.py {source}"
            )
        return 1 if failed or due else 0
    if not due:
        return 1 if failed else 0

    cli = find_cli()
    if cli is None:
        for source in due:
            print(
                f"{png_of(source)}: missing or stale, and the draw.io CLI is not installed: {INSTALL}"
            )
        return 1
    for source in due:
        png = png_of(source)
        run = subprocess.run(
            export_command(cli, source, png),
            capture_output=True,
            text=True,
            check=False,
        )
        if run.returncode != 0 or not is_current(source):
            print(
                f"{png}: draw.io export failed: {run.stderr.strip() or run.stdout.strip()}"
            )
        else:
            print(f"{png}: exported from {source}; stage it")
    # A file was written (or an export failed): either way the commit must not go ahead as is.
    return 1


if __name__ == "__main__":
    sys.exit(main())
