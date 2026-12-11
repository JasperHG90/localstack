"""scripts/tf_validate.sh inits a root only when it has no .terraform/.

A fresh root inits from a provider directory every checkout shares, so a
registry outage cannot turn a correct tree red once the providers are there.
Only a miss fetches from the registry, through a staging directory, so a fill
cut off partway never leaves a partial entry in the shared directory.

A failed init must not leave a .terraform/ behind: the next run would skip
init and fail on missing providers until someone deleted it by hand.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "tf_validate.sh"
ROOTS = ["deployments/infrastructure", "deployments/applications"]
ENTRY = "registry.terraform.io/example/fake/1.0.0/linux_amd64"
OTHER = "registry.terraform.io/example/other/2.0.0/linux_amd64"

# Records each call as "<root> <subcommand> <args...>", plus the
# TF_PLUGIN_CACHE_DIR a networked init fills. An init with -plugin-dir passes
# only when that directory holds ENTRY. A networked init writes ENTRY and
# OTHER into TF_PLUGIN_CACHE_DIR, then fails when STUB_FETCH_FAIL is set, as a
# download cut off partway does.
STUB = f"""#!/usr/bin/env bash
chdir=${{1#-chdir=}}
shift
echo "$chdir $*${{TF_PLUGIN_CACHE_DIR:+ TF_PLUGIN_CACHE_DIR=$TF_PLUGIN_CACHE_DIR}}" >> "$STUB_LOG"
case "$1" in
  init)
    mkdir -p "$chdir/.terraform/providers"
    for arg in "$@"; do
      case "$arg" in
        -plugin-dir=*) [ -d "${{arg#-plugin-dir=}}/{ENTRY}" ]; exit ;;
      esac
    done
    for entry in {ENTRY} {OTHER}; do
      mkdir -p "$TF_PLUGIN_CACHE_DIR/$entry"
      echo provider > "$TF_PLUGIN_CACHE_DIR/$entry/terraform-provider-fake"
    done
    [ -z "${{STUB_FETCH_FAIL:-}}" ]
    ;;
  validate)
    [ -z "${{STUB_VALIDATE_FAIL:-}}" ]
    ;;
esac
"""

OFFLINE = "init -backend=false -input=false -no-color -plugin-dir={plugins}"
NETWORKED = "init -backend=false -input=false -no-color TF_PLUGIN_CACHE_DIR={stage}"
VALIDATE = "validate -no-color"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    for root in ROOTS:
        (repo / root).mkdir(parents=True)
    return repo


def cache_base(repo: Path) -> Path:
    return repo.parent / "xdg-cache" / "tf-validate"


def plugins(repo: Path) -> Path:
    return cache_base(repo) / "plugins"


def run(
    repo: Path, terraform: str = STUB, **env: str
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    bin_dir = repo.parent / "bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "terraform"
    stub.write_text(terraform)
    stub.chmod(0o755)
    log = repo.parent / "calls.log"
    log.write_text("")
    base_env = {k: v for k, v in os.environ.items() if k != "TF_PLUGIN_CACHE_DIR"}
    result = subprocess.run(
        ["bash", str(SCRIPT)],
        cwd=repo,
        env={
            **base_env,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "XDG_CACHE_HOME": str(repo.parent / "xdg-cache"),
            "STUB_LOG": str(log),
            **env,
        },
        capture_output=True,
        text=True,
    )
    return result, log.read_text().splitlines()


def staging_dirs(repo: Path) -> list[Path]:
    return sorted(cache_base(repo).glob("fill.*"))


def test_existing_terraform_dir_is_never_initialized_or_removed(repo: Path) -> None:
    for root in ROOTS:
        (repo / root / ".terraform" / "terraform.tfstate").parent.mkdir()
        (repo / root / ".terraform" / "terraform.tfstate").write_text("backend\n")

    result, calls = run(repo, STUB_VALIDATE_FAIL="1")

    assert result.returncode != 0
    assert calls == [f"{ROOTS[0]} {VALIDATE}"]
    for root in ROOTS:
        assert (repo / root / ".terraform" / "terraform.tfstate").read_text() == "backend\n"


def test_fresh_root_inits_from_the_shared_plugins_without_the_registry(repo: Path) -> None:
    (plugins(repo) / ENTRY).mkdir(parents=True)

    result, calls = run(repo)

    assert result.returncode == 0, result.stderr
    assert calls == [
        line
        for root in ROOTS
        for line in (
            f"{root} {OFFLINE.format(plugins=plugins(repo))}",
            f"{root} {VALIDATE}",
        )
    ]


def test_a_miss_fills_the_shared_plugins_through_staging_once(repo: Path) -> None:
    result, calls = run(repo)

    assert result.returncode == 0, result.stderr
    offline = f"{OFFLINE.format(plugins=plugins(repo))}"
    first, second = ROOTS
    assert calls[0] == f"{first} {offline}"
    stage = calls[1].rsplit("=", 1)[1]
    assert Path(stage).parent == cache_base(repo)
    assert Path(stage).name.startswith("fill.")
    assert calls == [
        f"{first} {offline}",
        f"{first} {NETWORKED.format(stage=stage)}",
        f"{first} {offline}",
        f"{first} {VALIDATE}",
        f"{second} {offline}",
        f"{second} {VALIDATE}",
    ]
    assert (plugins(repo) / ENTRY / "terraform-provider-fake").read_text() == "provider\n"
    assert staging_dirs(repo) == []


def test_a_fill_never_replaces_an_entry_already_shared(repo: Path) -> None:
    kept = plugins(repo) / OTHER / "terraform-provider-fake"
    kept.parent.mkdir(parents=True)
    kept.write_text("kept\n")

    result, _ = run(repo)

    assert result.returncode == 0, result.stderr
    assert kept.read_text() == "kept\n"
    assert sorted(p.name for p in kept.parent.iterdir()) == ["terraform-provider-fake"]
    assert (plugins(repo) / ENTRY / "terraform-provider-fake").read_text() == "provider\n"


def test_a_fetch_cut_off_leaves_nothing_shared_and_no_terraform_dir(repo: Path) -> None:
    result, calls = run(repo, STUB_FETCH_FAIL="1")

    assert result.returncode != 0
    assert [c.split(" ", 2)[1] for c in calls] == ["init", "init"]
    assert not (plugins(repo) / ENTRY).exists()
    assert staging_dirs(repo) == []
    assert not (repo / ROOTS[0] / ".terraform").exists()


def test_staging_left_by_a_killed_run_is_removed_after_a_day(repo: Path) -> None:
    (plugins(repo) / ENTRY).mkdir(parents=True)
    old = cache_base(repo) / "fill.old"
    recent = cache_base(repo) / "fill.recent"
    for stage in (old, recent):
        (stage / "registry.terraform.io").mkdir(parents=True)
    day_ago = time.time() - 25 * 3600
    os.utime(old, (day_ago, day_ago))

    result, _ = run(repo)

    assert result.returncode == 0, result.stderr
    assert staging_dirs(repo) == [recent]


# Real terraform for init, a no-op for validate: a fake provider binary
# cannot serve schemas, and init is what reads the lock file.
REAL_INIT = """#!/usr/bin/env bash
for arg; do [ "$arg" = validate ] && exit 0; done
exec {terraform} "$@"
"""

FAKE_ROOT = """terraform {
  required_providers {
    fake = { source = "example/fake", version = ">= 1.0.0" }
  }
}
"""


def _platform(terraform: str) -> str:
    out = subprocess.run(
        [terraform, "version", "-json"], capture_output=True, text=True, check=True
    )
    return str(json.loads(out.stdout)["platform"])


def _provider(plugins_dir: Path, version: str, platform: str, body: str) -> Path:
    binary = (
        plugins_dir
        / "registry.terraform.io/example/fake"
        / version
        / platform
        / f"terraform-provider-fake_v{version}"
    )
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_text(body)
    binary.chmod(0o755)
    return binary


@pytest.fixture
def locked_repo(repo: Path) -> tuple[Path, str, Path]:
    """Both roots lock example/fake at 1.0.0; the shared plugins also hold 1.1.0."""
    terraform = shutil.which("terraform")
    if terraform is None:
        pytest.fail("terraform is not on PATH; this test runs its init")
    platform = _platform(terraform)
    pinned = _provider(plugins(repo), "1.0.0", platform, "one")
    for root in ROOTS:
        (repo / root / "main.tf").write_text(FAKE_ROOT)
        subprocess.run(
            [
                terraform,
                f"-chdir={root}",
                "init",
                "-backend=false",
                "-input=false",
                f"-plugin-dir={plugins(repo)}",
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        )
        shutil.rmtree(repo / root / ".terraform")
        assert '"1.0.0"' in (repo / root / ".terraform.lock.hcl").read_text()
    _provider(plugins(repo), "1.1.0", platform, "two")
    return repo, terraform, pinned


# A proxy on a closed port: any registry request fails at once.
OFFLINE_ENV = {"HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9"}


def test_offline_init_installs_the_version_the_lock_file_pins(
    locked_repo: tuple[Path, str, Path],
) -> None:
    repo, terraform, _ = locked_repo

    result, _ = run(repo, REAL_INIT.format(terraform=terraform), **OFFLINE_ENV)

    assert result.returncode == 0, result.stderr
    for root in ROOTS:
        installed = repo / root / ".terraform/providers/registry.terraform.io/example/fake"
        assert sorted(p.name for p in installed.iterdir()) == ["1.0.0"]


def test_cached_bytes_that_differ_from_the_lock_file_are_refused(
    locked_repo: tuple[Path, str, Path],
) -> None:
    repo, terraform, pinned = locked_repo
    pinned.write_text("tampered")

    result, _ = run(repo, REAL_INIT.format(terraform=terraform), **OFFLINE_ENV)

    assert result.returncode != 0
    assert not (repo / ROOTS[0] / ".terraform").exists()
