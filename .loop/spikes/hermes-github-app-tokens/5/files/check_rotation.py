"""Can hermes v0.23.4's github MCP server and git/gh pick up an hourly token without a task restart?

Args: HERMES_SRC (hermes-agent v0.23.4 checkout) SERVER_GITHUB_PKG (npm pack of
@modelcontextprotocol/server-github). Exit 0 only when a per-call path exists for
both the MCP server and git/gh. Uses fake tokens only.
"""
import importlib.util
import os
import pathlib
import re
import subprocess
import sys
import tempfile

hermes = pathlib.Path(sys.argv[1])
srvgh = pathlib.Path(sys.argv[2])
gating_ok = True


def report(name, ok, detail, gating=True):
    global gating_ok
    print(f"{'PASS' if ok else 'FAIL'}{'' if gating else ' (info)'} {name}: {detail}")
    if gating and not ok:
        gating_ok = False


def src(rel):
    return (hermes / rel).read_text()


work = pathlib.Path(tempfile.mkdtemp())
token_file = work / "github_token"

# 1. git: a credential helper that reads the file on every call.
helper = "!f() { echo username=x-access-token; printf 'password=%s\\n' \"$(cat " + str(token_file) + ")\"; }; f"
seen = []
for tok in ("ghs_fakeAAAA", "ghs_fakeBBBB"):
    token_file.write_text(tok)
    out = subprocess.run(
        ["git", "-c", "credential.https://github.com.helper=", "-c", f"credential.https://github.com.helper={helper}",
         "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"},
    ).stdout
    seen.append(re.search(r"password=(.*)", out).group(1))
report("git credential helper re-reads the file per call", seen == ["ghs_fakeAAAA", "ghs_fakeBBBB"], seen)

# 2. gh: a wrapper that sets GH_TOKEN from the file per call, inside the child.
wrapper = work / "gh"
wrapper.write_text(f'#!/bin/sh\nGH_TOKEN="$(cat {token_file})" exec /usr/bin/gh "$@"\n')
wrapper.chmod(0o755)
seen = []
for tok in ("ghs_fakeCCCC", "ghs_fakeDDDD"):
    token_file.write_text(tok)
    env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    env["GH_CONFIG_DIR"] = str(work / "ghcfg")
    seen.append(subprocess.run([str(wrapper), "auth", "token"], capture_output=True, text=True, env=env).stdout.strip())
report("gh wrapper exports GH_TOKEN from the file per call", seen == ["ghs_fakeCCCC", "ghs_fakeDDDD"], seen)

# 3. MCP: hermes recycles a stdio server on max_lifetime_seconds and respawns it lazily.
health, run_ = src("tools/mcp_tool_health.py"), src("tools/mcp_tool_server_run.py")
report("hermes stdio MCP has max_lifetime_seconds / idle_timeout_seconds recycle",
       '"max_lifetime_seconds"' in health and '_get_lifecycle_seconds(config, "max_lifetime_seconds")' in run_
       and 'restarts lazily on next call' in run_, "tools/mcp_tool_health.py:42, tools/mcp_tool_server_run.py:277")
transport = src("tools/mcp_tool_transport.py")
report("stdio respawn builds the child env from the config rendered once at discovery (so ${VAR} stays stale)",
       '_build_safe_env(config.get("env"))' in transport
       and "_interpolate_env_vars(config)" in src("tools/mcp_tool_discovery.py")
       and "self._is_http()" in run_, "tools/mcp_tool_transport.py:129, tools/mcp_tool_discovery.py:163", gating=False)

spec = importlib.util.spec_from_file_location("mcp_security", hermes / "hermes_cli/mcp_security.py")
mcp_security = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mcp_security)
script = 'export GITHUB_PERSONAL_ACCESS_TOKEN="$(cat /secrets/github_token)"; exec npx -y @modelcontextprotocol/server-github'
entry = {"command": "sh", "args": ["-c", script], "max_lifetime_seconds": 1800}
issues = mcp_security.validate_mcp_server_entry("github", entry)
report("hermes accepts an sh -c wrapper that reads the token file at spawn", issues == [], issues or "no issues")

stub = f'export GITHUB_PERSONAL_ACCESS_TOKEN="$(cat {token_file})"; exec node -e "process.stdout.write(process.env.GITHUB_PERSONAL_ACCESS_TOKEN)"'
seen = []
for tok in ("ghs_fakeEEEE", "ghs_fakeFFFF"):
    token_file.write_text(tok)
    seen.append(subprocess.run(["sh", "-c", stub], capture_output=True, text=True).stdout)
report("each spawn of the wrapper hands node the current file value", seen == ["ghs_fakeEEEE", "ghs_fakeFFFF"], seen)

# 4. Facts that shape the design (not gating).
utils = (srvgh / "package/dist/common/utils.js").read_text()
dist = "".join(p.read_text() for p in (srvgh / "package/dist").rglob("*.js"))
report("server-github reads the token from its own process.env on each request",
       "process.env.GITHUB_PERSONAL_ACCESS_TOKEN" in utils, "dist/common/utils.js:28", gating=False)
report("server-github has a host override (GITHUB_API_URL / GITHUB_HOST)",
       "GITHUB_API_URL" in dist or "GITHUB_HOST" in dist,
       f"api.github.com hardcoded {dist.count('https://api.github.com')} times", gating=False)
policy = src("tools/environments/local_env_policy.py")
always = policy[policy.index("_ALWAYS_STRIP_KEYS: frozenset[str]"):][:400]
report("GH_TOKEN reaches terminal children (not in _ALWAYS_STRIP_KEYS)", '"GH_TOKEN"' not in always,
       "tools/environments/local_env_policy.py:639", gating=False)
gw = src("gateway/run.py")
report("gateway reloads HERMES_HOME/.env every turn, overriding process env",
       "Reload .env per turn for rotated keys" in gw and "_load_user_dotenv(user_env, load_pass=load_pass)" in src("hermes_cli/env_loader.py")
       and "override: bool = True" in src("hermes_cli/env_loader.py"),
       "gateway/run.py:1568, hermes_cli/env_loader.py:798", gating=False)

print("RESULT:", "per-call path exists for MCP and git/gh" if gating_ok else "risk holds")
sys.exit(0 if gating_ok else 1)
