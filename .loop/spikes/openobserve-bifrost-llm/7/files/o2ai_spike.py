"""Risks R3 and R4 of openobserve-bifrost-llm: o2-ai beside unlicensed OpenObserve.

Runs, on one user-defined docker network: OpenFGA, OpenObserve Enterprise v1.2.0
at the production digest (env from openobserve.hcl, local disk instead of S3,
no license key) with O2_AI_ENABLED, O2_AGENT_URL and O2_AI_INTERNAL_SECRET, the
current o2-ai image (digest below) in gateway mode, and fakegw.py, a fake
OpenAI-compatible gateway standing in for Bifrost. tcpdump runs in the agent's
network namespace from before the agent starts, and in OpenObserve's.

Phases: startup (plus 70 s idle, past the 60 s prompt refresh), one assistant
question through OpenObserve's /ai/chat_stream (the fake gateway asks for an
OpenObserve MCP tool and the docs fetcher), one AutoInvestigate run (an
external alert opens an incident, which starts an sre-rca run), 30 s idle.

--risk r3: exit 0 only when OpenObserve, with no license, reports AI on, relays
the question to the agent and back with the fake gateway's answer, and drives
an sre-rca run into the agent (which needs the matching internal secret; a
wrong one is refused 401).
--risk r4: exit 0 only when the agent's netns shows no destination other than
the fake gateway, OpenObserve and loopback: no DNS query for another name, no
connection to another address. --mitigate adds the settings that should close
the leaks found.
"""

import argparse
import json
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
O2_IMG = ("public.ecr.aws/zinclabs/openobserve-enterprise@sha256:"
          "fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc")
AI_IMG = ("ghcr.io/openobserve/o2-ai@sha256:"
          "f55a13fc84b209a6213157e304484db3b151a81fdd4856838ab93c8899933d28")
FGA_IMG = "openfga/openfga:v1.23.0"
PY_IMG = "python:3.12-alpine"
DUMP_IMG = "r3r4-tcpdump:local"
SECRET = "Zq8vR2mT6yK4pW9sL1xC7nB3hF5jD0gA2eU8iO4"
ROOT = ("root@example.com", "Complexpass#123")

ap = argparse.ArgumentParser()
ap.add_argument("--risk", choices=["r3", "r4"], required=True)
ap.add_argument("--mitigate", action="store_true")
args = ap.parse_args()

P = f"o2ai-{args.risk}{'m' if args.mitigate else ''}"
NET, FGA, GW, AINS, AGENT, O2NS, O2 = (f"{P}-net", f"{P}-fga", f"{P}-gw", f"{P}-agent",
                                      f"{P}-agentproc", f"{P}-o2", f"{P}-o2proc")
DUMPA, DUMPO = f"{P}-dumpa", f"{P}-dumpo"
PORT = {"r3": 5298, "r4": 5299}[args.risk] + (2 if args.mitigate else 0)
BASE = f"http://127.0.0.1:{PORT}"
CAP = Path(subprocess.run(["mktemp", "-d"], capture_output=True, text=True).stdout.strip())
results = []


def sh(*a, check=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{a[:4]}: {r.stderr[-500:]}")
    return r.stdout


def call(method, path, body=None, auth=True, timeout=15, raw=None, headers=None):
    req = urllib.request.Request(BASE + path, method=method)
    if auth:
        import base64
        req.add_header("Authorization", "Basic " + base64.b64encode(":".join(ROOT).encode()).decode())
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, data=data, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return None, str(e)


def check(name, ok, detail=""):
    results.append(ok)
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:400]}", flush=True)


def logs(c, tail=None):
    a = ["docker", "logs"] + (["--tail", str(tail)] if tail else []) + [c]
    r = subprocess.run(a, capture_output=True, text=True)
    return r.stdout + r.stderr


def gw_lines():
    out = []
    for line in logs(GW).splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def cleanup():
    sh("docker", "rm", "-f", AGENT, O2, DUMPA, DUMPO, AINS, O2NS, GW, FGA, check=False)
    sh("docker", "network", "rm", NET, check=False)


def wait(fn, secs, step=1.0):
    end = time.time() + secs
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step)
    return None


marks = {}


def mark(name):
    marks[name] = time.time()
    print(f"--- phase {name} at {time.strftime('%H:%M:%S', time.gmtime(marks[name]))}Z", flush=True)


cleanup()
sh("docker", "network", "create", NET)
try:
    subnet = json.loads(sh("docker", "network", "inspect", NET))[0]["IPAM"]["Config"][0]["Subnet"]
    sh("docker", "run", "-d", "--name", FGA, "--network", NET, FGA_IMG, "run")
    sh("docker", "run", "-d", "--name", GW, "--network", NET,
       "-v", f"{HERE / 'fakegw.py'}:/gw.py:ro", PY_IMG, "python", "-u", "/gw.py")
    # Namespace holders: tcpdump joins each netns before the real process starts.
    sh("docker", "run", "-d", "--name", AINS, "--network", NET, "alpine:3.20", "sleep", "3600")
    sh("docker", "run", "-d", "--name", O2NS, "--network", NET, "-p", f"127.0.0.1:{PORT}:5080",
       "alpine:3.20", "sleep", "3600")
    for dump, ns, f in ((DUMPA, AINS, "agent.pcap"), (DUMPO, O2NS, "o2.pcap")):
        sh("docker", "run", "-d", "--name", dump, "--net", f"container:{ns}", "-v", f"{CAP}:/cap",
           DUMP_IMG, "tcpdump", "-i", "any", "-nn", "-U", "-s", "0", "-w", f"/cap/{f}")
    time.sleep(2)
    mark("startup")
    o2env = {
        # deployments/applications/services/openobserve.hcl, minus S3 and web identity.
        "ZO_LOCAL_MODE": "true", "ZO_DATA_DIR": "/data/", "ZO_COMPACT_DATA_RETENTION_DAYS": "30",
        "ZO_DISK_CACHE_MAX_SIZE": "4096", "ZO_WEB_URL": BASE, "ZO_TELEMETRY": "true",
        "O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FGA}:8080",
        "O2_SERVICE_STREAMS_ENABLED": "false", "RUST_LOG": "info",
        "ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
        # AI on, pointed at the agent; incidents and RCA on for AutoInvestigate.
        "O2_AI_ENABLED": "true", "O2_AGENT_URL": f"http://{AINS}:8000",
        "O2_AI_INTERNAL_SECRET": SECRET,
        "O2_INCIDENTS_ENABLED": "true", "O2_INCIDENTS_RCA_ENABLED": "true",
    }
    sh("docker", "run", "-d", "--name", O2, "--net", f"container:{O2NS}",
       *[x for k, v in o2env.items() for x in ("-e", f"{k}={v}")], O2_IMG)
    aienv = {
        "O2_INTERNAL_API_SECRET": SECRET,
        "O2_TOOL_API_URL": f"http://{O2NS}:5080/api/default/mcp",
        "O2_AI_GATEWAY_ENABLED": "true", "O2_AI_GATEWAY_URL": f"http://{GW}:8080/v1",
        "O2_AI_API_KEY": "sk-bf-fake-virtual-key", "O2_AI_MODEL": "deepseek-v4.1-flash",
    }
    if args.mitigate:
        aienv |= {"LITELLM_LOCAL_MODEL_COST_MAP": "True", "O2_DOCS_URL": ""}
    print("agent env:", sorted(aienv), flush=True)
    sh("docker", "run", "-d", "--name", AGENT, "--net", f"container:{AINS}",
       *[x for k, v in aienv.items() for x in ("-e", f"{k}={v}")], AI_IMG)

    ok = wait(lambda: call("GET", "/healthz", auth=False)[0] == 200, 90)
    check("OpenObserve /healthz 200", bool(ok))
    agent_up = wait(lambda: "Application startup complete" in logs(AGENT), 120)
    check("o2-ai agent started", bool(agent_up), logs(AGENT, 2).strip()[-300:])
    time.sleep(70)

    lic = json.loads(call("GET", "/api/license")[1] or "{}")
    check("no license key", lic.get("key") is None and lic.get("license") is None,
          {k: lic.get(k) for k in ("key", "license", "expired")})
    cfg = json.loads(call("GET", "/api/default/config")[1] or "{}")
    feats = cfg.get("features", {})
    check("config reports ai_enabled true and ai_assistant enabled",
          cfg.get("ai_enabled") is True and feats.get("ai_assistant") == "enabled",
          {"ai_enabled": cfg.get("ai_enabled"), "ai_assistant": feats.get("ai_assistant"),
           "incidents": feats.get("incidents"), "license_server_url": cfg.get("license_server_url")})

    mark("question")
    n0 = len(gw_lines())
    st, body = call("POST", "/api/default/ai/chat_stream", timeout=120,
                    body={"messages": [{"role": "user", "content": "How many error logs in the last hour?"}]})
    events = []
    for line in body.splitlines():
        if line.startswith("data: "):
            try:
                events.append(json.loads(line[6:]))
            except ValueError:
                pass
    types = [e.get("type") for e in events]
    answer = "".join(e.get("content", "") for e in events if e.get("type") == "message_delta")
    tools = [(e.get("tool"), e.get("success"), e.get("error_type")) for e in events
             if e.get("type") == "tool_result"]
    check("assistant question answered with the fake gateway's reply",
          st == 200 and "FAKEGW-ANSWER" in answer and "complete" in types,
          {"status": st, "answer": answer, "types": sorted(set(types)), "tool_results": tools})
    q_calls = gw_lines()[n0:]
    check("agent called the gateway for the question",
          any(c["path"].endswith("/chat/completions") for c in q_calls),
          [{k: c.get(k) for k in ("path", "x-ai-eg-model", "auth_scheme", "model", "roles")} for c in q_calls])
    time.sleep(5)

    mark("autoinvestigate")
    n1 = len(gw_lines())
    st, integ = call("POST", "/api/v2/default/incidents/integrations",
                     body={"name": "spike-src", "source_type": "generic"})
    token = json.loads(integ).get("token") if st in (200, 201) else None
    st, ev = call("POST", f"/api/v2/default/incidents/events/{token}", auth=False, body={
        "labels": {"alertname": "CheckoutErrors", "service": "checkout", "severity": "critical"},
        "annotations": {"summary": "checkout 5xx rate above 5%"},
        "status": "firing", "title": "checkout errors spiking", "severity": "critical"})
    check("external alert accepted, opening an incident", st in (200, 201, 202), f"{st} {ev}")

    def rca():
        inc = json.loads(call("GET", "/api/v2/default/alerts/incidents")[1] or "{}").get("incidents") or []
        r = inc and inc[0].get("rca")
        return r if r and r.get("state") not in (None, "queued", "running", "pending") else None

    r = wait(rca, 120, 2)
    alog = logs(AGENT)
    rca_calls = gw_lines()[n1:]
    check("incident started an sre-rca run that reached the agent and the gateway",
          bool(r) and "agent=sre-rca" in alog and len(rca_calls) > 0,
          {"rca": r and {k: r.get(k) for k in ("state", "outcome")},
           "detail": r and r.get("summary", {}).get("detail"), "gateway_calls": len(rca_calls)})
    bad = []
    for hdr in ({}, {"X-O2-Internal-Secret": "wrong-" + SECRET[6:]}):
        code = sh("docker", "exec", GW, "python", "-c",
                  "import urllib.request,json,sys\n"
                  f"r=urllib.request.Request('http://{AINS}:8000/sre-rca/query',"
                  f"data=b'{{\"query\":\"x\"}}',headers={{'content-type':'application/json',**{hdr!r}}})\n"
                  "try: print(urllib.request.urlopen(r,timeout=20).status)\n"
                  "except urllib.error.HTTPError as e: print(e.code)", check=False).strip()
        bad.append(code)
    check("agent refuses sre-rca without the secret or with a wrong one", bad == ["401", "401"], bad)
    time.sleep(30)
    mark("end")
finally:
    sh("docker", "stop", "-t", "2", DUMPA, DUMPO, check=False)
    print("agent log tail:\n" + "\n".join(
        logs(AGENT, 15).splitlines()[-15:]))


# ---- pcap analysis ----
def ip_in(ip, cidr):
    net, bits = cidr.split("/")
    a = struct.unpack("!I", socket.inet_aton(ip))[0]
    b = struct.unpack("!I", socket.inet_aton(net))[0]
    m = (0xFFFFFFFF << (32 - int(bits))) & 0xFFFFFFFF
    return a & m == b & m


def qname(buf, off):
    labels = []
    while off < len(buf) and buf[off]:
        if buf[off] & 0xC0:
            return ".".join(labels), off + 2
        n = buf[off]
        labels.append(buf[off + 1:off + 1 + n].decode("latin1"))
        off += 1 + n
    return ".".join(labels), off + 1


def sni(payload):
    try:
        if payload[0] != 0x16 or payload[5] != 0x01:
            return None
        p = 9 + 2 + 32
        p += 1 + payload[p]
        p += 2 + struct.unpack("!H", payload[p:p + 2])[0]
        p += 1 + payload[p]
        end = p + 2 + struct.unpack("!H", payload[p:p + 2])[0]
        p += 2
        while p < end:
            t, ln = struct.unpack("!HH", payload[p:p + 4])
            if t == 0:
                return payload[p + 9:p + 4 + ln].decode()
            p += 4 + ln
    except Exception:
        return None


def parse(path):
    data = path.read_bytes()
    lt = struct.unpack("<I", data[20:24])[0]
    hl = {113: 16, 276: 20}[lt]
    off, out = 24, []
    while off + 16 <= len(data):
        ts, us, cap, _ = struct.unpack("<IIII", data[off:off + 16])
        pkt = data[off + 16:off + 16 + cap]
        off += 16 + cap
        ip = pkt[hl:]
        if not ip or ip[0] >> 4 != 4:
            if ip and ip[0] >> 4 == 6:
                out.append({"t": ts + us / 1e6, "v6": True})
            continue
        ihl = (ip[0] & 15) * 4
        proto, src, dst = ip[9], socket.inet_ntoa(ip[12:16]), socket.inet_ntoa(ip[16:20])
        l4 = ip[ihl:]
        e = {"t": ts + us / 1e6, "proto": proto, "src": src, "dst": dst}
        if proto == 6 and len(l4) >= 20:
            e["sport"], e["dport"] = struct.unpack("!HH", l4[:4])
            flags = l4[13]
            e["syn"] = bool(flags & 2) and not flags & 16
            e["payload"] = l4[(l4[12] >> 4) * 4:]
        elif proto == 17 and len(l4) >= 8:
            e["sport"], e["dport"] = struct.unpack("!HH", l4[:4])
            e["payload"] = l4[8:]
        out.append(e)
    return out


def phase(t):
    name = "before"
    for k, v in sorted(marks.items(), key=lambda kv: kv[1]):
        if t >= v:
            name = k
    return name


local_names = {NET, FGA, GW, AINS, AGENT, O2NS, O2}


def summarize(label, pkts, own_ip_names):
    ip2name, queries, conns, snis, v6 = {}, {}, {}, {}, 0
    for e in pkts:
        if e.get("v6"):
            v6 += 1
            continue
        pl = e.get("payload") or b""
        if e["proto"] == 17 and "127.0.0.11" in (e["src"], e["dst"]) and len(pl) > 12:
            qd, an = struct.unpack("!HH", pl[4:8])
            name, p = qname(pl, 12)
            if e["dst"] == "127.0.0.11":
                qt = struct.unpack("!H", pl[p:p + 2])[0] if p + 2 <= len(pl) else 0
                queries.setdefault(name, set()).add(phase(e["t"]))
            elif an:
                p += 4
                for _ in range(an):
                    if pl[p] & 0xC0:
                        p += 2
                    else:
                        _, p = qname(pl, p)
                    typ, _, _, rdl = struct.unpack("!HHIH", pl[p:p + 10])
                    if typ == 1:
                        ip2name[socket.inet_ntoa(pl[p + 10:p + 14])] = name
                    p += 10 + rdl
        if e.get("syn"):
            conns.setdefault((e["dst"], e["dport"]), set()).add(phase(e["t"]))
        elif e["proto"] == 17 and e["dst"] != "127.0.0.11" and not e["dst"].startswith("127.") \
                and not ip_in(e["dst"], subnet) and e["src"] != "127.0.0.11":
            conns.setdefault((e["dst"], e.get("dport")), set()).add(phase(e["t"]) + "/udp")
        if e["proto"] == 6 and pl[:1] == b"\x16":
            s = sni(pl)
            if s:
                snis.setdefault(s, set()).add(phase(e["t"]))
    ext_q = {n: sorted(p) for n, p in queries.items() if n.split(".")[0] not in local_names}
    ext_c = {}
    for (ip, port), ph in conns.items():
        if ip.startswith("127.") or ip_in(ip, subnet):
            continue
        ext_c[f"{ip}:{port} ({ip2name.get(ip, '?')})"] = sorted(ph)
    loc_c = sorted({f"{own_ip_names.get(ip, ip)}:{port}" for (ip, port) in conns
                    if ip_in(ip, subnet)})
    loop_c = sorted({port for (ip, port) in conns if ip.startswith("127.")})
    print(f"\n== {label} netns ==")
    print(" DNS names queried (not on the spike network):", json.dumps(ext_q))
    print(" TLS SNI seen:", json.dumps({k: sorted(v) for k, v in snis.items()}))
    print(" connections off the spike network:", json.dumps(ext_c))
    print(" connections on the spike network:", loc_c)
    print(" loopback ports connected:", loop_c, "| IPv6 packets:", v6)
    return ext_q, ext_c


ips = {}
for c in (FGA, GW, AINS, O2NS):
    try:
        ips[json.loads(sh("docker", "inspect", c))[0]["NetworkSettings"]["Networks"][NET]["IPAddress"]] = c
    except Exception:
        pass
sh("docker", "rm", "-f", AGENT, O2, DUMPA, DUMPO, AINS, O2NS, GW, FGA, check=False)
sh("docker", "network", "rm", NET, check=False)
print("phases:", {k: time.strftime("%H:%M:%S", time.gmtime(v)) for k, v in marks.items()})
aq, ac = summarize("o2-ai agent", parse(CAP / "agent.pcap"), ips)
summarize("OpenObserve (context only, out of scope for R4)", parse(CAP / "o2.pcap"), ips)

if args.risk == "r3":
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)
clean = not aq and not ac
print(f"\nR4: agent reached {'only the gateway, OpenObserve and loopback' if clean else 'other hosts'}")
sys.exit(0 if clean and all(results) else 1)
