#!/usr/bin/env python3
"""Let the sandbox `git push` without holding a GitHub token (ADR 0080).

git in the sandbox sends pushes here instead of to github.com. This adds the
token of Hermes's GitHub App, which is good for every repository of the operator,
and therefore passes on only a push that is:

- to a public repository of GIT_OWNER, and
- to branches under GIT_BRANCHES, for every ref in the push.

It reads the refs from the push itself. Clones and fetches do not come here:
public ones need no token, and private ones are refused, because code in the
sandbox could send them anywhere.

Traps: the answer to `info/refs` advertises every ref, which is public anyway.
GitHub refuses changes under .github/workflows itself, because the App lacks
that permission. Stdlib only.
"""

from __future__ import annotations

import http.client
import http.server
import json
import os
import re
import socketserver
import sys
import tempfile
from base64 import b64encode
from pathlib import Path
from typing import IO
from urllib.parse import urlsplit

TOKEN_FILE = Path(os.environ["GH_TOKEN_FILE"])
OWNER = os.environ["GIT_OWNER"]
BRANCHES = os.environ.get("GIT_BRANCHES", "refs/heads/hermes/")
GIT_HOST = os.environ.get("GIT_UPSTREAM", "https://github.com")
API_HOST = os.environ.get("GIT_API", "https://api.github.com")
PORT = int(os.environ.get("GIT_LISTEN_PORT", "1936"))
MAX_PUSH_BYTES = 512 * 1024 * 1024

ROUTE = re.compile(
    r"/(?P<owner>[A-Za-z0-9-]+)/(?P<repo>[A-Za-z0-9._-]+?)(?:\.git)?"
    r"/(?P<service>info/refs\?service=git-receive-pack|git-receive-pack)"
)
COMMAND = re.compile(rb"[0-9a-f]{40,64} [0-9a-f]{40,64} (?P<ref>[^\0\n]+)")
SHALLOW = re.compile(rb"shallow [0-9a-f]{40,64}\n?")
RESULT = "application/x-git-receive-pack-result"


class Refused(Exception):
    pass


def connect(base: str) -> http.client.HTTPConnection:
    parts = urlsplit(base)
    kind = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    return kind(parts.netloc, timeout=300)


def token() -> str:
    text = TOKEN_FILE.read_text().strip()
    if not text:
        raise Refused("no GitHub token yet, try again in a minute")
    return text


def check_repository(owner: str, repo: str) -> None:
    if owner.lower() != OWNER.lower() or repo in (".", ".."):
        raise Refused(f"only repositories of {OWNER} can be pushed to")
    api = connect(API_HOST)
    headers = {"Authorization": f"Bearer {token()}", "User-Agent": "git-push-proxy"}
    api.request("GET", f"/repos/{owner}/{repo}", headers=headers)
    answer = api.getresponse()
    body = answer.read()
    if answer.status != 200 or json.loads(body).get("private") is not False:
        raise Refused(f"{owner}/{repo} is not a public repository")


def check_refs(push: IO[bytes]) -> None:
    """Refuse unless each command before the first flush packet names an allowed branch."""
    commands = 0
    while True:
        size = push.read(4)
        if size == b"0000":
            break
        if not re.fullmatch(rb"[0-9a-f]{4}", size) or int(size, 16) <= 4:
            raise Refused("this push cannot be read")
        line = push.read(int(size, 16) - 4)
        if SHALLOW.fullmatch(line):
            continue
        found = COMMAND.match(line)
        if not found:
            raise Refused("this push cannot be read (is it signed?)")
        ref = found["ref"].decode("utf-8", "replace")
        if not ref.startswith(BRANCHES) or ref == BRANCHES:
            allowed = BRANCHES.removeprefix("refs/heads/")
            raise Refused(f"push to a branch that starts with {allowed}, not to {ref}")
        commands += 1
    if not commands:
        raise Refused("this push names no branch")


class Proxy(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "git-push-proxy"

    def log_message(self, format: str, *args: object) -> None:
        sys.stderr.write("%s\n" % (format % args))

    def _body(self, into: IO[bytes]) -> int:
        """Copy the request's body, chunked or not. git sends a large push in chunks."""
        total = 0
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            while size := int(self.rfile.readline(32).split(b";")[0], 16):
                total += size
                if total > MAX_PUSH_BYTES:
                    raise Refused("this push is too large")
                into.write(self.rfile.read(size))
                self.rfile.readline(8)
            self.rfile.readline(8)
            return total
        total = int(self.headers.get("Content-Length") or 0)
        if total > MAX_PUSH_BYTES:
            raise Refused("this push is too large")
        left = total
        while left and (part := self.rfile.read(min(left, 1 << 20))):
            into.write(part)
            left -= len(part)
        return total

    def _forward(self) -> None:
        route = ROUTE.fullmatch(self.path)
        with tempfile.TemporaryFile() as push:
            try:
                if not route or (self.command == "GET") != route["service"].startswith("info"):
                    raise Refused("this address only takes git pushes")
                if self.headers.get("Content-Encoding"):
                    raise Refused("this push cannot be read")
                size = self._body(push)
                check_repository(route["owner"], route["repo"])
                # git first sends an empty push, `0000`, to see whether it may log in.
                push.seek(0)
                if self.command == "POST" and not (size == 4 and push.read() == b"0000"):
                    push.seek(0)
                    check_refs(push)
                push.seek(0)
                login = b64encode(f"x-access-token:{token()}".encode()).decode()
                self._send(route, push, size, login)
            except Refused as why:
                self._refuse(403, str(why))
            except (OSError, ValueError, http.client.HTTPException) as error:
                self._refuse(502, f"GitHub could not be reached: {type(error).__name__}")

    def _send(self, route: re.Match[str], push: IO[bytes], size: int, login: str) -> None:
        headers = {"Authorization": f"Basic {login}", "Content-Length": str(size)}
        for name in ("Content-Type", "Accept", "Git-Protocol", "User-Agent"):
            if value := self.headers.get(name):
                headers[name] = value
        github = connect(GIT_HOST)
        path = f"/{route['owner']}/{route['repo']}.git/{route['service']}"
        github.request(self.command, path, body=push if size else None, headers=headers)
        answer = github.getresponse()
        body = answer.read()
        self.send_response(answer.status)
        self.send_header("Content-Type", answer.headers.get("Content-Type", "text/plain"))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _refuse(self, status: int, why: str) -> None:
        # Part of the body may be unread, so the connection cannot be used again.
        self.close_connection = True
        self.log_message("refused %s %s: %s", self.command, self.path, why)
        body, kind = f"{why}\n".encode(), "text/plain; charset=utf-8"
        if self.headers.get("Accept") == RESULT:
            # git shows the text of an error status for a GET only. Channel 3 of a push's
            # answer is a fatal error, which it always shows.
            body, status, kind = b"%04x\x03%s" % (len(body) + 5, body), 200, RESULT
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    do_GET = _forward
    do_POST = _forward


class Threaded(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    with Threaded(("127.0.0.1", PORT), Proxy) as server:
        server.serve_forever()
