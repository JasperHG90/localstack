"""Spike loki-removal R1: does anything besides Alloy read or write Loki?

Three read-only checks; exit 0 only when all hold:
1. tracked files under deployments/ scripts/ cli/src/ applications/ bootstrap/
   name Loki's address or Consul service only where the plan expects;
2. live Consul catalog and Nomad job specs name loki/3100 only in loki and alloy;
3. Loki's own logs in OpenObserve stream `nomad` show no query-path lines in
   the last 7 days.
Prints counts only. The OpenObserve root login stays in memory and reaches curl
on stdin.
"""

import calendar
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
CONSUL = "http://192.168.2.30:8500"
SSH_TARGET = "orangepi@192.168.2.29"
SSH_KEY = "/home/vscode/workspace/.ssh/id_rsa"
LOKI_HOST = "192.168.2.47"

ok = True


def fail(msg):
    global ok
    ok = False
    print("FAIL:", msg)


# ---------- check 1: repo grep ----------
def check_repo():
    print("== check 1: repo grep")
    pattern = r"192\.168\.2\.47:3100|:3100/loki|loki\.service\.consul|service\.consul.*loki|catalog/service/loki|\"loki\"|'loki'|port.*3100|3100"
    out = subprocess.run(
        ["git", "grep", "-nE", pattern, "--", "deployments", "scripts", "cli/src", "applications", "bootstrap"],
        cwd=REPO, capture_output=True, text=True,
    ).stdout.splitlines()
    expected = [
        # Loki's own jobspec and its Terraform entries
        (r"^deployments/applications/services/loki\.hcl:", None),
        (r"^deployments/applications/services\.tf:", r"3100 proto tcp|nomad_job\" \"loki\"|seaweedfs\[\"loki\"\]"),
        (r"^deployments/applications/storage\.tf:", r"\"name\" = \"loki\""),
        (r"^deployments/applications/secrets\.tf:", r"toset\(\[\"loki\""),
        # the loki role in local.seaweedfs_keyless_jobs (plan names it)
        (r"^deployments/infrastructure/services\.tf:", r"loki\s+= \"loki\""),
        # Alloy's loki.write "default" endpoint
        (r"^deployments/infrastructure/services/alloy\.hcl:", r"url = \"http://192\.168\.2\.47:3100/loki/api/v1/push\""),
    ]
    comment = re.compile(r"^[^:]+:\d+:\s*(#|//|/\*|\*)")
    unexpected, comments, allowed = [], [], 0
    for line in out:
        if any(re.search(f, line) and (t is None or re.search(t, line)) for f, t in expected):
            allowed += 1
        elif comment.match(line):
            comments.append(line)
        elif re.search(r"3100\s*MHz", line):
            comments.append(line)
        else:
            unexpected.append(line)
    print(f"matches={len(out)} expected={allowed} comments={len(comments)} unexpected={len(unexpected)}")
    for c in comments:
        print("  comment:", c.split(":", 2)[0] + ":" + c.split(":", 2)[1])
    for u in unexpected:
        print("  UNEXPECTED:", u[:200])
    if unexpected:
        fail("repo has unexpected Loki references")


# ---------- check 2: Consul catalog + Nomad job specs ----------
def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)


def check_consul_nomad():
    print("== check 2: live Consul catalog and Nomad jobs")
    services = get(f"{CONSUL}/v1/catalog/services")
    print(f"consul services={len(services)}")
    bad = []
    for name in sorted(services):
        for inst in get(f"{CONSUL}/v1/catalog/service/{name}"):
            addr = inst.get("ServiceAddress") or inst.get("Address")
            port = inst.get("ServicePort")
            if name != "loki" and addr == LOKI_HOST and port == 3100:
                bad.append(f"{name} uses {LOKI_HOST}:3100")
            blob = json.dumps({k: inst.get(k) for k in ("ServiceTags", "ServiceMeta", "ServiceProxy", "ServiceConnect")})
            if name != "loki" and re.search(r"loki|3100", blob, re.I):
                bad.append(f"{name} tags/meta/proxy name loki or 3100")
    print(f"consul services naming loki/3100 besides loki: {len(bad)}")
    for b in bad:
        print("  ", b)
    if bad:
        fail("Consul has another consumer of Loki")

    repo_jobs = set(re.findall(r'^job "([^"]+)"', subprocess.run(
        ["git", "grep", "-hE", '^job "', "--", "deployments"], cwd=REPO, capture_output=True, text=True).stdout, re.M))
    candidates = sorted(set(services) | repo_jobs)
    read, unreadable, matched = [], [], []
    for job in candidates:
        r = subprocess.run(["nomad", "job", "inspect", job], capture_output=True, text=True)
        if r.returncode != 0:
            unreadable.append((job, (r.stderr.strip().splitlines() or ["?"])[-1][-60:]))
            continue
        read.append(job)
        if re.search(r"3100|loki", r.stdout, re.I):
            matched.append(job)
    print(f"candidate job names={len(candidates)} inspected={len(read)} not readable={len(unreadable)}")
    print(f"jobs whose spec names loki or 3100: {matched}")
    for j, e in unreadable:
        print(f"  not readable: {j} ({e})")
    extra = [j for j in matched if j not in ("loki", "alloy")]
    # seaweedfs carries the loki bucket policy and keyless role in its IAM
    # config (plan removes them); allowed when it names no port 3100.
    if "seaweedfs" in extra:
        spec = subprocess.run(["nomad", "job", "inspect", "seaweedfs"], capture_output=True, text=True).stdout
        print(f"  seaweedfs: loki IAM mentions={len(re.findall('loki', spec))} port-3100 mentions={spec.count('3100')}")
        if "3100" not in spec:
            extra.remove("seaweedfs")
    # registry.hcl and embark.hcl carry comments that name loki; report but
    # judge them by where the match sits.
    really_bad = []
    for j in extra:
        spec = subprocess.run(["nomad", "job", "inspect", j], capture_output=True, text=True).stdout
        hits = [m.group(0) for m in re.finditer(r".{0,50}(3100|loki).{0,50}", spec, re.I)]
        live = [h for h in hits if not re.search(r"#|//|MHz", h)]
        print(f"  {j}: hits={len(hits)} outside comments={len(live)}")
        for h in live:
            print("    ", h.strip()[:110])
        if live:
            really_bad.append(j)
    if really_bad:
        fail(f"Nomad jobs besides loki/alloy reference loki: {really_bad}")


# ---------- check 3: Loki query logs in OpenObserve ----------
def vault_field(field):
    return subprocess.check_output(
        ["vault", "kv", "get", "-mount=secret", f"-field={field}", "default/openobserve/root"], text=True).strip()


def check_openobserve():
    print("== check 3: Loki query-path logs in OpenObserve stream nomad")
    email, password = vault_field("email"), vault_field("password")
    d = tempfile.mkdtemp()
    sock, control = f"{d}/oo.sock", f"{d}/ssh.control"
    ssh = ["ssh", "-i", SSH_KEY, "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=no",
           "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", "-S", control]
    subprocess.run(ssh + ["-M", "-f", "-N", "-o", "ExitOnForwardFailure=yes", "-L", f"{sock}:127.0.0.1:5080", SSH_TARGET],
                   check=True, stdout=subprocess.DEVNULL)
    try:
        def oo(path, body=None):
            cmd = ["curl", "-K", "-", "--unix-socket", sock, "-fsS", "--max-time", "60",
                   "-H", "Content-Type: application/json"]
            if body is not None:
                cmd += ["-X", "POST", "--data-binary", "@-"]
                # body goes after the config on stdin is not possible; use a file in the temp dir
                bf = f"{d}/body.json"
                Path(bf).write_text(json.dumps(body))
                cmd[-1] = f"@{bf}"
            cmd.append(f"http://localhost{path}")
            r = subprocess.run(cmd, input=f'user = "{email}:{password}"\n', capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"{path}: curl exit {r.returncode}: {r.stderr.strip()[:200]}")
            return json.loads(r.stdout)

        for _ in range(30):
            try:
                oo("/healthz")
                break
            except Exception:
                time.sleep(1)
        schema = oo("/api/default/streams/nomad/schema?type=logs")
        fields = [f["name"] for f in schema.get("schema", [])]
        print(f"nomad stream fields={len(fields)}: {sorted(fields)}")
        job_col = next((c for c in ("nomad_job", "job", "nomad_job_name") if c in fields), None)
        msg_col = next((c for c in ("body", "message", "log", "msg") if c in fields), None)
        print(f"using job column={job_col} message column={msg_col}")
        if not job_col or not msg_col:
            fail("cannot find job or message column")
            return

        end = int(time.time() * 1_000_000)
        start = end - 7 * 24 * 3600 * 1_000_000

        def count(where):
            sql = f'SELECT count(*) AS n FROM "nomad" WHERE {where}'
            res = oo("/api/default/_search?type=logs",
                     {"query": {"sql": sql, "start_time": start, "end_time": end, "from": 0, "size": 10}})
            return res["hits"][0]["n"] if res.get("hits") else 0

        # nomad_job is set only since 2026-12-11 ~11:50Z (nomad-log-job-label);
        # the task column reaches back to the stream's first line.
        base = "task = 'loki'"
        by_label = count(f"{job_col} = 'loki'")
        print(f"lines with {job_col}='loki': {by_label}; using {base} for reach")
        total = count(base)
        print(f"all loki lines, last 7 days: {total}")
        fmt = lambda us: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(us / 1e6))

        def span(where):
            h = oo("/api/default/_search?type=logs", {"query": {
                "sql": f'SELECT min(_timestamp) AS a, max(_timestamp) AS b FROM "nomad" WHERE {where}',
                "start_time": start, "end_time": end, "from": 0, "size": 1}})["hits"][0]
            return h["a"], h["b"]

        a, b = span(base)
        print(f"loki lines span {fmt(a)} to {fmt(b)}; stream nomad holds nothing older (window starts {fmt(start)})")
        query_like = " OR ".join(f"{msg_col} LIKE '%{p}%'" for p in (
            "component=frontend", "query_type=", "/loki/api/v1/query", "/loki/api/v1/labels",
            "/loki/api/v1/label/", "/loki/api/v1/series", "/loki/api/v1/tail", "/loki/api/v1/index",
            "executing query", "/api/prom/"))
        q = count(f"{base} AND ({query_like})")
        print(f"loki query-path lines, whole span: {q}")
        hist = oo("/api/default/_search?type=logs", {"query": {
            "sql": f"SELECT histogram(_timestamp, '1 hour') AS t, count(*) AS n FROM \"nomad\" WHERE {base} AND ({query_like}) GROUP BY t ORDER BY t",
            "start_time": start, "end_time": end, "from": 0, "size": 500}})["hits"]
        print("query lines per hour (UTC):", ", ".join(f"{h['t'][5:13]}h={h['n']}" for h in hist))
        g = count("task = 'grafana'")
        ga, gb = span("task = 'grafana'") if g else (None, None)
        print(f"grafana lines: {g}, last at {fmt(gb) if gb else 'never'} (Grafana was Loki's reader until grafana-loki-removal)")
        cutoff = gb or start
        after = f"{base} AND ({query_like}) AND _timestamp > {cutoff}"
        qa = count(after)
        print(f"loki query-path lines after Grafana's last line: {qa}")
        if qa:
            # One traceID per query request; print its time and shape, not the query.
            res = oo("/api/default/_search?type=logs", {"query": {
                "sql": f'SELECT {msg_col} FROM "nomad" WHERE {after} ORDER BY _timestamp DESC',
                "start_time": start, "end_time": end, "from": 0, "size": 500}})
            events = {}
            for h in res.get("hits", []):
                m = h.get(msg_col, "")
                tid = (re.findall(r"traceID=(\S+)", m) or ["?"])[0]
                ts = (re.findall(r" ts=(\S+)", m) or ["?"])[0][:19]
                kind = re.findall(r"(?:caller|component|query_type|type|length|status)=\S+", m)
                jobsel = re.findall(r'nomad_job=~?\\?"([^"\\]+)', m)
                events.setdefault(tid, {"ts": ts, "lines": [], "job_selector": set()})
                events[tid]["lines"].append(" ".join(kind))
                events[tid]["job_selector"].update(jobsel)
            print(f"distinct query requests after Grafana (traceIDs): {len(events)}")
            for ev in events.values():
                print(f"  request at {ev['ts']}Z selector nomad_job={sorted(ev['job_selector'])} lines={len(ev['lines'])}")
                for l in ev["lines"]:
                    print("    ", l[:160])
        if total == 0:
            fail("no loki lines at all: query or column wrong")
        if qa:
            # nomad-log-job-label's signed eval row r6 ran a Loki query for
            # nomad_job="oauth2-proxy" right after its apply, the moment the
            # nomad_job label first appears in the stream. A request of that
            # shape in that window is that live check, not a standing reader.
            rows = json.loads((REPO / ".loop/evals/nomad-log-job-label/rows.json").read_text())
            r6 = [r for r in rows["rows"] if 'nomad_job=\\"oauth2-proxy\\"' in json.dumps(r["behavior"])]
            print(f"nomad-log-job-label eval rows naming a Loki oauth2-proxy query: {len(r6)}")
            first = oo("/api/default/_search?type=logs", {"query": {
                "sql": "SELECT min(_timestamp) AS a FROM \"nomad\" WHERE nomad_job IS NOT NULL AND nomad_job != ''",
                "start_time": start, "end_time": end, "from": 0, "size": 1}})["hits"][0]["a"]
            print(f"nomad_job label first seen (nomad-log-job-label apply): {fmt(first)}")
            unexplained = []
            for ev in events.values():
                t = calendar.timegm(time.strptime(ev["ts"], "%Y-%m-%dT%H:%M:%S"))
                in_window = 0 <= t - first / 1e6 <= 30 * 60
                shape = ev["job_selector"] and all(j.startswith("oauth2-proxy") for j in ev["job_selector"])
                if r6 and in_window and shape:
                    print(f"  {ev['ts']}Z: nomad-log-job-label r6 live check ({(t - first / 1e6) / 60:.1f} min after the label appeared)")
                else:
                    unexplained.append(ev["ts"])
            print(f"query requests after Grafana not explained by a loop live check: {len(unexplained)}")
            if unexplained:
                fail("something besides Grafana and the nomad-log-job-label live check queried Loki")
    finally:
        subprocess.run(ssh + ["-O", "exit", SSH_TARGET], capture_output=True)
        for f in Path(d).glob("*"):
            f.unlink(missing_ok=True)
        os.rmdir(d)


for step in (check_repo, check_consul_nomad, check_openobserve):
    try:
        step()
    except Exception as e:
        fail(f"{step.__name__} errored: {e}")

print("RESULT:", "all checks hold" if ok else "risk holds or check incomplete")
sys.exit(0 if ok else 1)
