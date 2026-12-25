import sys, time, json
sys.path.insert(0, "/tmp/claude-1000/r6")
from o2 import call, tunnel
t = tunnel()
try:
    now = int(time.time() * 1e6)
    def q(sql, hours):
        s, b = call("POST", "/api/default/_search?type=traces",
                    {"query": {"sql": sql, "start_time": now - hours * 3600 * 10**6, "end_time": now, "from": 0, "size": 200}})
        return s, (b.get("hits") if isinstance(b, dict) else b)
    for h in (24, 168):
        print(h, "h total spans:", q('SELECT count(*) AS n FROM "default"', h))
        print(h, "h ov_postgres spans:", q("SELECT count(*) AS n FROM \"default\" WHERE operation_name LIKE 'ov_postgres.%'", h))
    s, hits = q("SELECT service_name, count(*) AS n FROM \"default\" GROUP BY service_name ORDER BY n DESC", 24)
    print("24h by service:", s, hits)
    s, hits = q("SELECT operation_name, span_kind, count(*) AS n FROM \"default\" WHERE operation_name LIKE 'ov_postgres.%' GROUP BY operation_name, span_kind ORDER BY n DESC", 24)
    print("24h ov_postgres ops (name only):", s, [(h.get("operation_name"), h.get("span_kind"), h.get("n")) for h in hits] if isinstance(hits, list) else hits)
    s, hits = q("SELECT histogram(_timestamp, '1 hour') AS t, count(*) AS n FROM \"default\" WHERE operation_name LIKE 'ov_postgres.%' GROUP BY t ORDER BY n DESC", 24)
    print("24h ov_postgres peak hours:", s, hits[:3] if isinstance(hits, list) else hits)
    s, hits = q("SELECT histogram(_timestamp, '1 hour') AS t, count(*) AS n FROM \"default\" GROUP BY t ORDER BY n DESC", 24)
    print("24h all-span peak hours:", s, hits[:3] if isinstance(hits, list) else hits)
finally:
    t.terminate()
