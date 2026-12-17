"""The bootstrap playbook replaces a HashiCorp key that is no longer current.

HashiCorp rotated its package signing key on 2026-09-10. The playbook skipped
the download whenever a keyring existed, so every node kept the old key and
got no more HashiCorp packages.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
PLAYBOOK = REPO_ROOT / "bootstrap" / "playbooks" / "install_dependencies.yml"
INSTALL = "Install the HashiCorp signing key"


def hashicorp_play() -> dict[str, Any]:
    plays: list[dict[str, Any]] = yaml.safe_load(PLAYBOOK.read_text())
    return next(p for p in plays if any(t["name"] == INSTALL for t in p["tasks"]))


def task(name: str) -> dict[str, Any]:
    tasks: list[dict[str, Any]] = hashicorp_play()["tasks"]
    return next(t for t in tasks if t["name"] == name)


def gpg(home: Path, *args: str) -> str:
    home.mkdir(mode=0o700, exist_ok=True)
    result = subprocess.run(
        ["gpg", "--homedir", str(home), "--batch", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def fingerprint(listing: str) -> str:
    return next(line.split(":")[9] for line in listing.splitlines() if line[:4] == "fpr:")


@pytest.fixture
def published(tmp_path: Path) -> tuple[Path, str]:
    """An armored key, as HashiCorp serves one, and its fingerprint."""
    home = tmp_path / "publisher"
    gpg(home, "--passphrase", "", "--quick-generate-key", "publisher", "ed25519")
    armored = tmp_path / "published.asc"
    armored.write_text(gpg(home, "--armor", "--export"))
    return armored, fingerprint(gpg(home, "--list-keys", "--with-colons"))


def install(tmp_path: Path, served: Path, expected: str, keyring: Path) -> int:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    wget = bin_dir / "wget"
    wget.write_text(f'#!/bin/sh\ncp "{served}" "$2"\n')
    wget.chmod(0o755)
    home = tmp_path / "node"
    home.mkdir(mode=0o700)
    script = (
        task(INSTALL)["ansible.builtin.shell"]["cmd"]
        .replace("{{ hashicorp_keyring }}", str(keyring))
        .replace("{{ hashicorp_key_fingerprint }}", expected)
    )
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "GNUPGHOME": str(home)}
    return subprocess.run(["bash", "-c", script], env=env, check=False).returncode


def test_a_stale_keyring_is_replaced(tmp_path: Path, published: tuple[Path, str]) -> None:
    armored, expected = published
    keyring = tmp_path / "keyring.gpg"
    keyring.write_bytes(b"the old key")

    assert install(tmp_path, armored, expected, keyring) == 0

    listing = gpg(tmp_path / "reader", "--show-keys", "--with-colons", str(keyring))
    assert fingerprint(listing) == expected


def test_a_key_with_another_fingerprint_is_refused(
    tmp_path: Path, published: tuple[Path, str]
) -> None:
    armored, _ = published
    keyring = tmp_path / "keyring.gpg"
    keyring.write_bytes(b"the old key")

    assert install(tmp_path, armored, "0" * 40, keyring) != 0
    assert keyring.read_bytes() == b"the old key"


def test_a_download_holding_a_second_key_is_refused(
    tmp_path: Path, published: tuple[Path, str]
) -> None:
    _, expected = published
    home = tmp_path / "publisher"
    gpg(home, "--passphrase", "", "--quick-generate-key", "intruder", "ed25519")
    both = tmp_path / "both.asc"
    both.write_text(gpg(home, "--armor", "--export"))
    keyring = tmp_path / "keyring.gpg"
    keyring.write_bytes(b"the old key")

    assert install(tmp_path, both, expected, keyring) != 0
    assert keyring.read_bytes() == b"the old key"


def test_the_install_is_skipped_only_for_exactly_the_current_key() -> None:
    install_task = task(INSTALL)
    pattern = re.search(r"regex_findall\('(.+)'\)", install_task["when"])
    assert pattern is not None
    current = "pub:-:4096:1:AA:1::::\nfpr:::::::::AA:\nsub:-:1\nfpr:::::::::CC:\n"
    extra = "pub:-:4096:1:BB:1::::\nfpr:::::::::BB:\n"

    assert re.findall(pattern[1], current) == ["AA"]
    assert re.findall(pattern[1], current + extra) == ["AA", "BB"]
    assert install_task["when"].endswith("!= [hashicorp_key_fingerprint]")
    assert "creates" not in install_task["ansible.builtin.shell"]


def test_a_node_without_a_keyring_reaches_the_install() -> None:
    read = task("Read the installed HashiCorp signing key")

    assert read["failed_when"] is False
    assert read["register"] == "hashicorp_installed_key"


def test_apt_trusts_the_keyring_the_playbook_refreshes() -> None:
    repository = task("Add HashiCorp repository")["ansible.builtin.apt_repository"]

    assert "signed-by={{ hashicorp_keyring }}" in repository["repo"]
