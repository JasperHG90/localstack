"""Drift test: applications jobspecs take bucket names from the bucket resource.

Every SeaweedFS bucket is `aws_s3_bucket.seaweedfs[<name>]`, keyed by
`local.buckets` in `deployments/applications/storage.tf`. A job that types the
name by hand misses a rename and gives Terraform no dependency on the bucket,
so `services.tf` passes `aws_s3_bucket.seaweedfs["<name>"].bucket` into each
template instead. This test fails when a file under
`deployments/applications/services/` sets a bucket key to a literal name from
that map.

The infrastructure root's jobspecs are out of scope: that root cannot reference
a resource in this one, and `test_backup_coverage.py` checks its names.
"""

import re
from pathlib import Path

import pytest

from tests.test_backup_coverage import _declared_buckets

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVICES = REPO_ROOT / "deployments" / "applications" / "services"

# Ticket tempo-removal deletes this file; the entry is inert once it is gone.
EXEMPT = {"tempo.hcl"}

# A key with `bucket` in its name, set with `=` (HCL) or `:` (YAML, JSON).
BUCKET_KEY = re.compile(r"""(?i)^\s*["']?[\w.-]*bucket[\w.-]*["']?\s*[:=]\s*(.*?)\s*,?\s*$""")
LITERAL = re.compile(r"""^["']?([A-Za-z0-9_-]+)["']?$""")


def _bucket_values(text: str) -> list[str]:
    """The right-hand side of every bucket key outside a comment line."""
    values = []
    for line in text.splitlines():
        if line.lstrip().startswith(("#", "//")):
            continue
        key = BUCKET_KEY.match(line)
        if key:
            values.append(key.group(1))
    return values


def _hardcoded(text: str, buckets: set[str]) -> list[str]:
    """The bucket values in `text` that are a literal name from `buckets`."""
    found = []
    for value in _bucket_values(text):
        literal = LITERAL.match(value)
        if literal and literal.group(1) in buckets:
            found.append(literal.group(1))
    return found


def _service_files() -> list[Path]:
    return [p for p in sorted(SERVICES.rglob("*")) if p.is_file() and p.name not in EXEMPT]


def test_no_service_file_hardcodes_a_bucket_name() -> None:
    buckets = _declared_buckets()
    keys = 0
    offenders = []
    for path in _service_files():
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        keys += len(_bucket_values(text))
        offenders += [f"{path.relative_to(REPO_ROOT)}: {b}" for b in _hardcoded(text, buckets)]
    if keys < 5:
        pytest.fail(
            f"found {keys} bucket keys under {SERVICES}, want 5 or more: the check is vacuous"
        )
    assert not offenders, (
        'pass aws_s3_bucket.seaweedfs["<name>"].bucket into the template in '
        f"deployments/applications/services.tf instead of a literal: {offenders}"
    )


@pytest.mark.parametrize(
    "line",
    [
        '        ZO_S3_BUCKET_NAME = "openobserve"',
        "            bucket: registry",
        "            bucketnames: loki",
        '        "bucket": "openviking-v2",',
    ],
)
def test_detects_a_literal_bucket_name(line: str) -> None:
    assert _hardcoded(line, {"openobserve", "registry", "loki", "openviking-v2"})


@pytest.mark.parametrize(
    "line",
    [
        '        # ZO_S3_BUCKET_NAME = "openobserve"',
        '        ZO_S3_BUCKET_NAME = "${openobserve_bucket}"',
        "            bucket: ${registry_bucket}",
        '        "bucket": "${openviking_bucket}",',
        '        S3_BUCKET = "not-a-bucket"',
    ],
)
def test_detects_no_reference_comment_or_unknown_name(line: str) -> None:
    assert not _hardcoded(line, {"openobserve", "registry", "openviking-v2"})
