"""Risk 3 desk check: can vault-plugin-secrets-github v2.4.0 pin a token to five
permissions, and do GitHub's docs say such a token cannot create a repo, see an
org it is not installed on, or edit .github/workflows? Unauthenticated GETs only.
Exits 0 only when every claim is found in source/docs."""

import sys
import urllib.request

PLUGIN = "https://raw.githubusercontent.com/martinbaillie/vault-plugin-secrets-github/v2.4.0/"
DOCS = "https://docs.github.com/api/article/body?pathname=/en/"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "spike-check"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def section(text, heading):
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end != -1 else None]


failures = []


def check(name, ok, evidence):
    print(("PASS " if ok else "FAIL ") + name + "\n     " + evidence)
    if not ok:
        failures.append(name)


# (a) plugin
tps = get(PLUGIN + "github/path_token_permission_set.go")
path_go = get(PLUGIN + "github/path.go")
readme = get(PLUGIN + "README.org")
check(
    "a1 token/<set> mints from the stored set only",
    "opts := ps.TokenRequest" in tps and "client.Token(ctx, opts)" in tps,
    "path_token_permission_set.go: opts := ps.TokenRequest; client.Token(ctx, opts)",
)
check(
    "a2 token/<set> refuses any request field but the set name (400)",
    tps.count("withFieldValidator(b.pathTokenPermissionSetWrite)") == 3
    and "unknownFields = append" in path_go
    and "logical.CodedError(400" in path_go,
    "all 3 ops wrapped in withFieldValidator; schema holds only 'permissionset'",
)
check(
    "a3 a permission set stores a permissions map",
    '"permissions": {"metadata": "read", "pull_requests": "write"}' in readme,
    "README.org permission set example",
)
check(
    "a4 CAVEAT: the plain /github/token path takes caller-chosen permissions",
    "vault write /github/token permissions=pull_requests=write" in readme,
    "so the Vault policy must grant only github/token/<set>, never github/token",
)

# (b) GitHub docs
perms = get(DOCS + "rest/authentication/permissions-required-for-github-apps")
iat = get(DOCS + "rest/authentication/endpoints-available-for-github-app-installation-access-tokens")
gen = get(DOCS + "apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app")
choose = get(DOCS + "apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app")

admin = section(perms, '## Repository permissions for "Administration"')
create = section(perms, '## Repository permissions for "Repository creation"')
actions = section(perms, '## Repository permissions for "Actions"')
workflows = section(perms, '## Repository permissions for "Workflows"')
contents = section(perms, '## Repository permissions for "Contents"')

check(
    "b1 POST /user/repos works with an installation token (IAT) ...",
    "* [`POST /user/repos`]" in iat,
    "listed on endpoints-available-for-github-app-installation-access-tokens",
)
check(
    "b2 ... but needs Administration or Repository creation write, neither in our five",
    "| `POST /user/repos` | write | UAT, IAT |" in admin
    and "| `POST /user/repos` | write | UAT, IAT |" in create
    and "POST /user/repos" not in contents + actions,
    'POST /user/repos under "Administration" and "Repository creation" only',
)
check(
    "b3 an installation token cannot reach repos outside the installation",
    "cannot be granted access to repositories that the installation was not granted access to" in gen,
    "generating-an-installation-access-token-for-a-github-app",
)
check(
    "b4 rerun and workflow_dispatch need Actions write",
    "| `POST /repos/{owner}/{repo}/actions/runs/{run_id}/rerun` | write | UAT, IAT |" in actions
    and "| `POST /repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches` | write | UAT, IAT |" in actions,
    'both rows under "Actions" write',
)
check(
    "b5 editing .github/workflows needs the Workflows permission, not just Contents",
    "edit Actions files in the `.github/workflows` directory, request the \"Workflows\" repository permission" in choose
    and "| `PUT /repos/{owner}/{repo}/contents/{path}` | write | UAT, IAT | ✓ |" in workflows,
    "choosing-permissions-for-a-github-app; contents PUT also listed under Workflows",
)

print(f"\n{len(failures)} failed")
sys.exit(1 if failures else 0)
