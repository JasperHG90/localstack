"""openobserve-log-trace-links R1, local docker only, invented data.

Does OpenObserve Enterprise v1.2.0's log view link a nomad row's trace_id
column to its trace? There is no browser here, so the spike reads the rule
from the UI bundle the server itself serves (useViewTraceAction chunk: when
the log detail's "View Trace" button shows, and the route it opens), then
evaluates that rule against the server's real config, org settings and a real
log row, and runs the trace lookup the route asks for.
Two fresh instances: default env, then O2_SERVICE_STREAMS_ENABLED=false.
Each gets one trace (2 spans, OTLP JSON, default traces stream) and a nomad
log row whose trace_id column holds the same id.
Exit 0 iff on some instance the button rule is true for that row with the
column named trace_id, and the route's lookup finds the trace's spans.
"""

import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logviews as lv  # noqa: E402
from common import ROOT, call  # noqa: E402

PREFIX, PORT = "spktl1", 15640
RULE_PARTS = [
    "service_streams_enabled!==!1",
    'includes("traces")',
    "organizationSettings?.trace_id_field_name]",
    'name:"traceDetails"',
    "trace_id:s[c.trace_id_field_name]",
    "from:i-9e8,to:i+9e8",
]


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def bundle_rule(base):
    idx = get(base, "/web/")
    main = re.search(r'src="\./(assets/index-[\w-]+\.js)"', idx).group(1)
    js = get(base, "/web/" + main)
    chunk = re.search(r'"\./(useViewTraceAction\.[\w-]+\.js)"', js).group(1)
    src = get(base, "/web/assets/" + chunk)
    i = src.index("setViewTraceBtn:")
    print(f"served chunk {chunk}: setViewTraceBtn rule:\n    {src[i:i + 330]}")
    j = src.index('name:"traceDetails"')
    print(f"    route: {src[j - 40:j + 260]}")
    missing = [p for p in RULE_PARTS if p not in src]
    print("    rule parts missing from the bundle:", missing or "none")
    return not missing


def seed(base, trace_id):
    now_ns = time.time_ns()
    spans = [{"traceId": trace_id, "spanId": sid, "name": name, "kind": 2,
              "startTimeUnixNano": str(now_ns - 5_000_000 + k), "endTimeUnixNano": str(now_ns + k),
              "attributes": [], "status": {}} for k, (sid, name) in
             enumerate((("1111111111111111", "GET /api"), ("2222222222222222", "db.query")))]
    spans[1]["parentSpanId"] = "1111111111111111"
    body = {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "demo-web"}}]},
                               "scopeSpans": [{"scope": {"name": "spike"}, "spans": spans}]}]}
    s, b = call(base, "POST", "/api/default/v1/traces", ROOT, body)
    print("OTLP traces:", s, b[:120])
    line = json.dumps({"level": "info", "msg": "handled", "trace_id": trace_id})
    s, b = call(base, "POST", "/api/default/nomad/_json", ROOT,
                [{"body": line, "task": "web", "host": "node1", "trace_id": trace_id}])
    print("nomad _json:", s, b[:120])


def instance(label, env, trace_id):
    print(f"\n=== {label}: env {env or 'default'}")
    lv.cleanup(PREFIX)
    base, _, _, _ = lv.start_o2(PREFIX, PORT, env)
    rule_ok = bundle_rule(base)
    _, b = call(base, "GET", "/api/default/config", ROOT)
    cfg = json.loads(b)
    _, b = call(base, "GET", "/api/default/settings", ROOT)
    org = json.loads(b)["data"]
    field = org.get("trace_id_field_name")
    print(f"config service_streams_enabled={cfg.get('service_streams_enabled')!r}, "
          f"features.traces={cfg.get('features', {}).get('traces')!r}; org trace_id_field_name={field!r}, "
          f"span_id_field_name={org.get('span_id_field_name')!r}")
    seed(base, trace_id)
    start_us, end_us = int((time.time() - 3600) * 1e6), int((time.time() + 600) * 1e6)
    lv.wait_count(base, "nomad", 1, start_us, timeout=60)
    _, j = lv.search(base, 'SELECT * FROM "nomad"', start_us, end_us)
    row = (j.get("hits") or [{}])[0]
    print("nomad row:", row)
    # The bundle's rule, as served: !hidden && !(service_streams_enabled !== false) && row[trace_id_field_name]
    shown = bool((cfg.get("service_streams_enabled") is False) and row.get(field))
    print(f"View Trace button shown for this row: {shown}")
    _, b = call(base, "GET", "/api/default/streams?type=traces", ROOT)
    tstreams = [s["name"] for s in json.loads(b).get("list", [])]
    print("traces streams (the button's stream picker, first is used):", tstreams)
    found = 0
    if row:
        ts = row["_timestamp"]
        for _ in range(20):
            s, tj = lv.search(base, f"SELECT trace_id, span_id, operation_name FROM \"{tstreams[0] if tstreams else 'default'}\" "
                                    f"WHERE trace_id = '{row.get(field)}'", ts - 900_000_000, ts + 900_000_000,
                              stream_type="traces")
            found = len(tj.get("hits", []))
            if found >= 2:
                break
            time.sleep(3)
        print(f"route lookup (stream {tstreams[:1]}, trace_id from the row, +-15 min): {found} spans", tj.get("hits"))
        s, b = call(base, "GET", f"/api/default/{tstreams[0] if tstreams else 'default'}/traces/latest?"
                                 f"filter=trace_id%3D%27{row.get(field)}%27&start_time={ts - 900_000_000}"
                                 f"&end_time={ts + 900_000_000}&from=0&size=10", ROOT)
        print("traces/latest by trace_id:", s, b[:300])
    lv.cleanup(PREFIX)
    return rule_ok and shown and field == "trace_id" and found >= 2


def main():
    trace_id = os.urandom(16).hex()
    results = {}
    try:
        results["default env"] = instance("default env", None, trace_id)
        results["O2_SERVICE_STREAMS_ENABLED=false"] = instance("service streams off",
                                                               {"O2_SERVICE_STREAMS_ENABLED": "false"}, trace_id)
    finally:
        lv.cleanup(PREFIX)
    print("\nlink works:", results)
    sys.exit(0 if any(results.values()) else 1)


if __name__ == "__main__":
    main()
