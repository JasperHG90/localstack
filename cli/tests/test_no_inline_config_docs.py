"""No JSON or YAML document is written inline in Terraform or a jobspec.

A document a job or Vault reads lives in its own file in its native format,
beside the file that uses it, and the root's `.tf` loads it and decodes it, so
a malformed file fails `terraform plan`. The decision record is "A JSON or
YAML document lives in its own file, loaded and decoded by Terraform" in
.okf/decisions/. Three shapes count as inline: a heredoc whose body is a JSON
or YAML document, a heredoc line that sets a variable to a JSON object or
array, and a quoted string literal that starts with escaped JSON.
"""

import json
import re
from pathlib import Path

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENTS = REPO_ROOT / "deployments"
ROOTS = ("applications", "infrastructure")

# Jobs another ticket is deleting; drop each line when its ticket lands.
BEING_REMOVED = {
    "deployments/applications/services/loki.hcl": "loki-removal",
}

HEREDOC = re.compile(r"<<-?([A-Za-z_]+)[ \t]*\n(.*?)^[ \t]*\1[ \t]*$", re.S | re.M)
# A consul-template action or a Vault identity-template placeholder.
ACTION = re.compile(r"\{\{.*?\}\}")
TF_INTERPOLATION = re.compile(r"\$\{[^}]*\}")
TOML_TABLE = re.compile(r"^\[[\w.\- ]+\]$")
JSON_ENV_VALUE = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_]*=['\"]?[\[{]")
ESCAPED_JSON_LITERAL = re.compile(r'"\[?\{\\"')


def inline_kind(body: str) -> str | None:
    """The kind of document a heredoc body is, or None when it is not one."""
    text = ACTION.sub("", body)
    if any(JSON_ENV_VALUE.match(line) for line in text.splitlines()):
        return "json env value"
    lines = [s for s in text.splitlines() if s.strip() and not s.lstrip().startswith("#")]
    if not lines:
        return None
    first = lines[0].strip()
    if first.startswith("{") or (first.startswith("[") and not TOML_TABLE.match(first)):
        return "json"
    try:
        doc = yaml.safe_load(TF_INTERPOLATION.sub("x", "\n".join(lines)))
    except yaml.YAMLError:
        return None
    return "yaml" if isinstance(doc, dict) else None


def inline_documents(text: str) -> list[tuple[int, str]]:
    """(line, kind) for every inline document in a jobspec or .tf file."""
    found = []
    for match in HEREDOC.finditer(text):
        kind = inline_kind(match.group(2))
        if kind:
            found.append((text.count("\n", 0, match.start()) + 1, kind))
    for match in ESCAPED_JSON_LITERAL.finditer(text):
        found.append((text.count("\n", 0, match.start()) + 1, "escaped json literal"))
    return found


def _checked_files() -> list[Path]:
    files = []
    for root in ROOTS:
        files += sorted((DEPLOYMENTS / root).glob("*.tf"))
        files += sorted((DEPLOYMENTS / root / "services").glob("*.hcl"))
    return files


@pytest.mark.parametrize("path", _checked_files(), ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_no_heredoc_holds_a_document(path: Path) -> None:
    rel = str(path.relative_to(REPO_ROOT))
    if rel in BEING_REMOVED:
        pytest.skip(f"ticket {BEING_REMOVED[rel]} deletes this job")
    found = inline_documents(path.read_text())
    assert not found, (
        f"{rel} writes documents inline at {found}; move each to a native file "
        "the root loads and decodes"
    )


@pytest.mark.parametrize(
    "body",
    [
        '{\n  "a": 1\n}\n',
        '{{- with secret "kv/x" }}\n{"auths":{"h":{"auth":"{{ .Data.data.a }}"}}}\n{{- end }}\n',
        '[{"name": "x"}]\n',
        "server:\n  port: 1\nlog: info\n",
        "# a comment\nglobal:\n  scrape_interval: 30s\n",
        '{{- with secret "kv/x" }}\nKEYS=\'[{"secret":"{{ .Data.data.k }}"}]\'\n{{- end }}\n',
    ],
    ids=["json", "json-in-action", "json-array", "yaml", "yaml-after-comment", "json-env-value"],
)
def test_detector_flags_an_inline_document(body: str) -> None:
    assert inline_documents(f"data = <<-EOF\n{body}EOF\n")


def test_detector_flags_an_escaped_json_literal() -> None:
    assert inline_documents('template = "{\\"email\\":{{identity.entity.metadata.email}}}"\n')


@pytest.mark.parametrize(
    "body",
    [
        'FOO=bar\n{{- with secret "kv/x" }}\nPASSWORD={{ .Data.data.p }}\n{{- end }}\n',
        "EMBARK_MODELS='${embark_models}'\n",
        "[seaweedfs]\ntype = s3\nprovider = SeaweedFS\n",
        "[default]\ncredential_process = /local/s3-creds.sh\n",
        "server_name: nats\nlisten: 0.0.0.0:4222\n\njetstream {\n  store_dir: /data\n}\n",
        "set -eu\nfor i in $(seq 1 3); do\n  echo $i\ndone\n",
        '"""A provider."""\nimport os\n\n\ndef f() -> None:\n    pass\n',
        "${tiles_json}\n",
        'path "kv/data/x" {\n  capabilities = ["read"]\n}\n',
    ],
    ids=["env", "env-var-ref", "toml", "ini", "nats", "shell", "python", "variable", "policy"],
)
def test_detector_passes_a_non_document(body: str) -> None:
    assert not inline_documents(f"data = <<-EOF\n{body}EOF\n")


# (file, format, how its root loads it). "round-trip" decodes and re-encodes
# it; "verbatim" loads it unchanged into a local that a precondition decodes,
# because the encoder would escape the quotes inside its {{ }} actions.
MOVED = [
    ("applications/services/bifrost/config.json", "json", "round-trip"),
    ("applications/services/hermes/config.yaml", "yaml", "round-trip"),
    ("applications/services/hermes/plugin.yaml", "yaml", "round-trip"),
    ("applications/services/registry/config.yml", "yaml", "round-trip"),
    ("applications/services/registry-ui/registry.json", "json", "round-trip"),
    ("applications/services/embark/credentials.json", "json", "round-trip"),
    ("applications/services/embark/auth-keys.json", "json", "round-trip"),
    ("infrastructure/services/seaweedfs/s3.json", "json", "round-trip"),
    ("infrastructure/services/prometheus/prometheus.yml", "yaml", "verbatim"),
    ("infrastructure/services/otel-hostmetrics/config.yaml", "yaml", "verbatim"),
    ("infrastructure/oidc/openviking.json", "json", "verbatim"),
    ("infrastructure/oidc/groups.json", "json", "verbatim"),
    ("infrastructure/oidc/email.json", "json", "verbatim"),
]


def _root_tf(rel: str) -> str:
    root = DEPLOYMENTS / rel.split("/", 1)[0]
    return "\n".join(p.read_text() for p in sorted(root.glob("*.tf")))


@pytest.mark.parametrize(("rel", "fmt", "load"), MOVED, ids=[m[0] for m in MOVED])
def test_moved_document_parses(rel: str, fmt: str, load: str) -> None:
    text = ACTION.sub("0", (DEPLOYMENTS / rel).read_text())
    doc = json.loads(text) if fmt == "json" else yaml.safe_load(text)
    assert isinstance(doc, (dict, list)), f"{rel} is not a {fmt} document"


@pytest.mark.parametrize(("rel", "fmt", "load"), MOVED, ids=[m[0] for m in MOVED])
def test_moved_document_is_decoded_by_its_root(rel: str, fmt: str, load: str) -> None:
    tf = _root_tf(rel)
    path = re.escape('"${path.module}/' + rel.split("/", 1)[1] + '"')
    if load == "round-trip":
        assert re.search(rf"{fmt}decode\(\s*(?:file|templatefile)\(\s*{path}", tf), (
            f"{rel} is not loaded through {fmt}decode"
        )
        return
    local = re.search(rf"(\w+)\s*=\s*(?:trimspace\()?(?:file|templatefile)\(\s*{path}", tf)
    assert local, f"{rel} is not loaded into a local"
    assert re.search(rf"can\({fmt}decode\(replace\(local\.{local.group(1)}\b", tf), (
        f"no precondition decodes local.{local.group(1)} ({rel})"
    )
