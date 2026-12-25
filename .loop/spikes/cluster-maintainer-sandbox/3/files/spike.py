"""Build the probe offline, run target, proxy and program containers, check each mode."""
import subprocess
import sys
import time

ROOT = "/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3"
N = "spike-sandbox-3"
IMG = N + ":probe"
VOL = N + "-sock"
LOCK = ["--user", "65532:65532", "--read-only", "--cap-drop=ALL", "--security-opt", "no-new-privileges"]


def run(*a, check=True, stdin=None):
    p = subprocess.run(a, capture_output=True, text=True, input=stdin, timeout=120)
    if check and p.returncode:
        sys.exit(f"FAILED {a}\n{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


def cleanup():
    run("docker", "rm", "-f", N + "-target", N + "-proxy", N + "-svc", check=False)
    run("docker", "network", "rm", N, check=False)
    run("docker", "volume", "rm", VOL, check=False)
    run("docker", "rmi", "-f", IMG, check=False)


BUILD = """set -e
go version
export GOPROXY=off GOFLAGS=-mod=mod CGO_ENABLED=0
go build -trimpath -o /w/ctx/out/probe .
GOOS=linux GOARCH=riscv64 go build -trimpath -o /w/out/probe-riscv64 . && echo riscv64 build ok
/w/ctx/out/probe gencert /w/ctx/files
"""
DOCKERFILE = """FROM scratch
COPY out/probe /probe
COPY files/a files/cert.pem /allowed/
COPY files/f /forbidden/f
COPY files/cert.pem files/key.pem /tls/
COPY --chown=65532:65532 files/run /run/proxy
ENTRYPOINT ["/probe"]
"""
MODES = [("none", "none", "mptcp"), ("none", "noinet", "tcp"), ("on", "noinet", "mptcp"),
         ("on", "noinet", "tcp"), ("on", "noinet+tfo", "mptcp"), ("on", "noinet+tfo", "tcp")]


def wait(name, text):
    for _ in range(150):
        out = run("docker", "logs", name)
        if text in out or "SETUP-FAIL" in out:
            return out
        time.sleep(0.2)
    return run("docker", "logs", name) + "\nTIMEOUT"


# What must hold in the full setup: Landlock on, noinet+tfo, plain TCP listener.
WANT = [
    "OLDTHREADS 8 forbidden_read=EACCES exec=EPERM inet=EPERM inet6=EPERM unix=ok",
    "https_allowed=ok https_unlisted=proxy403 https_wrongport=proxy403 tcp=EPERM udp=EPERM dns=EPERM",
    "families=1 inet_highbits=EPERM pair_unix=ok pair_inet=EPERM io_uring=ENOSYS",
    "GET http://svc:8080/ 200 inbound-hello",
    "GET http://svc:8080/fetch 200 fetch=ok",
]
CONTROL = "https_allowed=ok https_unlisted=proxy403 https_wrongport=proxy403 tcp=ok udp=ok dns=ok"

results = {}
cleanup()
try:
    print(run("docker", "version", "--format", "docker {{.Server.Version}} {{.Server.Arch}} kernel {{.Server.KernelVersion}}"))
    print(run("docker", "run", "--rm", "--user", "1000:1000", "-v", f"{ROOT}:/w", "-w", "/w/src",
              "-e", "GOPATH=/w/gopath", "-e", "GOCACHE=/w/gocache", "golang:1.27-trixie", "sh", "-c", BUILD))
    run("docker", "build", "-q", "-t", IMG, "-f", "-", ROOT + "/ctx", stdin=DOCKERFILE)
    run("docker", "network", "create", N)
    run("docker", "volume", "create", VOL)
    run("docker", "run", "-d", "--name", N + "-target", "--network", N, "--network-alias", "allowedpeer",
        "--network-alias", "otherpeer", *LOCK, IMG, "target")
    run("docker", "run", "-d", "--name", N + "-proxy", "--network", N, "-v", VOL + ":/run/proxy", *LOCK, IMG, "proxy")
    for m in MODES:
        run("docker", "run", "-d", "--name", N + "-svc", "--network", N, "--network-alias", "svc", "-v", VOL + ":/run/proxy:ro",
            "--tmpfs", "/data:uid=65532,mode=0700", *LOCK, IMG, "run", *m)
        out = wait(N + "-svc", "READY")
        out += run("docker", "run", "--rm", "--network", N, *LOCK, IMG, "get", "http://svc:8080/", "http://svc:8080/fetch", check=False)
        run("docker", "rm", "-f", N + "-svc")
        results[m] = out
        print("== landlock=%s seccomp=%s listener=%s\n%s" % (*m, out))
finally:
    cleanup()
full = results[MODES[-1]]
bad = [w for w in WANT if w not in full]
if "REACHED" in full:
    bad.append("an old internet socket was reused")
if CONTROL not in results[MODES[0]]:
    bad.append("control")
# Without limits every reuse must work, or the refusals above prove nothing.
if results[MODES[0]].count("=REACHED") != 4:
    bad.append("reuse control")
print("PROBLEMS", bad or "none")
sys.exit(1 if bad else 0)
