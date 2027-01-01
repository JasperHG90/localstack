import atexit, concurrent.futures, json, pathlib, re, signal, subprocess, sys, time, urllib.request

IMAGE = "ghcr.io/aldemaroc/forage@sha256:fbfa3ef909a02d288ff71f0043075d315502c59b701a26895a2d9e56c7319aa5"
NAME = "spike-hermes-forage"
URL = "http://127.0.0.1:13672"


def docker(*args, check=True):
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"docker {args[0]} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def remove():
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)


def start(memory="2g"):
    mem = dict(l.split(":") for l in open("/proc/meminfo"))
    free_mb = int(mem["MemAvailable"].split()[0]) // 1024
    print(f"VM available memory {free_mb} MB")
    if free_mb < 6000:
        raise SystemExit("too little memory in the VM, not starting")
    if docker("ps", "-aq", "--filter", f"name=^{NAME}$"):
        raise SystemExit("a container with our name exists, not starting")
    atexit.register(remove)
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(1))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    t = time.time()
    docker("run", "-d", "--init", "--name", NAME, "--cap-drop", "ALL",
           "--security-opt", "no-new-privileges", "--memory", memory, "--memory-swap", memory,
           "--pids-limit", "1024", "--tmpfs", "/var/lib/forage:size=16m,mode=0755",
           "-p", "127.0.0.1:13672:3672", IMAGE)
    while True:
        try:
            health = json.load(urllib.request.urlopen(URL + "/health", timeout=3))
            break
        except OSError:
            if time.time() - t > 90:
                print(docker("logs", "--tail", "40", NAME))
                raise SystemExit("forage did not come up")
            time.sleep(1)
    print(f"forage {health['version']} healthy after {time.time() - t:.1f} s")
    print("runtime, caps dropped, caps added, shm:", docker(
        "inspect", "--format", "{{.HostConfig.Runtime}} {{.HostConfig.CapDrop}} {{.HostConfig.CapAdd}} {{.HostConfig.ShmSize}}", NAME))


def post(path, body, timeout=170):
    t = time.time()
    req = urllib.request.Request(URL + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Cache-Control": "no-cache"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=timeout))
    except Exception as e:
        r = {"success": False, "error": f"client: {type(e).__name__} {e}"}
    r["_s"] = time.time() - t
    return r


def search(query, language, limit=5):
    return post("/search", {"query": query, "language": language, "limit": limit})


def engines(r):
    return (r.get("data") or {}).get("engines") or r.get("engines") or {}


def show(r, label):
    web = (r.get("data") or {}).get("web", []) if isinstance(r.get("data"), dict) else []
    eng = {k: v.get("error_type") or v["status"] for k, v in engines(r).items()}
    print(f"{label}: {len(web)} results, {r['_s']:.1f} s, engines {eng}", r.get("error", "")[:200])
    return web


def renders(results):
    """Result pages asked from a search engine, retries included."""
    log = subprocess.run(["docker", "logs", NAME], capture_output=True, text=True)
    bad = re.findall(r"SERP (\w+) (?:classified (\w+)|parse raised)", log.stdout + log.stderr)
    good = sum(v["status"] != "error" for r in results for v in engines(r).values())
    return good + len(bad), bad
