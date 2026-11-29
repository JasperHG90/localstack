"""The C4 diagrams in .okf/architecture/cluster-c4/ stay in step with the
Terraform: every Nomad job either root deploys is a box on some container
diagram, and a staged (commented-out) job is not.

The diagrams are draw.io exports with the source embedded in the PNG, so
these tests read that source back rather than the pixels."""

from __future__ import annotations

import base64
import re
import struct
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PAGE = REPO / ".okf" / "architecture" / "cluster-c4.md"
ROOTS = (
    REPO / "deployments" / "infrastructure" / "services.tf",
    REPO / "deployments" / "applications" / "services.tf",
)
DIAGRAMS = ("context", "edge", "data", "ai", "observability")
CONTAINER_DIAGRAMS = ("edge", "data", "ai", "observability")


def image_path(name: str) -> Path:
    return PAGE.parent / "cluster-c4" / f"{name}.drawio.png"


def embedded_xml(png: Path) -> str:
    """The draw.io XML in a PNG's zTXt, tEXt or iTXt chunk."""
    data = png.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{png} is not a PNG"
    pos = 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        ctype = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype not in (b"tEXt", b"zTXt", b"iTXt"):
            continue
        key, _, rest = body.partition(b"\x00")
        if key not in (b"mxGraphModel", b"mxfile"):
            continue
        if ctype == b"tEXt":
            return urllib.parse.unquote(rest.decode("latin-1"))
        if ctype == b"zTXt":
            return urllib.parse.unquote(zlib.decompress(rest[1:]).decode("utf-8"))
        compressed, rest = rest[0], rest[2:]
        _lang, _, rest = rest.partition(b"\x00")
        _tkey, _, text = rest.partition(b"\x00")
        raw = zlib.decompress(text) if compressed else text
        return urllib.parse.unquote(raw.decode("utf-8"))
    raise AssertionError(f"{png} carries no embedded draw.io diagram")


def cells(png: Path) -> list[ET.Element]:
    """Every mxCell in the file, with a wrapper's id and label copied onto it."""
    root = ET.fromstring(embedded_xml(png))
    found = []
    for diagram in root.iter("diagram"):
        model = diagram.find("mxGraphModel")
        if model is None:
            inflated = zlib.decompress(base64.b64decode((diagram.text or "").strip()), -15)
            model = ET.fromstring(urllib.parse.unquote(inflated.decode("utf-8")))
        for el in model.iter():
            inner = el.find("mxCell")
            if el.tag == "mxCell":
                found.append(el)
            elif inner is not None:
                inner.set("id", el.get("id", ""))
                inner.set("value", el.get("label", ""))
                found.append(inner)
    return found


def vertex_ids(name: str) -> set[str]:
    return {c.get("id", "") for c in cells(image_path(name)) if c.get("vertex") == "1"}


def deployed_jobs() -> set[str]:
    jobs = set()
    for root in ROOTS:
        for line in root.read_text().splitlines():
            m = re.match(r'resource "nomad_job" "([^"]+)"', line)
            if m:
                jobs.add(m.group(1))
    return jobs


def test_page_embeds_the_five_diagrams_and_no_mermaid() -> None:
    text = PAGE.read_text()
    assert "```mermaid" not in text, "cluster-c4.md still holds a Mermaid block"
    linked = re.findall(r"!\[[^\]]*\]\(cluster-c4/([a-z]+)\.drawio\.png\)", text)
    assert sorted(linked) == sorted(DIAGRAMS), linked


def test_page_images_exist_and_carry_a_diagram() -> None:
    for name in DIAGRAMS:
        png = image_path(name)
        assert png.is_file(), f"missing {png}"
        assert any(c.get("vertex") == "1" for c in cells(png)), f"{png} has no shapes"


def test_edges_have_ends_and_labels_and_no_label_width() -> None:
    for name in DIAGRAMS:
        all_cells = cells(image_path(name))
        ids = {c.get("id") for c in all_cells}
        for c in all_cells:
            cid = c.get("id")
            assert "labelWidth" not in (c.get("style") or ""), f"{name}: {cid}"
            if c.get("edge") != "1":
                continue
            assert c.get("source") in ids, f"{name}: edge {cid} has no source"
            assert c.get("target") in ids, f"{name}: edge {cid} has no target"
            label = re.sub(r"<[^>]+>", "", c.get("value") or "").strip()
            assert label, f"{name}: edge {cid} has no label"


def test_every_nomad_job_has_containers() -> None:
    jobs = deployed_jobs()
    assert "hermes" in jobs and "seaweedfs" in jobs, "job parser found nothing"
    drawn = set().union(*(vertex_ids(n) for n in CONTAINER_DIAGRAMS))
    missing = jobs - drawn
    assert not missing, f"nomad_job resources with no box: {sorted(missing)}"


def test_memex_not_in_containers() -> None:
    assert "memex" not in deployed_jobs(), "memex is deployed again: drop this test"
    for name in CONTAINER_DIAGRAMS:
        assert not [i for i in vertex_ids(name) if "memex" in i.lower()], name
