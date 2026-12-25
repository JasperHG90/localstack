"""openobserve-log-dashboards R2, local docker only, invented data.

Seeds nomad and journal through Alloy's real sources (seed.py, as R1), then
runs each planned panel shape through OpenObserve Enterprise v1.2.0's
_search?type=logs and compares the answer with what was written:
(a) case-insensitive word-boundary regex on body, (b) histogram count by task
and by host, (c) GROUP BY unit, host top 20, (d) newest 100 for task LIKE
'bifrost%', (e) one query over nomad and journal, (f) a stat over a fixed
last-5-minutes window narrower than the query range. Then pushes one v8
dashboard with stream_type logs panels and runs its panel queries.
Where a shape has several candidate forms, each is tried and reported (for
(a): re_match, regexp_like and the ~* operator; for (f): three ways to write
now() minus 5 minutes against the Int64 _timestamp).
Exit 0 iff every shape has a form that returns the right answer and the
dashboard saves and its queries run.
"""

import json
import os
import sys
import tempfile
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logviews as lv  # noqa: E402
import seed  # noqa: E402
from common import ROOT, call  # noqa: E402

PREFIX, PORT, APORT = "spklv2", 15620, 15621
RX = r"(?i)\b(error|exception|traceback|panic|fatal)\b"
RX_FORMS = [
    f"re_match(body, '{RX}')",
    f"regexp_like(body, '{RX}')",
    r"body ~* '\b(error|exception|traceback|panic|fatal)\b'",
]
shapes = {}


def record(shape, form, ok, detail):
    shapes.setdefault(shape, []).append((form, ok))
    print(f"[{'ok' if ok else 'FAIL'}] ({shape}) {form}\n      {str(detail)[:400]}", flush=True)


def q(base, sql, start_us, end_us, **kw):
    s, j = lv.search(base, sql, start_us, end_us, **kw)
    if s != 200:
        return None, f"HTTP {s}: {json.dumps(j)[:300]}"
    return j.get("hits", []), None


def main():
    work = tempfile.mkdtemp(prefix="lv2-", dir="/tmp/claude-1000/spike-logviews")
    start_us = int((time.time() - 3 * 3600) * 1e6)
    base, net, o2, token = lv.start_o2(PREFIX, PORT)
    dash_ok = False
    try:
        w = seed.seed(base, net, o2, token, PREFIX, work, APORT)
        n, j = seed.wait_seeded(base, w, start_us)
        print(f"seeded: nomad {n}/{len(w['nomad'])}, journal {j}/{len(w['journal'])}\n", flush=True)
        end_us = int(time.time() * 1e6) + 60 * 10**6

        # (a) regex error match
        exp_n = sum(1 for r in w["nomad"] if seed.ERR_RE.search(r["body"]))
        exp_j = sum(1 for r in w["journal"] if seed.ERR_RE.search(r["body"]))
        print(f"expected error lines: nomad {exp_n}/{len(w['nomad'])}, journal {exp_j}/{len(w['journal'])}")
        for cond in RX_FORMS:
            for stream, exp in (("nomad", exp_n), ("journal", exp_j)):
                sql = f'SELECT count(*) AS n FROM "{stream}" WHERE {cond}'
                h, err = q(base, sql, start_us, end_us)
                got = h[0]["n"] if h else err
                record("a", f"{stream}: {sql}", got == exp, f"got {got}, expected {exp}")
            h, err = q(base, f'SELECT body FROM "nomad" WHERE {cond}', start_us, end_us)
            print("      matched message kinds:", sorted({x["body"].split(" #")[0] for x in (h or [])}))
        sql = f'SELECT task AS b, count(*) AS n FROM "nomad" WHERE {RX_FORMS[1]} GROUP BY b ORDER BY n DESC'
        h, err = q(base, sql, start_us, end_us)
        exp = Counter(r["task"] for r in w["nomad"] if seed.ERR_RE.search(r["body"]))
        record("a", f"errors per task: {sql}", h is not None and {x["b"]: x["n"] for x in h} == dict(exp),
               err or h)

        # (b) histogram by task and by host
        for interval in ("'1 minute'", None):
            hist = f"histogram(_timestamp, {interval})" if interval else "histogram(_timestamp)"
            for stream, col in (("nomad", "task"), ("nomad", "host"), ("journal", "host")):
                sql = (f"SELECT {hist} AS x_axis_1, {col} AS breakdown_1, count(*) AS y_axis_1 FROM \"{stream}\" "
                       f"GROUP BY x_axis_1, breakdown_1 ORDER BY x_axis_1")
                h, err = q(base, sql, start_us, end_us)
                if h is None:
                    record("b", sql, False, err)
                    continue
                per = Counter()
                for x in h:
                    per[x["breakdown_1"]] += x["y_axis_1"]
                exp = Counter(r[col] for r in w[stream])
                buckets = sorted({x["x_axis_1"] for x in h})
                record("b", sql, dict(per) == dict(exp),
                       f"{len(h)} rows, {len(buckets)} buckets ({buckets[:2]}...), sums {dict(per)} vs {dict(exp)}")

        # (c) top-20 group by
        sql = 'SELECT unit, host, count(*) AS n FROM "journal" GROUP BY unit, host ORDER BY n DESC LIMIT 20'
        h, err = q(base, sql, start_us, end_us)
        exp = Counter((r["unit"], r["host"]) for r in w["journal"])
        got = {(x.get("unit"), x["host"]): x["n"] for x in (h or [])}
        ordered = h is not None and all(h[i]["n"] >= h[i + 1]["n"] for i in range(len(h) - 1))
        record("c", sql, got == dict(exp) and ordered and len(h) <= 20, err or f"{len(h)} rows: {h[:4]}")
        sql = 'SELECT body, count(*) AS n FROM "nomad" GROUP BY body ORDER BY n DESC LIMIT 20'
        h, err = q(base, sql, start_us, end_us)
        record("c", f"LIMIT caps rows: {sql}", h is not None and len(h) == 20, err or f"{len(h)} rows")

        # (d) newest 100 with LIKE
        sql = ('SELECT _timestamp, host, task, body FROM "nomad" WHERE task LIKE \'bifrost%\' '
               'ORDER BY _timestamp DESC LIMIT 100')
        h, err = q(base, sql, start_us, end_us)
        ok = (h is not None and len(h) == 100 and all(x["task"].startswith("bifrost") for x in h)
              and all(h[i]["_timestamp"] >= h[i + 1]["_timestamp"] for i in range(len(h) - 1)))
        record("d", sql, ok, err or f"{len(h)} rows, tasks {Counter(x['task'] for x in h)}")
        h2, err = q(base, sql, start_us, end_us, size=100)
        record("d", "same with size=100 (dashboard default)", h2 is not None and len(h2) == 100,
               err or f"{len(h2)} rows")

        # (e) one query over both streams
        exp = sum(1 for r in w["nomad"] if r["task"] == "api") + sum(1 for r in w["journal"] if (r["unit"] or "").startswith("vault"))
        forms = [
            ("UNION ALL", "SELECT _timestamp, host, task AS source, body FROM \"nomad\" WHERE task LIKE 'api%' "
                          "UNION ALL SELECT _timestamp, host, unit AS source, body FROM \"journal\" WHERE unit LIKE 'vault%' "
                          "ORDER BY _timestamp DESC LIMIT 1000"),
            ("UNION ALL in subquery", "SELECT * FROM (SELECT _timestamp, host, task AS source, body FROM \"nomad\" WHERE task LIKE 'api%' "
                                      "UNION ALL SELECT _timestamp, host, unit AS source, body FROM \"journal\" WHERE unit LIKE 'vault%') "
                                      "ORDER BY _timestamp DESC LIMIT 1000"),
            ("UNION ALL with literal stream column", "SELECT _timestamp, 'nomad' AS src, host, task AS source, body FROM \"nomad\" WHERE task LIKE 'api%' "
                                                    "UNION ALL SELECT _timestamp, 'journal' AS src, host, unit AS source, body FROM \"journal\" "
                                                    "WHERE unit LIKE 'vault%' ORDER BY _timestamp DESC LIMIT 1000"),
        ]
        for name, sql in forms:
            h, err = q(base, sql, start_us, end_us)
            sorted_ok = h is not None and all(h[i]["_timestamp"] >= h[i + 1]["_timestamp"] for i in range(len(h) - 1))
            srcs = Counter(x.get("source") for x in (h or []))
            record("e", f"{name}: {sql}", h is not None and len(h) == exp and sorted_ok,
                   err or f"{len(h)} rows (expected {exp}), sorted {sorted_ok}, sources {dict(srcs)}, first {h[:1]}")

        # (f) stat over last 5 minutes inside a 3h range
        forms = [
            "_timestamp >= now() - interval '5 minutes'",
            "to_timestamp_micros(_timestamp) >= now() - interval '5 minutes'",
            "_timestamp >= (CAST(to_unixtime(now()) AS BIGINT) - 300) * 1000000",
        ]
        for cond in forms:
            sql = f'SELECT count(*) AS n FROM "journal" WHERE {cond}'
            t0 = time.time()
            h, err = q(base, sql, start_us, end_us)
            t1 = time.time()
            lo = sum(1 for r in w["journal"] if r["ts"] >= t1 - 300)
            hi = sum(1 for r in w["journal"] if r["ts"] >= t0 - 300)
            got = h[0]["n"] if h else err
            record("f", sql, h is not None and lo <= got <= hi,
                   f"got {got}, expected {lo}..{hi} (3h query range holds {len(w['journal'])})")

        dash_ok = dashboard(base, start_us, end_us)
    finally:
        lv.cleanup(PREFIX)
        lv.rm_tree(work)
    print("\nshapes:")
    ok = dash_ok
    for k in "abcdef":
        good = [f for f, o in shapes.get(k, []) if o]
        bad = [f for f, o in shapes.get(k, []) if not o]
        ok &= bool(good)
        print(f"  ({k}) working forms {len(good)}, failing forms {len(bad)}")
        for f in bad:
            print(f"      failing: {f[:200]}")
    print("dashboard saved and queries ran:", dash_ok)
    sys.exit(0 if ok else 1)


def panel(pid, ptype, title, sql, x, y, br, layout):
    def f(alias, label):
        return {"label": label, "alias": alias, "column": alias, "color": None, "isDerived": False}
    return {
        "id": pid, "type": ptype, "title": title, "description": "",
        "config": {"show_legends": True, "legends_position": None, "unit": "default", "decimals": 0,
                   "connect_nulls": False},
        "queryType": "sql",
        "queries": [{"query": sql, "vrlFunctionQuery": "", "customQuery": True,
                     "fields": {"stream": "nomad", "stream_type": "logs",
                                "x": [f(a, a) for a in x], "y": [f(a, a) for a in y], "z": [],
                                "breakdown": [f(a, a) for a in br],
                                "filter": {"filterType": "group", "logicalOperator": "AND", "conditions": []}},
                     "config": {"promql_legend": "", "layer_type": "scatter", "weight_fixed": 1, "limit": 0,
                                "min": 0, "max": 100, "time_shift": []},
                     "joins": []}],
        "layout": layout, "htmlContent": "", "markdownContent": "", "customChartContent": ""}


def dashboard(base, start_us, end_us):
    print("\n--- v8 dashboard with stream_type logs panels", flush=True)
    panels = [
        panel("Panel_by_task", "line", "Log lines by task",
              'SELECT histogram(_timestamp) AS "x_axis_1", task AS "breakdown_1", count(*) AS "y_axis_1" '
              'FROM "nomad" GROUP BY x_axis_1, breakdown_1 ORDER BY x_axis_1',
              ["x_axis_1"], ["y_axis_1"], ["breakdown_1"], {"x": 0, "y": 0, "w": 96, "h": 16, "i": 1}),
        panel("Panel_errors", "metric", "Error lines",
              f'SELECT count(*) AS "y_axis_1" FROM "nomad" WHERE {RX_FORMS[1]}',
              [], ["y_axis_1"], [], {"x": 96, "y": 0, "w": 48, "h": 16, "i": 2}),
        panel("Panel_bifrost", "table", "Bifrost logs",
              "SELECT _timestamp AS \"x_axis_1\", host AS \"x_axis_2\", task AS \"x_axis_3\", body AS \"x_axis_4\" "
              "FROM \"nomad\" WHERE task LIKE 'bifrost%' ORDER BY x_axis_1 DESC LIMIT 100",
              ["x_axis_1", "x_axis_2", "x_axis_3", "x_axis_4"], [], [], {"x": 0, "y": 16, "w": 192, "h": 16, "i": 3}),
    ]
    want = {"version": 8, "dashboardId": "", "title": "Spike logs", "description": "spike", "role": "",
            "owner": "", "created": "2026-12-10T00:00:00Z",
            "tabs": [{"tabId": "default", "name": "Default", "panels": panels}],
            "variables": {"list": [], "showDynamicFilters": False},
            "defaultDatetimeDuration": {"type": "relative", "relativeTimePeriod": "3h", "startTime": None, "endTime": None}}
    s, b = call(base, "POST", "/api/default/dashboards?folder=default", ROOT, want)
    print("POST", s, b[:200])
    if s != 200:
        return False
    j = json.loads(b)
    did = j.get("v8", j).get("dashboardId") or j.get("dashboardId")
    s, b = call(base, "GET", f"/api/default/dashboards/{did}?folder=default", ROOT)
    got = json.loads(b) if s == 200 else {}
    got = got.get("v8", got)
    gp = [p for t in got.get("tabs", []) for p in t["panels"]]
    same = [p["queries"][0]["query"] for p in gp] == [p["queries"][0]["query"] for p in panels]
    types = {p["queries"][0]["fields"]["stream_type"] for p in gp}
    print(f"GET {s}: version {got.get('version')}, {len(gp)} panels, SQL identical {same}, stream_type {types}")
    ok = s == 200 and got.get("version") == 8 and len(gp) == 3 and same and types == {"logs"}
    for p in gp:
        sql = p["queries"][0]["query"]
        s, b = call(base, "POST", "/api/default/_search?type=logs&search_type=dashboards", ROOT,
                    {"query": {"sql": sql, "start_time": start_us, "end_time": end_us, "from": 0, "size": -1}})
        rows = len(json.loads(b).get("hits", [])) if s == 200 else b[:200]
        print(f"  panel {p['id']}: HTTP {s}, rows {rows}")
        ok &= s == 200 and isinstance(rows, int) and rows > 0
    return ok


if __name__ == "__main__":
    main()
