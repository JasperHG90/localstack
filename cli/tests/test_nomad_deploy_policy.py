"""The `deploy` Nomad ACL policy that `localstack login` brokers to the operator.

`nomad alloc logs` needs `read-logs`, and the policy must stay narrow
otherwise: no file reads, no exec, no node or cluster access. The docs tests
check that the pages listing what the token can do match the policy.
"""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACHINE_ROLES = REPO_ROOT / "deployments" / "infrastructure" / "machine_roles.tf"
HEADER = 'resource "nomad_acl_policy" "deploy" {'

KEPT = {
    "submit-job",
    "read-job",
    "dispatch-job",
    "host-volume-create",
    "host-volume-register",
    "host-volume-read",
    "host-volume-write",
    "host-volume-delete",
}
WITHHELD = {"read-fs", "alloc-exec", "alloc-node-exec", "alloc-lifecycle", "list-jobs"}


def _rules() -> str:
    text = MACHINE_ROLES.read_text()
    start = text.find(HEADER)
    if start == -1:
        pytest.fail(f"no `{HEADER}` block; the check cannot run")
    match = re.search(r"<<-EOT\n(.*?)\n\s*EOT\n", text[start:], re.S)
    if match is None:
        pytest.fail("the deploy policy has no rules_hcl heredoc")
    return "\n".join(line.split("#", 1)[0] for line in match.group(1).splitlines())


def _default_namespace_capabilities(rules: str) -> set[str]:
    match = re.search(r'namespace\s+"default"\s*\{\s*capabilities\s*=\s*\[(.*?)\]', rules, re.S)
    if match is None:
        pytest.fail('no namespace "default" capabilities list in the deploy policy')
    return set(re.findall(r'"([^"]+)"', match.group(1)))


def test_deploy_policy_grants_read_logs() -> None:
    assert "read-logs" in _default_namespace_capabilities(_rules())


def test_deploy_policy_keeps_its_existing_capabilities() -> None:
    assert _default_namespace_capabilities(_rules()) >= KEPT


def test_deploy_policy_withholds_file_reads_exec_and_listing() -> None:
    rules = _rules()
    assert not _default_namespace_capabilities(rules) & WITHHELD
    for capability in WITHHELD:
        assert f'"{capability}"' not in rules


@pytest.mark.parametrize("block", ["node", "agent", "operator"])
def test_deploy_policy_has_no_cluster_block(block: str) -> None:
    assert not re.search(rf"^\s*{block}\s*\{{", _rules(), re.M)


def _comment_above_policy() -> str:
    text = MACHINE_ROLES.read_text()
    before = text[: text.find(HEADER)].splitlines()
    comment: list[str] = []
    for line in reversed(before):
        if not line.startswith("###"):
            break
        comment.append(line)
    return "\n".join(reversed(comment))


def test_docs_policy_comment_does_not_call_granted_capabilities_withheld() -> None:
    comment = _comment_above_policy()
    withheld_clause = re.search(r"no alloc-exec.*?no node", comment, re.S)
    assert withheld_clause is not None, "the comment no longer lists what it withholds"
    assert "read-logs" not in withheld_clause.group(0)
    assert "dispatch-job" not in withheld_clause.group(0)


def test_docs_terraform_roots_lists_read_logs_in_the_deploy_policy() -> None:
    page = (REPO_ROOT / ".okf" / "components" / "terraform-roots.md").read_text()
    bullet = re.search(r"- The Nomad `deploy` policy.*?(?=\n- |\n\n)", page, re.S)
    assert bullet is not None
    assert "`read-logs`" in bullet.group(0)


@pytest.mark.parametrize(
    "page",
    [".okf/components/gcs-backups.md", "docs/reference/gcs-backups.md"],
)
def test_docs_gcs_backups_does_not_say_the_token_cannot_read_logs(page: str) -> None:
    text = " ".join((REPO_ROOT / page).read_text().split())
    assert not re.search(r"cannot read alloc logs", text)
