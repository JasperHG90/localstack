"""No image reference in either Terraform root carries both a tag and a digest.

The podman driver refuses `name:tag@sha256:...` at run time with `unsupported
transport`, after every other gate has passed. Pin by digest alone and keep
the version in a comment, as `acme.hcl` does.
"""

import re
from pathlib import Path

import pytest

DEPLOYMENTS = Path(__file__).resolve().parents[2] / "deployments"
TAG_AND_DIGEST = re.compile(r'"([^"\s]+:[\w.-]+@sha256:[0-9a-f]{64})"')
FILES = sorted(
    p for p in DEPLOYMENTS.rglob("*") if p.suffix in {".hcl", ".tf"} and ".terraform" not in p.parts
)


def test_the_scan_reaches_the_jobspecs() -> None:
    assert any(p.name == "openfga.hcl" for p in FILES)


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(DEPLOYMENTS)))
def test_no_image_is_pinned_by_tag_and_digest(path: Path) -> None:
    assert TAG_AND_DIGEST.findall(path.read_text()) == []
