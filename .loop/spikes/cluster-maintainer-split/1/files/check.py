"""Run the would-be Go hook on PR 23's module with prek's Go; exit 0 only if all pass."""
import os
import subprocess
import sys

S = "/tmp/claude-1000/s/852205602085/scratchpad"
GOROOT = "/home/vscode/.cache/prek/tools/go/1.27.4"
MOD = f"{S}/pr23/.okf/prototypes/cluster-agent"
C = f"{S}/spike-split"
base = {
    "HOME": f"{C}/home",
    "PATH": f"{GOROOT}/bin:/usr/bin:/bin",
    "GOROOT": GOROOT,
    "GOTOOLCHAIN": "local",
    "GOFLAGS": "-mod=readonly",
    "GOPATH": f"{C}/gopath",
    "GOMODCACHE": f"{C}/gomod",
    "GOCACHE": f"{C}/gocache",
}
os.makedirs(base["HOME"], exist_ok=True)
failed = []


def run(label, cmd, env, want_empty=False):
    p = subprocess.run(cmd, cwd=MOD, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ok = p.returncode == 0 and not (want_empty and p.stdout.strip())
    print(f"== {label}: {'PASS' if ok else 'FAIL'} (exit {p.returncode})\n{p.stdout[-6000:]}", flush=True)
    if not ok:
        failed.append(label)


run("go version", ["go", "version"], base)
run("gofmt -l", ["gofmt", "-l", "."], base, want_empty=True)
for cgo in ("default", "0"):
    env = base if cgo == "default" else {**base, "CGO_ENABLED": "0"}
    run(f"CGO_ENABLED {cgo}", ["go", "env", "CGO_ENABLED"], env)
    run(f"go vet, cgo {cgo}", ["go", "vet", "./..."], env)
    run(f"go test, cgo {cgo}", ["go", "test", "-count=1", "-v", "./..."], env)
print("files left out by the build tag:", subprocess.run(
    ["go", "list", "-f", "{{.IgnoredGoFiles}}", "./..."], cwd=MOD, env=base, text=True, capture_output=True).stdout)
print("FAILED:", failed or "none")
sys.exit(1 if failed else 0)
