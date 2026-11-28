"""The C4 diagrams in .okf/architecture/cluster-c4.md stay in step with the
Terraform: every Nomad job either root deploys is a container on some
Container diagram, and a staged (commented-out) job is not."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PAGE = REPO / ".okf" / "architecture" / "cluster-c4.md"
ROOTS = (
    REPO / "deployments" / "infrastructure" / "services.tf",
    REPO / "deployments" / "applications" / "services.tf",
)

C4_MACROS = {
    "Person",
    "Person_Ext",
    "System",
    "System_Ext",
    "SystemDb",
    "SystemDb_Ext",
    "SystemQueue",
    "SystemQueue_Ext",
    "Container",
    "Container_Ext",
    "ContainerDb",
    "ContainerDb_Ext",
    "ContainerQueue",
    "ContainerQueue_Ext",
    "Component",
    "Component_Ext",
    "ComponentDb",
    "ComponentDb_Ext",
    "ComponentQueue",
    "ComponentQueue_Ext",
    "Boundary",
    "Enterprise_Boundary",
    "System_Boundary",
    "Container_Boundary",
    "Deployment_Node",
    "Node",
    "Node_L",
    "Node_R",
    "Rel",
    "BiRel",
    "Rel_U",
    "Rel_D",
    "Rel_L",
    "Rel_R",
    "Rel_Up",
    "Rel_Down",
    "Rel_Left",
    "Rel_Right",
    "Rel_Back",
    "RelIndex",
    "UpdateLayoutConfig",
    "UpdateElementStyle",
    "UpdateRelStyle",
}
CONTAINER_MACROS = {
    "Container",
    "ContainerDb",
    "ContainerQueue",
}
DIAGRAM_TYPES = ("C4Context", "C4Container", "C4Component", "C4Dynamic", "C4Deployment")


def mermaid_blocks() -> list[str]:
    return re.findall(r"```mermaid\n(.*?)```", PAGE.read_text(), re.DOTALL)


def blocks_of(kind: str) -> list[str]:
    return [b for b in mermaid_blocks() if b.lstrip().startswith(kind)]


def macro_calls(block: str) -> list[tuple[str, str]]:
    """(macro, first argument) for every statement line that calls a macro."""
    calls = []
    for line in block.splitlines():
        m = re.match(r"\s*([A-Za-z_]+)\(\s*([^,)\s]*)", line)
        if m:
            calls.append((m.group(1), m.group(2)))
    return calls


def deployed_jobs() -> set[str]:
    jobs = set()
    for root in ROOTS:
        for line in root.read_text().splitlines():
            m = re.match(r'resource "nomad_job" "([^"]+)"', line)
            if m:
                jobs.add(m.group(1))
    return jobs


def container_aliases() -> set[str]:
    return {
        alias
        for block in blocks_of("C4Container")
        for macro, alias in macro_calls(block)
        if macro in CONTAINER_MACROS
    }


def test_page_has_a_context_and_a_container_diagram() -> None:
    assert blocks_of("C4Context"), "no C4Context block"
    assert blocks_of("C4Container"), "no C4Container block"


def test_every_block_is_a_titled_c4_diagram() -> None:
    for block in mermaid_blocks():
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        assert lines[0] in DIAGRAM_TYPES, lines[0]
        assert lines[1].startswith("title "), lines[:2]


def test_every_macro_is_a_mermaid_c4_macro() -> None:
    for block in mermaid_blocks():
        unknown = {m for m, _ in macro_calls(block)} - C4_MACROS
        assert not unknown, unknown


def test_every_rel_names_defined_aliases() -> None:
    for block in mermaid_blocks():
        defined = {
            alias
            for macro, alias in macro_calls(block)
            if not macro.startswith(("Rel", "BiRel", "Update"))
        }
        for line in block.splitlines():
            m = re.match(r"\s*(?:Rel\w*|BiRel)\(\s*(\w+)\s*,\s*(\w+)", line)
            if m:
                assert {m.group(1), m.group(2)} <= defined, line.strip()


def test_every_nomad_job_has_containers() -> None:
    jobs = deployed_jobs()
    assert "hermes" in jobs and "seaweedfs" in jobs, "job parser found nothing"
    missing = jobs - container_aliases()
    assert not missing, f"nomad_job resources with no container: {sorted(missing)}"


def test_memex_not_in_containers() -> None:
    assert "memex" not in deployed_jobs(), "memex is deployed again: drop this test"
    for block in blocks_of("C4Container"):
        for macro, alias in macro_calls(block):
            if macro in CONTAINER_MACROS:
                assert "memex" not in alias.lower(), alias
