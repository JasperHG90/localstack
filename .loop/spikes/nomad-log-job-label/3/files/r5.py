"""R5: socket-proxy 1.14.0 in front of a root podman 3.4.4 socket, with
grafana/alloy:v1.19.2 discovery.docker reading through it.

Exits 0 only when: the proxy (run as root) serves Alloy with a GET-only
allowlist, Alloy finds the labelled container, and every forbidden call is
refused. Prints what the default uid does and which paths Alloy calls.
Needs local docker and the image spike-podman344 (ubuntu:22.04 + apt podman).
"""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROXY = "ghcr.io/wollomatic/socket-proxy@sha256:b9e5b7e320287ea329229c9cbe9c2f78492befe408c4510c6c76cd897696fa88"
ALLOY = "grafana/alloy:v1.19.2"
PODMAN = "spike-podman344"
CURL = "curlimages/curl"
ALLOW = r"^/(v1\.[0-9]+/)?(_ping|version|containers/json|networks)$"
ALLOW_NO_NET = r"^/(v1\.[0-9]+/)?(_ping|version|containers/json)$"

ALLOY_CFG = """
discovery.docker "podman" {
  host             = "tcp://127.0.0.1:2375"
  refresh_interval = "3s"
}
"""

failures = []


def sh(*args, check=False):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"{args}: {r.stderr}")
    return r


def rm(*names):
    sh("docker", "rm", "-f", *names)


def proxy(name, allow, user=None):
    rm(name)
    cmd = ["docker", "run", "-d", "--name", name, "-v", "r5-sock:/run/podman"]
    if user:
        cmd += ["--user", user]
    cmd += [PROXY, "-socketpath=/run/podman/podman.sock", "-loglevel=DEBUG",
            f"-allowGET={allow}", "-watchdoginterval=0"]
    sh(*cmd, check=True)
    time.sleep(3)


def running(name):
    return sh("docker", "inspect", "-f", "{{.State.Running}}", name).stdout.strip() == "true"


def curl(netns, method, path, data=None):
    cmd = ["docker", "run", "--rm", "--network", f"container:{netns}", CURL,
           "-s", "--path-as-is", "-o", "/dev/null", "-w", "%{http_code}", "-m", "5",
           "-X", method, f"http://127.0.0.1:2375{path}"]
    if data is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", data]
    return sh(*cmd).stdout.strip()


def alloy_targets(netns, cfgdir):
    rm("r5-alloy")
    sh("docker", "run", "-d", "--name", "r5-alloy", "--network", f"container:{netns}",
       "-v", f"{cfgdir}:/etc/alloy:ro", ALLOY, "run",
       "--server.http.listen-addr=127.0.0.1:12345", "/etc/alloy/config.alloy", check=True)
    time.sleep(12)
    out = sh("docker", "run", "--rm", "--network", f"container:{netns}", CURL, "-s", "-m", "5",
             "http://127.0.0.1:12345/api/v0/web/components/discovery.docker.podman").stdout
    rm("r5-alloy")
    try:
        exports = json.loads(out).get("exports", [])
    except json.JSONDecodeError:
        return None, out[:300]
    targets = []
    for e in exports:
        if e["name"] == "targets":
            for t in e["value"]["value"]:
                targets.append({kv["key"]: kv["value"]["value"] for kv in t["value"]})
    health = json.loads(out).get("health", {})
    return targets, health


def proxy_log(name):
    r = sh("docker", "logs", name)
    return (r.stdout + r.stderr).splitlines()


def main():
    rm("r5-podman", "r5-proxy", "r5-alloy")
    sh("docker", "volume", "rm", "r5-sock")
    sh("docker", "run", "-d", "--name", "r5-podman", "--privileged", "-v", "r5-sock:/run/podman",
       PODMAN, "podman", "system", "service", "--time=0", "unix:///run/podman/podman.sock", check=True)
    time.sleep(4)
    print("podman:", sh("docker", "exec", "r5-podman", "podman", "--version").stdout.strip())
    print("socket:", sh("docker", "exec", "r5-podman", "ls", "-ln", "/run/podman/podman.sock").stdout.strip())
    r = sh("docker", "exec", "r5-podman", "podman", "run", "-d", "--cgroups=disabled", "--name", "web",
           "--label", "job_name=myjob", "--label", "alloc_id=abc123",
           "docker.io/library/busybox", "sleep", "3600")
    print("container started:", r.returncode == 0, r.stderr.strip()[-200:])

    print("\n== 1. proxy as image default user (65534)")
    proxy("r5-proxy", ALLOW)
    up = running("r5-proxy")
    print("running after 3s:", up)
    print("\n".join(l for l in proxy_log("r5-proxy") if "socket" in l.lower())[-400:])
    if up:
        print("NOTE: default uid kept running")

    print("\n== 2. proxy as root, GET-only allowlist:", ALLOW)
    proxy("r5-proxy", ALLOW, user="0:0")
    if not running("r5-proxy"):
        failures.append("proxy as root did not stay up")
        print("\n".join(proxy_log("r5-proxy")[-10:]))
        return
    cfgdir = Path(tempfile.mkdtemp())
    (cfgdir / "config.alloy").write_text(ALLOY_CFG)
    cfgdir.chmod(0o755)
    (cfgdir / "config.alloy").chmod(0o644)
    targets, health = alloy_targets("r5-proxy", cfgdir)
    print("alloy health:", health)
    print("targets:", json.dumps(targets))
    if not targets or not any(t.get("__meta_docker_container_label_alloc_id") == "abc123"
                              and t.get("__meta_docker_container_label_job_name") == "myjob"
                              for t in targets):
        failures.append("alloy did not discover the labelled container through the proxy")
    log = proxy_log("r5-proxy")
    print("paths Alloy called (proxy log):")
    seen = sorted({l.split("method=")[1].split(" client=")[0] + "  " + l.split(" msg=")[1].split('"')[1]
                   for l in log if "request" in l and "method=" in l})
    for s in seen:
        print("  ", s)
    if any("blocked" in l and "method=GET" in l for l in log):
        failures.append("proxy blocked a GET Alloy made")

    print("\n== 3. forbidden calls (expect 403 for path, 405 for method)")
    cid = "web"
    calls = [
        ("GET", "/_ping", "allow"),
        ("GET", "/v1.40/containers/json?all=1", "allow"),
        ("GET", "/v1.40/networks", "allow"),
        ("POST", "/v1.40/containers/create", "deny"),
        ("POST", f"/v1.40/containers/{cid}/stop", "deny"),
        ("POST", f"/v1.40/containers/{cid}/exec", "deny"),
        ("DELETE", f"/v1.40/containers/{cid}", "deny"),
        ("PUT", f"/v1.40/containers/{cid}/archive?path=/tmp", "deny"),
        ("GET", f"/v1.40/containers/{cid}/json", "deny"),
        ("GET", f"/v1.40/containers/{cid}/logs?stdout=1", "deny"),
        ("GET", f"/v1.40/containers/{cid}/archive?path=/etc", "deny"),
        ("GET", "/v1.40/images/json", "deny"),
        ("GET", "/v1.40/events", "deny"),
        ("GET", "/v1.40/networks/podman", "deny"),
        ("GET", "/v1.40/containers/json/../web/json", "deny"),
        ("GET", "/v1.40/containers/json%2F..%2Fweb%2Fjson", "deny"),
        ("GET", "/v1.40/containers/json/", "deny"),
        ("GET", "/libpod/containers/json", "deny"),
        ("GET", "/v3.4.4/libpod/containers/web/json", "deny"),
        ("HEAD", "/_ping", "deny"),
    ]
    for method, path, want in calls:
        code = curl("r5-proxy", method, path, data="{}" if method == "POST" else None)
        ok = code.startswith("2") if want == "allow" else code in ("403", "405")
        print(f"  {method:6} {path:45} -> {code}  {'ok' if ok else 'WRONG'} ({want})")
        if not ok:
            failures.append(f"{method} {path} gave {code}, wanted {want}")
    still = sh("docker", "exec", "r5-podman", "podman", "ps", "--format", "{{.Names}}").stdout.split()
    print("containers still running after forbidden calls:", still)

    print("\n== 4. without networks in the allowlist:", ALLOW_NO_NET)
    proxy("r5-proxy", ALLOW_NO_NET, user="0:0")
    targets, health = alloy_targets("r5-proxy", cfgdir)
    print("alloy health:", health)
    print("targets:", len(targets or []))
    blocked = sorted({l.split("URL=")[1].split(" ")[0] for l in proxy_log("r5-proxy") if "blocked" in l})
    print("blocked paths:", blocked)


try:
    main()
finally:
    rm("r5-podman", "r5-proxy", "r5-alloy")
    sh("docker", "volume", "rm", "r5-sock")

print("\nFAILURES:", failures or "none")
sys.exit(1 if failures else 0)
