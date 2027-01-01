"""The proxy that lets the sandbox push without a GitHub token (ADR 0080).

git pushes through the proxy's own script to git's http-backend, with a stand-in for
GitHub's API. The same pushes against GitHub itself: spike hermes-codes/1.
"""

import base64
import http.client
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from tests.test_hermes_on_macbook import (
    arguments,
    environment,
    free_port,
    nomad_folders,
    push_branches,
    render,
    tasks,
    template,
    wait_for_port,
)

OWNER = "JasperHG90"
TOKEN = "app-token"
GIT_ENV = {
    "PATH": os.environ["PATH"],
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@localhost",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@localhost",
}


class GitHub(http.server.BaseHTTPRequestHandler):
    """Both github.com, through git http-backend, and api.github.com."""

    root: Path
    logins: list[str]

    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        if self.path.startswith("/repos/"):
            repo = self.path.rsplit("/", 1)[1]
            known = {"public": False, "private": True}
            body = json.dumps({"private": known[repo]} if repo in known else {}).encode()
            self.send_response(200 if repo in known else 500 if repo == "broken" else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._git(b"")

    def do_POST(self) -> None:
        self._git(self.rfile.read(int(self.headers["Content-Length"])))

    def _git(self, body: bytes) -> None:
        self.logins.append(self.headers.get("Authorization", ""))
        path, _, query = self.path.partition("?")
        done = subprocess.run(
            ["git", "http-backend"],
            input=body,
            capture_output=True,
            env=GIT_ENV
            | {
                "GIT_PROJECT_ROOT": str(self.root),
                "GIT_HTTP_EXPORT_ALL": "1",
                "REQUEST_METHOD": self.command,
                "PATH_INFO": path,
                "QUERY_STRING": query,
                "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                "CONTENT_LENGTH": str(len(body)),
                "REMOTE_USER": "app",
            },
        )
        head, _, answer = done.stdout.partition(b"\r\n\r\n")
        fields = dict(line.split(": ", 1) for line in head.decode().split("\r\n"))
        self.send_response(int(fields.pop("Status", "200").split()[0]))
        for name, value in fields.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)


@dataclass
class Setup:
    port: int
    clone: Path
    github: Path
    token: Path

    def push(self, *refs: str, repo: str = f"{OWNER}/public") -> subprocess.CompletedProcess[str]:
        url = f"http://127.0.0.1:{self.port}/{repo}"
        return subprocess.run(
            ["git", "push", url, *refs], cwd=self.clone, env=GIT_ENV, capture_output=True, text=True
        )

    def refs(self) -> dict[str, str]:
        listed = subprocess.check_output(
            ["git", "for-each-ref", "--format=%(refname) %(objectname)"],
            cwd=self.github / OWNER / "public.git",
            env=GIT_ENV,
            text=True,
        )
        return dict(line.split() for line in listed.splitlines())

    def head(self) -> str:
        command = ["git", "rev-parse", "HEAD"]
        return subprocess.check_output(command, cwd=self.clone, env=GIT_ENV, text=True).strip()

    def commit(self, size: int) -> None:
        (self.clone / "big").write_bytes(os.urandom(size))
        for command in (["add", "big"], ["commit", "-qm", "more"]):
            subprocess.run(["git", *command], cwd=self.clone, env=GIT_ENV, check=True)


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[Setup]:
    with serve(tmp_path, tasks()["git-push-proxy"]) as made:
        yield made


@contextmanager
def serve(tmp_path: Path, task: dict[str, Any]) -> Iterator[Setup]:
    root = tmp_path / "github"
    for repo in ("JasperHG90/public", "JasperHG90/private", "someone/public"):
        subprocess.run(["git", "init", "-q", "--bare", root / f"{repo}.git"], check=True)
    clone = tmp_path / "clone"
    subprocess.run(["git", "init", "-q", "-b", "main", clone], check=True)

    GitHub.root, GitHub.logins = root, []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GitHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    github = f"http://127.0.0.1:{server.server_address[1]}"

    script, token, port = tmp_path / "proxy.py", tmp_path / "token", free_port()
    script.write_text(template(task, "git_push_proxy.py"))
    token.write_text(TOKEN + "\n")
    variables = environment(task, nomad_folders(tmp_path / "nomad")) | {
        "GH_TOKEN_FILE": str(token),
        "GIT_LISTEN_PORT": str(port),
        "GIT_UPSTREAM": github,
        "GIT_API": github,
    }
    process = subprocess.Popen(
        [sys.executable, "-I", str(script)], env=variables, stderr=subprocess.DEVNULL
    )
    wait_for_port(port)
    made = Setup(port, clone, root, token)
    made.commit(10)
    yield made
    process.terminate()
    process.wait()
    server.shutdown()


def test_a_push_to_a_hermes_branch_arrives(setup: Setup, tmp_path: Path) -> None:
    done = setup.push("HEAD:refs/heads/hermes/work")
    assert done.returncode == 0, done.stderr
    assert setup.refs() == {"refs/heads/hermes/work": setup.head()}
    login = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
    assert set(GitHub.logins) == {f"Basic {login}"}

    setup.commit(3_000_000)
    done = setup.push("HEAD:refs/heads/hermes/work")
    assert done.returncode == 0, done.stderr
    assert setup.refs() == {"refs/heads/hermes/work": setup.head()}

    shallow = tmp_path / "shallow"
    source = ["--depth", "1", f"file://{setup.clone}"]
    subprocess.run(["git", "clone", "-q", *source, shallow], env=GIT_ENV, check=True)
    setup.clone = shallow
    setup.commit(20)
    done = setup.push("HEAD:refs/heads/hermes/work")
    assert done.returncode == 0, done.stderr
    assert setup.refs() == {"refs/heads/hermes/work": setup.head()}

    done = setup.push(":refs/heads/hermes/work")
    assert done.returncode == 0, done.stderr
    assert setup.refs() == {}


def test_the_proxy_reads_the_present_token(setup: Setup) -> None:
    setup.token.write_text("next\n")
    assert setup.push("HEAD:refs/heads/hermes/work").returncode == 0
    assert set(GitHub.logins) == {"Basic " + base64.b64encode(b"x-access-token:next").decode()}


@pytest.mark.parametrize(
    "refs",
    [
        ["HEAD:refs/heads/main"],
        [":refs/heads/old"],
        ["HEAD:refs/heads/hermes/ok", "HEAD:refs/heads/main"],
        ["HEAD:refs/heads/main", "HEAD:refs/heads/hermes/ok"],
        ["HEAD:refs/heads/loop-state", "HEAD:refs/heads/main"],
        ["HEAD:refs/heads/main", "HEAD:refs/heads/loop-state"],
        ["HEAD:refs/tags/hermes/x"],
        ["HEAD:refs/tags/loop-state"],
        ["HEAD:refs/heads/hermes-x"],
    ],
)
def test_a_refused_push_names_what_is_allowed(setup: Setup, refs: list[str]) -> None:
    target = setup.github / OWNER / "public.git"
    old = ["git", "push", "-q", str(target), "HEAD:refs/heads/old"]
    subprocess.run(old, cwd=setup.clone, env=GIT_ENV, check=True)
    before = setup.refs()
    setup.commit(10)
    done = setup.push(*refs)
    assert done.returncode != 0
    assert "push only to hermes/, loop-state, refs/loop-landed/" in done.stderr
    assert setup.refs() == before


def test_the_loop_state_arrives_in_one_atomic_push(setup: Setup) -> None:
    """`loopctl state push` sends the branch and every landed ref, all or nothing."""
    state = ["HEAD:refs/heads/loop-state", "HEAD:refs/loop-landed/x"]
    done = setup.push("--atomic", *state)
    assert done.returncode == 0, done.stderr
    done = setup.push("HEAD:refs/heads/hermes/work")
    assert done.returncode == 0, done.stderr
    names = ("refs/heads/loop-state", "refs/loop-landed/x", "refs/heads/hermes/work")
    assert setup.refs() == dict.fromkeys(names, setup.head())


def test_an_exact_entry_allows_no_longer_name(setup: Setup) -> None:
    # Before loop-state exists: after that, git itself refuses loop-state/x.
    for name in ("loop-state-x", "loop-state/x"):
        done = setup.push(f"HEAD:refs/heads/{name}")
        assert done.returncode != 0
        assert "push only to" in done.stderr
        assert setup.refs() == {}
    done = setup.push("HEAD:refs/heads/loop-state")
    assert done.returncode == 0, done.stderr
    assert setup.refs() == {"refs/heads/loop-state": setup.head()}


def proxy_task(branches: str) -> dict[str, Any]:
    rendered = render("hermes", arguments("hermes") | {"git_push_branches": branches})
    found = [t for g in rendered["TaskGroups"] for t in g["Tasks"] if t["Name"] == "git-push-proxy"]
    task: dict[str, Any] = found[0]
    return task


def test_the_terraform_list_decides_what_passes(tmp_path: Path) -> None:
    task = proxy_task(push_branches(["hermes/", "release", "refs/notes/"]))
    with serve(tmp_path, task) as changed:
        names = ("refs/heads/release", "refs/notes/x", "refs/heads/hermes/work")
        for name in names:
            done = changed.push(f"HEAD:{name}")
            assert done.returncode == 0, done.stderr
        for name in ("refs/heads/loop-state", "refs/loop-landed/x"):
            assert changed.push(f"HEAD:{name}").returncode != 0
        assert changed.refs() == dict.fromkeys(names, changed.head())


def test_without_a_list_no_push_passes(tmp_path: Path) -> None:
    with serve(tmp_path, proxy_task("")) as closed:
        assert closed.push("HEAD:refs/heads/hermes/work").returncode != 0
        assert closed.refs() == {}


@pytest.mark.parametrize(
    "repo",
    [f"{OWNER}/private", f"{OWNER}/unknown", f"{OWNER}/broken", "someone/public"],
)
def test_only_public_repositories_of_the_operator_take_a_push(setup: Setup, repo: str) -> None:
    assert setup.push("HEAD:refs/heads/hermes/work", repo=repo).returncode != 0
    assert GitHub.logins == []


RECEIVE = f"/{OWNER}/public.git/git-receive-pack"
REF = f"{'0' * 40} {'1' * 40} refs/heads/hermes/x\0report-status".encode()


def packet(line: bytes) -> bytes:
    return b"%04x%s" % (len(line) + 4, line)


@pytest.mark.parametrize(
    ("method", "path", "body", "headers"),
    [
        ("GET", f"/{OWNER}/public.git/info/refs?service=git-upload-pack", b"", {}),
        ("GET", f"/{OWNER}/public.git/info/refs", b"", {}),
        ("POST", f"/{OWNER}/public.git/git-upload-pack", b"0000", {}),
        ("GET", f"/{OWNER}/../someone/public.git/info/refs?service=git-receive-pack", b"", {}),
        ("GET", "/repos/JasperHG90/public", b"", {}),
        ("GET", RECEIVE, b"", {}),
        ("POST", RECEIVE, packet(REF) + b"0000", {"Content-Encoding": "gzip"}),
        ("POST", RECEIVE, b"zzzz" + REF, {}),
        ("POST", RECEIVE, b"0001" + packet(REF) + b"0000", {}),
        ("POST", RECEIVE, packet(REF), {}),
        ("POST", RECEIVE, packet(b"push-cert\0report-status") + packet(REF) + b"0000", {}),
        ("POST", RECEIVE, b"0000PACK", {}),
        ("POST", RECEIVE, b"", {}),
    ],
)
def test_anything_but_a_readable_push_is_refused(
    setup: Setup, method: str, path: str, body: bytes, headers: dict[str, str]
) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", setup.port, timeout=5)
    connection.request(method, path, body, headers)
    assert connection.getresponse().status == 403
    assert GitHub.logins == []


@pytest.mark.parametrize(
    "head",
    [
        "Content-Length: -1",
        "Content-Length: +5",
        "Content-Length: 99999999999",
        "Transfer-Encoding: chunked\r\n\r\n-1",
        "Transfer-Encoding: chunked\r\n\r\n0x10",
        "Transfer-Encoding: chunked\r\n\r\nffffffff",
    ],
)
def test_a_body_without_a_sane_length_is_not_read(setup: Setup, head: str) -> None:
    """A length of -1 once made the proxy read into memory until the sender stopped."""
    with socket.create_connection(("127.0.0.1", setup.port), timeout=5) as raw:
        raw.sendall(f"POST {RECEIVE} HTTP/1.1\r\nHost: x\r\n{head}\r\n\r\n".encode())
        assert raw.recv(100).startswith(b"HTTP/1.1 403")
    assert GitHub.logins == []


def test_idle_connections_are_limited(setup: Setup) -> None:
    held = [socket.create_connection(("127.0.0.1", setup.port), timeout=5) for _ in range(8)]
    time.sleep(0.2)
    with socket.create_connection(("127.0.0.1", setup.port), timeout=5) as extra:
        assert extra.recv(1) == b""
    for connection in held:
        connection.close()
    time.sleep(0.2)
    assert setup.push("HEAD:refs/heads/hermes/work").returncode == 0


def test_git_shows_why_a_push_was_refused(setup: Setup) -> None:
    """git hides the text of an error status for a POST, so the answer is a fatal message."""
    connection = http.client.HTTPConnection("127.0.0.1", setup.port, timeout=5)
    accept = {"Accept": "application/x-git-receive-pack-result"}
    connection.request("POST", RECEIVE, b"0000PACK", accept)
    answer = connection.getresponse()
    assert answer.status == 200
    text = answer.read()
    assert int(text[:4], 16) == len(text)
    assert text[4:5] == b"\x03"
    assert GitHub.logins == []
