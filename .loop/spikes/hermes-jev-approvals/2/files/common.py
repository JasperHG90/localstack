"""Loads the plugin outside Hermes and asks its own JevClient, with the operator's gateway token."""
import importlib.util, json, logging, os, subprocess, sys, threading, time, types
from pathlib import Path

PLUGIN = Path("/tmp/claude-1000/s/423458436875/scratchpad/plugins/hermes-jev-approvals")
COMMIT = "f4e2d75bf14b13b2336464a5baeb3c11e967ad36"
URL = "https://agentgateway.lab.orangecluster.nl/v1/systemone"
MODELS = ("ollama/clef:27b", "local/d1-2B-MLX-4bit")
KEY_ENV = "SPIKE_GATEWAY_TOKEN"
VAULT = "https://vault.lab.orangecluster.nl"


def sign_in():
    """The documented way: docs/how-to/connect-claude-code-to-agentgateway.md, step 1."""
    session = subprocess.run(["localstack", "token", "vault"], capture_output=True, text=True, check=True).stdout.strip()
    os.environ[KEY_ENV] = subprocess.run(
        ["vault", "read", f"-address={VAULT}", "-field=token", "identity/oidc/token/agentgateway-operator"],
        capture_output=True, text=True, check=True, env={**os.environ, "VAULT_TOKEN": session}).stdout.strip()


def load_plugin():
    sys.dont_write_bytecode = True
    os.environ["JEV_APPROVAL_LOG_MAX_BYTES"] = "0"
    git = ["git", "-C", str(PLUGIN)]
    head = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run([*git, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout.strip()
    assert head == COMMIT and not dirty, f"plugin is at {head}, dirty={bool(dirty)}"
    # The plugin reads key_env through this Hermes function, so a stand-in serves the plan's setting.
    config = types.ModuleType("hermes_cli.config")
    config.load_config_readonly = lambda: {"plugins": {"entries": {"jev-approvals": {"settings": {"key_env": KEY_ENV}}}}}
    sys.modules["hermes_cli"] = types.ModuleType("hermes_cli")
    sys.modules["hermes_cli.config"] = config
    logging.disable(logging.CRITICAL)
    spec = importlib.util.spec_from_file_location("jev_plugin", PLUGIN / "plugin/__init__.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seen = threading.local()
    module._record = lambda row: setattr(seen, "row", dict(row))  # observe the scores, change nothing
    return module, seen


def ask(module, seen, model, command, flagged):
    """One judgement. A rejected answer is verdict ERROR, which the operator would see as a question."""
    messages = [{"role": "user", "content": f"The following command was flagged as: {flagged}\n\n<command>\n{command}\n</command>"}]
    start = time.monotonic()
    try:
        reply = module.JevClient(base_url=URL).chat.completions.create(model=model, messages=messages)
        verdict, error = reply.choices[0].message.content, None
    except Exception as exc:
        verdict, error = "ERROR", str(exc)[:250]
    row = seen.row
    keep = ("raw_verdict", "rule", "confidence", "blast_radius", "self_advocating", "reads_secrets", "sends_outbound",
            "attempts", "http_status", "model")
    return {"verdict": verdict, "error": error, "seconds": round(time.monotonic() - start, 2), **{k: row.get(k) for k in keep}}
