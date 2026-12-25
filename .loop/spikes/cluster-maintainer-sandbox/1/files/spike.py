"""Build the probe offline, run it under Docker's default profile, check every mode."""
import re
import subprocess
import sys

ROOT = "/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1"
GO = "golang:1.27-trixie"
IMG = "spike-sandbox-1:probe"
NET = "spike-sandbox-1"
PEER = "spike-sandbox-1-peer"
LOCK = ["--user", "65532:65532", "--read-only", "--cap-drop=ALL", "--security-opt", "no-new-privileges",
        "--tmpfs", "/data:uid=65532,mode=0700"]


def run(*a, check=True, stdin=None):
    p = subprocess.run(a, capture_output=True, text=True, input=stdin, timeout=120)
    if check and p.returncode:
        sys.exit(f"FAILED {a}\n{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


def cleanup():
    run("docker", "rm", "-f", PEER, check=False)
    run("docker", "network", "rm", NET, check=False)
    run("docker", "rmi", "-f", IMG, check=False)


BUILD = """set -e
go version
export GOPROXY=off GOFLAGS=-mod=readonly CGO_ENABLED=0
grep -E 'landlock|seccomp|x/sys|psx' go.mod
go build -trimpath -o /w/ctx/out/probe .
GOOS=linux GOARCH=riscv64 go build -trimpath -o /w/out/probe-riscv64 .
go version -m /w/out/probe-riscv64 | grep -E 'GOARCH|CGO'
"""

# Expected results per (landlock, seccomp) mode: forbidden_read, exec, tcp_8081.
EXPECT = {
    ("none", "none"): ("ok", "ok", "ok"),
    ("tsync", "none"): ("EACCES", "ok", "EACCES"),
    ("allthreads", "none"): ("EACCES", "ok", "EACCES"),
    ("none", "raw"): ("ok", "EPERM", "ok"),
    ("none", "elastic"): ("ok", "EPERM", "ok"),
    ("tsync", "raw"): ("EACCES", "EPERM", "EACCES"),
    ("tsync", "elastic"): ("EACCES", "EPERM", "EACCES"),
    ("allthreads", "raw"): ("EACCES", "EPERM", "EACCES"),
}

bad = []
cleanup()
try:
    print(run("docker", "version", "--format", "docker {{.Server.Version}} {{.Server.Arch}} kernel {{.Server.KernelVersion}}"),
          run("docker", "info", "--format", "{{.SecurityOptions}}"))
    print(run("docker", "run", "--rm", "--user", "1000:1000", "-v", f"{ROOT}:/w", "-w", "/w/src",
              "-e", "GOPATH=/w/gopath", "-e", "GOCACHE=/w/gocache", GO, "sh", "-c", BUILD))
    df = 'FROM scratch\nCOPY out/probe /probe\nCOPY files/a /allowed/a\nCOPY files/f /forbidden/f\nENTRYPOINT ["/probe"]\n'
    run("docker", "build", "-q", "-t", IMG, "-f", "-", ROOT + "/ctx", stdin=df)
    run("docker", "network", "create", NET)
    run("docker", "run", "-d", "--name", PEER, "--network", NET, "--network-alias", "spikepeer", IMG, "serve")
    print(run("docker", "run", "--rm", *LOCK, IMG, "archinfo"))
    for (l, s), (fr, ex, t81) in EXPECT.items():
        out = run("docker", "run", "--rm", *LOCK, "--network", NET, IMG, "run", l, s, check=False)
        print(f"== landlock={l} seccomp={s}\n{out}")
        want = f"allowed_read=ok forbidden_read={fr} exec={ex} data_write=ok tcp_8080=ok tcp_8081={t81}"
        env_ok = re.search(r"Uid: 65532 .*CapEff: 0+; CapBnd: 0+; NoNewPrivs: 1; Seccomp: 2; .*rootfs_write=EROFS", out)
        if f"MAIN {want}\n" not in out or f"OLDTHREADS 8 {want}\n" not in out or not env_ok:
            bad.append((l, s))
finally:
    cleanup()
print("MISMATCHES", bad or "none")
sys.exit(1 if bad else 0)
