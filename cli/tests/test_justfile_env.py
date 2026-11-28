"""Deployment recipes that load the session's tokens must be shebang recipes.

`just` runs each line of a plain recipe in a new shell, so a line that runs
`eval "$(localstack env)"` exports nothing to the `terraform` line after it.
A `#!` recipe runs as one script, and the export reaches the rest of it.
"""

import re
from pathlib import Path

import pytest

from tests.fixtures.seaweedfs_iam import REPO_ROOT

JUSTFILES = [
    REPO_ROOT / "deployments" / "infrastructure" / "justfile",
    REPO_ROOT / "deployments" / "applications" / "justfile",
]
RECIPE_HEADER = re.compile(r"^([A-Za-z_][\w-]*)\b[^:]*:(?!=)")


def recipes(text: str) -> dict[str, list[str]]:
    """Map each recipe name to its indented body lines."""
    found: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        if line and not line[0].isspace():
            header = RECIPE_HEADER.match(line)
            current = header.group(1) if header and not line.startswith("#") else None
            if current:
                found[current] = []
        elif current and line.strip():
            found[current].append(line.strip())
    return found


def test_recipes_parser_reads_bodies() -> None:
    text = 'set shell := ["bash"]\n\ninit:\n    eval "$(localstack env)"\n    terraform init\n'
    assert recipes(text) == {"init": ['eval "$(localstack env)"', "terraform init"]}


def test_recipes_parser_reads_recipes_with_parameter_defaults() -> None:
    text = (
        "alias a := apply\n\n"
        'apply refresh="true" target="":\n'
        "    #!/usr/bin/env bash\n"
        '    eval "$(localstack env)"\n'
    )
    assert recipes(text) == {"apply": ["#!/usr/bin/env bash", 'eval "$(localstack env)"']}


@pytest.mark.parametrize("justfile", JUSTFILES, ids=lambda p: p.parent.name)
def test_every_recipe_that_loads_tokens_is_a_shebang_recipe(justfile: Path) -> None:
    plain = [
        name
        for name, body in recipes(justfile.read_text()).items()
        if any("localstack env" in line for line in body) and not body[0].startswith("#!")
    ]
    assert plain == [], f"{justfile}: recipes {plain} lose the exported tokens"
