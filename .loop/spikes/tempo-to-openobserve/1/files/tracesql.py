"""Spike: can OpenObserve v1.2.0 answer the five OpenViking Tempo panels in SQL?

Boots openobserve/openobserve:v1.2.0 in docker, sends synthetic OTLP/HTTP JSON
spans shaped like OpenViking's over the last 2h, then runs one SQL time series
per panel through /_search?type=traces and compares it with the generated
values. Exits 0 only when every panel matches. Removes the container at the end.
"""

import base64
import json
import math
import random
import subprocess
import sys
import time
import urllib.request

IMAGE = "openobserve/openobserve:v1.2.0"
NAME = "spike-o2-tracesql"
PORT = 15391
USER = "root@example.com"
PASS = "Spike-Pass1!"
BASE = f"http://127.0.0.1:{PORT}"
AUTH = "Basic " + base64.b64encode(f"{USER}:{PASS}".encode()).decode()
BUCKET_US = 10 * 60 * 1_000_000
OUTCOMES_FK = ["ran", "skipped_no_terms", "skipped_disabled"]
OUTCOMES_DIV = ["ran", "skipped_small_pool"]
PG_OPS = ["ov_postgres.search_by_vector", "ov_postgres.upsert"]


def http(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Authorization", AUTH)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def boot():
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    subprocess.run(
        ["docker", "run", "-d", "--name", NAME, "-p", f"{PORT}:5080",
         "-e", f"ZO_ROOT_USER_EMAIL={USER}", "-e", f"ZO_ROOT_USER_PASSWORD={PASS}",
         "-e", "ZO_DATA_DIR=/data", IMAGE],
        check=True, capture_output=True,
    )
    for _ in range(60):
        try:
            with urllib.request.urlopen(BASE + "/healthz", timeout=2):
                return
        except Exception:
            time.sleep(1)
    raise SystemExit("openobserve did not become healthy")


def attr(k, v):
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    return {"key": k, "value": {"stringValue": v}}


def make_spans(now_us):
    """One trace per minute over the last 2h; returns OTLP spans and the truth."""
    rng = random.Random(42)
    spans, truth = [], []
    for i in range(120):
        start = now_us - (120 - i) * 60_000_000 + 1_000_000
        tid = f"{rng.getrandbits(128):032x}"
        root = f"{rng.getrandbits(64):016x}"
        rows = [
            ("ov_retrieval.fuse_keywords", rng.randint(1, 20) * 1000,
             {"ov_retrieval.outcome": rng.choice(OUTCOMES_FK),
              "ov_retrieval.keyword_hits": rng.randint(0, 30)}),
            ("ov_retrieval.diversify", rng.randint(1, 10) * 1000,
             {"ov_retrieval.outcome": rng.choice(OUTCOMES_DIV)}),
            ("ov_postgres.search_by_vector", rng.randint(1, 200) * 1000,
             {"ov_postgres.rows": rng.randint(0, 50)}),
            ("ov_postgres.upsert", rng.randint(1, 40) * 1000,
             {"ov_postgres.rows": rng.randint(1, 5)}),
        ]
        for j, (name, dur_us, attrs) in enumerate(rows):
            s = start + j * 300_000
            spans.append({
                "traceId": tid, "spanId": f"{rng.getrandbits(64):016x}",
                "parentSpanId": root, "name": name, "kind": 1,
                "startTimeUnixNano": str(s * 1000),
                "endTimeUnixNano": str((s + dur_us) * 1000),
                "attributes": [attr(k, v) for k, v in attrs.items()],
                "status": {},
            })
            truth.append({"name": name, "ts": s, "dur": dur_us, **attrs})
    return spans, truth


def query(sql, start, end):
    st, body = http("POST", "/api/default/_search?type=traces",
                    {"query": {"sql": sql, "start_time": start, "end_time": end,
                               "from": 0, "size": 10000}})
    if st != 200:
        raise RuntimeError(f"{st} {body} for {sql}")
    return body["hits"]


def bucket(ts):
    return ts - ts % BUCKET_US


def p95_exact(vals):
    vals = sorted(vals)
    return vals[max(0, math.ceil(0.95 * len(vals)) - 1)]


def main():
    boot()
    now_us = int(time.time() * 1_000_000)
    spans, truth = make_spans(now_us)
    payload = {"resourceSpans": [{
        "resource": {"attributes": [attr("service.name", "openviking")]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": spans}]}]}
    st, body = http("POST", "/api/default/v1/traces", payload)
    print("ingest:", st, body)
    start, end = now_us - 3 * 3600 * 1_000_000, now_us + 3600 * 1_000_000

    for _ in range(30):
        hits = query('SELECT count(*) AS n FROM "default"', start, end)
        if hits and hits[0]["n"] >= len(spans):
            break
        time.sleep(1)
    print("rows in stream:", hits)

    st, schema = http("GET", "/api/default/streams/default/schema?type=traces")
    fields = {f["name"]: f["type"] for f in schema.get("schema", [])}
    print("schema:", json.dumps(fields, indent=1, sort_keys=True))
    sample = query('SELECT * FROM "default" WHERE operation_name = '
                   "'ov_retrieval.fuse_keywords' LIMIT 1", start, end)
    print("sample row:", json.dumps(sample, indent=1, sort_keys=True))

    print("NOTE: int attributes arrive as", fields.get("ov_postgres_rows"),
          "so avg() needs CAST(... AS DOUBLE); bare avg() is refused:")
    st, err = http("POST", "/api/default/_search?type=traces", {"query": {
        "sql": 'SELECT avg(ov_postgres_rows) FROM "default"',
        "start_time": start, "end_time": end, "from": 0, "size": 10}})
    print("bare avg ->", st, str(err)[:160])

    ok = True
    H = "histogram(_timestamp, '10 minute')"

    def report(title, sql, got, want):
        nonlocal ok
        good = got == want
        ok &= good
        print(f"\n== {title}: {'MATCH' if good else 'MISMATCH'}\nSQL: {sql}")
        print(f"buckets/series: {len(want)}")
        if not good:
            print("got: ", sorted(got.items())[:10])
            print("want:", sorted(want.items())[:10])

    def to_us(t):
        # histogram() returns an ISO string like 2026-12-08T12:10:00
        import datetime as dt
        d = dt.datetime.fromisoformat(str(t).replace("Z", "")).replace(
            tzinfo=dt.timezone.utc)
        return int(d.timestamp() * 1_000_000)

    for title, span in [("Keyword pass outcome", "ov_retrieval.fuse_keywords"),
                        ("Diversity pass outcome", "ov_retrieval.diversify")]:
        sql = (f"SELECT {H} AS t, ov_retrieval_outcome AS outcome, count(*) AS n "
               f"FROM \"default\" WHERE operation_name = '{span}' "
               f"GROUP BY t, outcome ORDER BY t")
        got = {(to_us(r["t"]), r["outcome"]): r["n"] for r in query(sql, start, end)}
        want = {}
        for r in truth:
            if r["name"] == span:
                k = (bucket(r["ts"]), r["ov_retrieval.outcome"])
                want[k] = want.get(k, 0) + 1
        report(title, sql, got, want)

    sql = (f"SELECT {H} AS t, operation_name AS op, "
           f"approx_percentile_cont(duration, 0.95) AS p95 FROM \"default\" "
           f"WHERE operation_name LIKE 'ov_postgres.%' GROUP BY t, op ORDER BY t")
    rows = query(sql, start, end)
    got = {(to_us(r["t"]), r["op"]): r["p95"] for r in rows}
    groups = {}
    for r in truth:
        if r["name"] in PG_OPS:
            groups.setdefault((bucket(r["ts"]), r["name"]), []).append(r["dur"])
    want = {k: p95_exact(v) for k, v in groups.items()}
    # approx percentile interpolates; accept anything between the 2nd largest
    # and the max of a bucket (n is ~10 per bucket, so p95 sits in that range)
    near = {k: sorted(v)[-2] <= got.get(k, -1) <= max(v)
            for k, v in groups.items()}
    print(f"\n== pgvector p95 by operation: "
          f"{'MATCH' if all(near.values()) and got.keys() == want.keys() else 'MISMATCH'}"
          f"\nSQL: {sql}\nseries: {len(want)}; sample got/exact: "
          f"{[(k, got.get(k), want[k]) for k in sorted(want)[:4]]}")
    ok &= all(near.values()) and got.keys() == want.keys()

    for title, span, col, key in [
            ("Keyword hits avg", "ov_retrieval.fuse_keywords",
             "ov_retrieval_keyword_hits", "ov_retrieval.keyword_hits"),
            ("Rows per pgvector search avg", "ov_postgres.search_by_vector",
             "ov_postgres_rows", "ov_postgres.rows")]:
        sql = (f"SELECT {H} AS t, avg(CAST({col} AS DOUBLE)) AS a FROM \"default\" "
               f"WHERE operation_name = '{span}' GROUP BY t ORDER BY t")
        got = {to_us(r["t"]): round(r["a"], 6) for r in query(sql, start, end)}
        groups = {}
        for r in truth:
            if r["name"] == span:
                groups.setdefault(bucket(r["ts"]), []).append(r[key])
        want = {k: round(sum(v) / len(v), 6) for k, v in groups.items()}
        report(title, sql, got, want)

    print("\nRESULT:", "all five panels answered" if ok else "some panel failed")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        code = main()
    finally:
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    sys.exit(code)
