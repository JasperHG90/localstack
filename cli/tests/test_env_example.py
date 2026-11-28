"""The devcontainer's example env ships no root tokens.

Tokens come from `localstack login`, then `eval "$(localstack env)"`. An
example that sets them teaches a root token in every shell as the default.
"""

import re

from tests.fixtures.seaweedfs_iam import REPO_ROOT

ENV_EXAMPLE = REPO_ROOT / ".devcontainer" / ".env.example"
TOKENS = ("VAULT_TOKEN", "NOMAD_TOKEN", "CONSUL_HTTP_TOKEN")


def test_env_example_sets_no_tokens() -> None:
    assigned = [
        name
        for line in ENV_EXAMPLE.read_text().splitlines()
        for name in TOKENS
        if re.match(rf"\s*(export\s+)?{name}\s*=", line)
    ]
    assert assigned == []
