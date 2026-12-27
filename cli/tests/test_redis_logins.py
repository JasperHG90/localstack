"""The redis job's start script, run as the job runs it: users outlive a killed Redis.

Vault makes each caller a Redis user and never makes it again, so a user that Redis
forgets locks its caller out for up to 30 days.
"""

import re
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

JOBSPEC = (
    Path(__file__).resolve().parents[2]
    / "deployments"
    / "infrastructure"
    / "services"
    / "redis.hcl"
)
pytestmark = pytest.mark.docker
ADMIN = "admin-password-for-tests"
CALLER = "caller-password-for-tests"


def template(destination: str) -> str:
    """The body of the heredoc template that Nomad writes to a path."""
    found = re.search(
        r"<<EOH\n((?:(?!\nEOH\n).)*\n)EOH\n\s+destination = \"" + re.escape(destination) + '"',
        JOBSPEC.read_text(),
        re.S,
    )
    assert found, destination
    return found.group(1)


def docker(*args: str, check: bool = True) -> str:
    done = subprocess.run(["docker", *args], capture_output=True, text=True, check=False)
    assert not check or done.returncode == 0, done.stderr
    return done.stdout.strip()


class Redis:
    """The job's container, on a volume that outlives it."""

    def __init__(self, name: str) -> None:
        self.name = name
        image = re.search(r'image = "(.*redis.*)"', JOBSPEC.read_text())
        args = re.search(r'args  = \["sh", "(.*)"\]', JOBSPEC.read_text())
        assert image and args
        self.image, self.script = image.group(1), args.group(1)

    def start(self, admin: str = ADMIN) -> None:
        files = {
            "/local/redis.conf": template("local/redis.conf"),
            "/local/start.sh": template("local/start.sh"),
            "/secrets/admin-password": admin,
        }
        docker("create", f"--name={self.name}", f"-v={self.name}:/data", self.image, "sh", "-c",
               f"until [ -e /ready ]; do sleep 0.1; done; exec sh {self.script}")  # fmt: skip
        docker("start", self.name)
        for path, body in files.items():
            subprocess.run(
                ["docker", "exec", "-i", self.name, "sh", "-c",
                 f"mkdir -p {Path(path).parent}; cat > {path}"],
                input=body, text=True, check=True,
            )  # fmt: skip
        docker("exec", self.name, "touch", "/ready")
        self.wait(lambda: self.ask("default", admin, "PING") == "PONG", "Redis to answer")

    def kill(self) -> None:
        docker("rm", "-f", self.name, check=False)

    def ask(self, user: str, password: str, *command: str) -> str:
        login = ["-e", f"REDISCLI_AUTH={password}", self.name, "redis-cli", "--user", user]
        return docker("exec", *login, *command, check=False)

    def saved(self) -> str:
        return docker("exec", self.name, "cat", "/data/users.acl")

    @staticmethod
    def wait(done: Callable[[], bool], what: str) -> None:
        deadline = time.monotonic() + 30
        while not done():
            assert time.monotonic() < deadline, f"waited 30 seconds for {what}"
            time.sleep(0.2)


@pytest.fixture
def redis() -> Iterator[Redis]:
    if not shutil.which("docker"):
        pytest.skip("docker runs Redis")
    redis = Redis(f"test-redis-logins-{uuid.uuid4().hex[:8]}")
    docker("volume", "create", redis.name)
    try:
        redis.start()
        # What the role `cache` in database.tf has Vault run.
        redis.ask("default", ADMIN, "ACL", "SETUSER", "caller", "on", f">{CALLER}",
                  "+@read", "+@write", "+@connection", "~embark:*")  # fmt: skip
        redis.wait(lambda: "user caller " in redis.saved(), "the script to save the user")
        yield redis
    finally:
        redis.kill()
        docker("volume", "rm", "-f", redis.name, check=False)


def test_a_login_works_with_the_same_limits_after_redis_is_killed(redis: Redis) -> None:
    redis.kill()
    redis.start()
    assert redis.ask("caller", CALLER, "SET", "embark:key", "1") == "OK"
    assert "NOPERM" in redis.ask("caller", CALLER, "SET", "other:key", "1")
    assert "NOPERM" in redis.ask("caller", CALLER, "ACL", "LIST")


def test_a_deleted_login_stays_gone_after_redis_is_killed(redis: Redis) -> None:
    redis.ask("default", ADMIN, "ACL", "DELUSER", "caller")
    redis.wait(lambda: "user caller " not in redis.saved(), "the script to save the deletion")
    redis.kill()
    redis.start()
    assert "PONG" not in redis.ask("caller", CALLER, "PING")


def test_the_admin_password_is_the_one_from_vault_at_every_start(redis: Redis) -> None:
    redis.kill()
    redis.start(admin="a-new-admin-password")
    assert "PONG" not in redis.ask("default", ADMIN, "PING")
    assert redis.ask("caller", CALLER, "PING") == "PONG"


def test_no_password_is_saved_in_plain_text(redis: Redis) -> None:
    saved = redis.saved()
    assert "user default " in saved and "user caller " in saved
    assert ADMIN not in saved and CALLER not in saved
