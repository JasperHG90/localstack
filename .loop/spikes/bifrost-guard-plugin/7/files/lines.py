"""Do the patterns mask a secret after any separator, inside JSON held as a string, and change nothing else?
Runs the real agentgateway image against a fake provider. Every value is invented."""
import json, re, sys
from pathlib import Path
import base
from base import FAKE, R, PEM, call, gateway, guard, sh, ports, clean, NET, HERE
NEW = json.loads((HERE / "patterns.json").read_text())
VALUES = {k: [v] for k, v in FAKE.items()}
VALUES["llm"] = ["sk-ant-api03-" + R, "sk-or-v1-" + "0123456789abcdef" * 4, "sk-proj-" + R + "T3Blbk" + "FJ" + R, "sk-" + R[:20] + "T3Blbk" + "FJ" + R[:20]]
VALUES["telegram"].append("1234567890:AA" + R[:32] + "-")
VALUES["google"].append("AQ." + R + R[:14])
SECRET = (R + "/+Zz9")[-40:]
VALUES["aws"] += ["AWS_SECRET_ACCESS_KEY=" + SECRET, "aws_secret_access_key = " + SECRET, "SecretAccessKey: " + SECRET]
VALUES["slack"].append("xapp-1-A0" + R[:20])
SEP = {"start": "", "space": "x ", "equals": "K=", "newline": "x\n", "return": "x\r", "tab": "x\t", "quote": 'x"', "backslash-n": "x\\n", "backslash": "x\\", "dash": "x\u2013", "escape": "x\u001b[0m", "zero-width": "\u200b"}
NEAR = ["task-or-feature-branch-with-a-very-long-name-here", "risk-admin-review-of-the-whole-cluster-2026", "disk-ant-farm-simulation-project-files", "mask-proj-settings-for-the-long-running-job",
        "1797521998013124", "d5f07f76ddf50c60f63469e59be5d5d05ebc9f36", "$VAULT_TOKEN", "AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY", "secret_access_key = random_password.seaweedfs_openobserve_secret_key.result", "secret_access_key: vault kv get -field=secret", "FAQ.md", "AQ.short", "hvs.$TOKEN", "BSN", "image@sha256:" + "ab12" * 16, "192.168.2.29:5080", "NL-ams-1", "2026-12-17T10:00:00Z"]
def strings(x):
    if isinstance(x, str): yield x
    elif isinstance(x, dict):
        for v in x.values(): yield from strings(v)
def parsed(text):
    d = json.loads(text)
    return {k: json.loads(v) if k == "nested" else v for k, v in d.items()}
def main():
    clean(); sh("docker", "network", "create", NET)
    sh("docker", "create", "--name", "agwguard-up", "--network", NET, "--network-alias", "upstream", "-p", "127.0.0.1::9001", "python:3.13-slim", "python", "-u", "/u.py")
    sh("docker", "cp", str(HERE / "upstream.py"), "agwguard-up:/u.py"); sh("docker", "start", "agwguard-up"); base.time.sleep(2)
    up, = ports("agwguard-up", 9001)
    sent = lambda: json.loads(json.loads(call("GET", up, "/log")[1])[-1]["body"])
    def send(api, path, args, output, text):
        if "chat" in path:
            body = {"model": "ollama/m", "messages": [{"role": "user", "content": text}, {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {"name": "f", "arguments": args}}]}, {"role": "tool", "tool_call_id": "1", "content": output}]}
            call("POST", api, path, body); m = sent()["messages"]
            return m[1]["tool_calls"][0]["function"]["arguments"], m[2]["content"], m[0]["content"]
        body = {"model": "ollama/m", "input": [{"role": "user", "content": text}, {"type": "function_call", "call_id": "1", "name": "f", "arguments": args}, {"type": "function_call_output", "call_id": "1", "output": output}]}
        call("POST", api, path, body); i = sent()["input"]
        c = i[0]["content"]
        return i[1]["arguments"], i[2]["output"], c if isinstance(c, str) else c[0]["text"]
    failed = 0
    for label, rules in (("patterns of spike 5", json.loads((HERE / "spike5.json").read_text())), ("new patterns", NEW)):
        api, _ = gateway({"request": [guard("mask", [{"pattern": p} for p in rules.values()])]})
        leaks, broken, changed, n = set(), set(), set(), 0
        for path in ("/v1/chat/completions", "/v1/responses"):
            for name, values in VALUES.items():
                for value in values:
                    for sep, before in SEP.items():
                        plain = before + value + "\nafter"
                        doc = {"v": plain, "nested": json.dumps({"w": plain})}
                        got = send(api, path, json.dumps(doc), json.dumps(doc), plain)
                        hidden = value[-20:] if name != "bsn_labeled" else "123456782"
                        for where, out in zip(("arguments", "json output", "message"), got):
                            n += 1
                            if where == "message": texts = [out]
                            else:
                                try: p = parsed(out)
                                except ValueError: broken.add((name, sep, where)); continue
                                texts = [p["v"], p["nested"]["w"]]
                            for t in texts:
                                if hidden in t: leaks.add((name, sep, where))
                                elif not re.fullmatch(re.escape(before) + "(?:[0-9]{0,2}|(?:AWS|aws)_)<masked>" + "\nafter", t): changed.add((name, sep, where))
        print(f"== {label}: {n} texts; leaked {len(leaks)}, broken JSON {len(broken)}, other text changed {len(changed)}")
        for what, s in (("leaked after", leaks), ("broken", broken), ("changed", changed)):
            if s: print(f"   {what}: {sorted({x[1] for x in s})} for {sorted({x[0] for x in s})}")
        if label.startswith("new"): failed = len(leaks) + len(broken) + len(changed)
    hit = [t for t in NEAR if send(api, "/v1/chat/completions", json.dumps({"v": t}), t, t) != (json.dumps({"v": t}), t, t)]
    print("near misses wrongly masked:", hit or "none")
    url = "data:image/png;base64," + "AIza" + "Ab1" * 20
    call("POST", api, "/v1/chat/completions", {"model": "ollama/m", "messages": [{"role": "user", "content": [{"type": "text", "text": "x"}, {"type": "image_url", "image_url": {"url": url}}]}]})
    image = url in json.dumps(sent()); print("image data with a key-shaped run left alone:", image)
    secret = FAKE["vault"]
    call("POST", api, "/v1/chat/completions", {"model": "ollama/m", "messages": [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y", "reasoning_content": secret, "reasoning": secret}, {"role": "user", "content": "z"}], "tools": [{"type": "function", "function": {"name": "f", "description": secret, "parameters": {"type": "object"}}}]})
    got = sent()
    print("known gaps, passed unmasked:", [k for k in ("reasoning_content", "reasoning") if secret in str(got["messages"][1].get(k))] + (["tool description"] if secret in json.dumps(got.get("tools")) else []))
    return bool(failed or hit or not image)
if __name__ == "__main__":
    try: code = main()
    finally: clean()
    sys.exit(code)
