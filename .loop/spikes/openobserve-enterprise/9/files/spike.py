"""What does OpenObserve Enterprise v1.2.0 send home with no license key?

Three runs on a docker network with no egress (--internal). dnsmasq answers
every name with the catcher's address and logs the query; the catcher logs
every HTTP request in full and the SNI of every TLS ClientHello on 443.

  ent-redirect  enterprise, telemetry and license URLs pointed at the catcher
                over plain http, heartbeat 45 s, so bodies are readable
  ent-default   enterprise, all defaults: which hosts it tries, and whether
                anything breaks when they are unreachable
  oss-default   open-source image, all defaults, for comparison

Exit 0 only if every captured telemetry/license payload carries nothing but
ingestion metrics, a cluster/instance id and contact info (the EULA wording).
"""
import json, os, re, subprocess, sys, time

D = "/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry"
NET, SUB = "spike-tel", "172.31.99"
ENT = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
OSS = "openobserve/openobserve:v1.2.0"
ROOT = ["-e", "ZO_ROOT_USER_EMAIL=root@example.test", "-e", "ZO_ROOT_USER_PASSWORD=FakePass#12345"]
FAKE = ["root@example.test", "alice.fake@example.test", "Alicefake", "Testperson",
        "zzsecret_stream_fake", "zzotlplogs_fake", "zzsvc-fake-orders", "zzspan-fake",
        "zzvalue-fake", "zzlogline-fake", "zzjsonline-fake", "oo-fakehost", "FakePass"]
ALLOWED = re.compile(r"(size|ingest|volume|_mb$|^instance|cluster_id|license|email|company|contact)")


def sh(*a, check=False, quiet=False):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode:
        print("FAILED", a, r.stderr[-500:])
        sys.exit(2)
    return r.stdout + r.stderr


def cleanup():
    sh("docker", "rm", "-f", "spk-oo", "spk-dns", "spk-catcher")
    sh("docker", "network", "rm", NET)


def run(name, image, env, wait):
    cleanup()
    logdir = f"{D}/out/{name}"
    os.makedirs(logdir, exist_ok=True)
    open(f"{logdir}/catch.jsonl", "w").close()
    os.chmod(logdir, 0o777)
    os.chmod(f"{logdir}/catch.jsonl", 0o666)
    sh("docker", "network", "create", "--internal", "--subnet", f"{SUB}.0/24", NET, check=True)
    sh("docker", "run", "-d", "--name", "spk-catcher", "--network", NET, "--ip", f"{SUB}.10",
       "-v", f"{D}:/app:ro", "-v", f"{logdir}:/log", "spike-tel-tools:local",
       "python3", "-u", "/app/catcher.py", check=True)
    sh("docker", "run", "-d", "--name", "spk-dns", "--network", NET, "--ip", f"{SUB}.2",
       "spike-tel-tools:local", "dnsmasq", "-k", "--log-queries", "--log-facility=-",
       "--no-resolv", f"--address=/#/{SUB}.10", check=True)
    time.sleep(2)
    sh("docker", "run", "-d", "--name", "spk-oo", "--network", NET, "--network-alias", "oo",
       "--hostname", "oo-fakehost", "--dns", f"{SUB}.2", *ROOT, *env, image, check=True)
    print(f"\n######## {name} ({image})")
    print(sh("docker", "exec", "spk-catcher", "python3", "/app/client.py", "wait").strip())
    t0 = time.time()
    print(sh("docker", "exec", "spk-catcher", "python3", "/app/client.py", "exercise").strip())
    time.sleep(max(0, wait - (time.time() - t0)))
    print(sh("docker", "exec", "spk-catcher", "python3", "/app/client.py", "after").strip())
    sh("docker", "stop", "-t", "25", "spk-oo")
    time.sleep(2)
    oolog = sh("docker", "logs", "spk-oo")
    dns = sh("docker", "logs", "spk-dns")
    open(f"{logdir}/oo.log", "w").write(oolog)
    open(f"{logdir}/dns.log", "w").write(dns)
    cleanup()
    return [json.loads(l) for l in open(f"{logdir}/catch.jsonl") if l.strip()], oolog, dns


def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from flat(v, f"{p}.{k}" if p else k)
    elif isinstance(o, list) and o and all(isinstance(x, dict) for x in o):
        for x in o[:1]:
            yield from flat(x, p + "[]")
    else:
        yield p, o


def report(name, recs, oolog, dns):
    print(f"\n==== {name}: DNS names queried")
    names = {}
    for m in re.finditer(r"query\[(\w+)\] (\S+) from", dns):
        names[m.group(2)] = names.get(m.group(2), 0) + 1
    for n, c in sorted(names.items()):
        print(f"  {c:4d}x {n}")
    print(f"==== {name}: TLS ClientHello SNI on 443")
    sni = {}
    for r in recs:
        if r["kind"] == "tls":
            sni.setdefault(r.get("sni"), []).append(r["t"])
    for s, ts in sorted(sni.items(), key=lambda x: str(x[0])):
        print(f"  {len(ts):4d}x {s}  at {ts[:6]}")
    print(f"==== {name}: HTTP requests")
    extra = set()
    leaks = set()
    for r in recs:
        if r["kind"] != "http":
            continue
        h = {k: v for k, v in r["headers"].items()}
        print(f"  [{r['t']}] {r['method']} :{r['port']}{r['path']} headers={json.dumps(h)}")
        try:
            body = json.loads(r["body"]) if r["body"] else None
        except Exception:
            body = None
        print("    body:", (r["body"][:3000] + ("..." if len(r["body"]) > 3000 else "")))
        for f in FAKE:
            if f in r["body"] or f in json.dumps(h):
                leaks.add(f)
        if isinstance(body, dict):
            for k, v in flat(body):
                leaf = k.split(".")[-1]
                if k.startswith("properties.") or k.startswith("batch[]"):
                    if not ALLOWED.search(leaf):
                        extra.add(leaf)
    print(f"==== {name}: fake values seen in any payload: {sorted(leaks) or 'none'}")
    print(f"==== {name}: payload fields outside ingestion/cluster-id/contact: {sorted(extra) or 'none'}")
    pat = re.compile(r"telemetry|track event|license|usage|github|zinclabs|openobserve\.ai|mmdb|"
                     r"pricing|error sending|failed to send|report", re.I)
    lines = [l for l in oolog.splitlines() if pat.search(l)]
    print(f"==== {name}: {len(lines)} matching log lines (first 60, deduped)")
    seen = set()
    for l in lines:
        k = re.sub(r"^\S+ \S+ ", "", l)[:220]
        if k not in seen:
            seen.add(k)
            print("   ", k)
        if len(seen) >= 60:
            break
    return leaks, extra


ent_redirect_env = []
for kv in ["ZO_TELEMETRY_URL=http://catcher-alias:8080", "ZO_TELEMETRY_HEARTBEAT=45",
           "ZO_KEYEVENT_TELEMETRY_URL=http://catcher-alias:8080/keyevent",
           "O2_LICENSE_SERVER_URL=http://catcher-alias:8080/licsrv", "O2_LICENSE_CHECK_INTERVAL=30"]:
    ent_redirect_env += ["-e", kv.replace("catcher-alias", f"{SUB}.10")]

results = {}
if sys.argv[1:] == ["quiet"]:
    # Can the enterprise build be told to stay silent? Telemetry off, the mmdb
    # download and model-pricing sync off; telemetry URL still on the catcher
    # with a 20 s heartbeat, so any track event that ignores ZO_TELEMETRY shows.
    env = []
    for kv in ["ZO_TELEMETRY=false", f"ZO_TELEMETRY_URL=http://{SUB}.10:8080",
               "ZO_TELEMETRY_HEARTBEAT=20", "ZO_MMDB_DISABLE_DOWNLOAD=true",
               "ZO_MODEL_PRICING_ENABLED=false"]:
        env += ["-e", kv]
    recs, oolog, dns = run("ent-quiet", ENT, env, 90)
    report("ent-quiet", recs, oolog, dns)
    names = set(re.findall(r"query\[\w+\] (\S+) from", dns))
    http = [r for r in recs if r["kind"] == "http"]
    print("\n#### verdict: names queried", sorted(names), "http hits", len(http))
    sys.exit(1 if http or "e1.zinclabs.dev" in names else 0)

results = {}
for name, image, env, wait in [("ent-redirect", ENT, ent_redirect_env, 200),
                               ("ent-default", ENT, [], 120),
                               ("oss-default", OSS, [], 90)]:
    recs, oolog, dns = run(name, image, env, wait)
    results[name] = report(name, recs, oolog, dns)

leaks, extra = results["ent-redirect"]
print("\n#### verdict")
print("enterprise payload fields beyond ingestion metrics, cluster id, contact:", sorted(extra))
print("enterprise fake values seen:", sorted(leaks))
sys.exit(1 if extra or (leaks - {"root@example.test"}) else 0)
