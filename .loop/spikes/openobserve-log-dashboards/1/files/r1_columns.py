"""openobserve-log-dashboards R1, local docker only, invented data.

Two Alloy v1.19.2 containers run alloy.hcl's real loki.source.journal (with
the loki.relabel "journal" rules) and the nomad_alloc loki.source.file (with
its discovery.relabel rules), each into otelcol.receiver.loki -> batch ->
otlphttp with stream-name nomad / journal, into OpenObserve Enterprise v1.2.0.
Prints each stream's columns and how many rows leave each planned column empty.
Exit 0 iff nomad has host, task, alloc_id, stream, body and journal has host,
unit, nodename, level, body.
"""

import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logviews as lv  # noqa: E402
import seed  # noqa: E402

PREFIX, PORT, APORT = "spklv1", 15610, 15611
WANT = {"nomad": ["host", "task", "alloc_id", "stream", "body"],
        "journal": ["host", "unit", "nodename", "level", "body"]}


def main():
    work = tempfile.mkdtemp(prefix="lv1-", dir="/tmp/claude-1000/spike-logviews")
    start_us = int((time.time() - 3 * 3600) * 1e6)
    base, net, o2, token = lv.start_o2(PREFIX, PORT)
    ok = True
    try:
        written = seed.seed(base, net, o2, token, PREFIX, work, APORT)
        n, j = seed.wait_seeded(base, written, start_us)
        print(f"rows: nomad {n}/{len(written['nomad'])}, journal {j}/{len(written['journal'])}")
        ok &= n == len(written["nomad"]) and j == len(written["journal"])
        end_us = int(time.time() * 1e6) + 600 * 10**6
        for stream, want in WANT.items():
            cols = lv.schema(base, stream)
            print(f"\n{stream} columns ({len(cols)}): {cols}")
            missing = [c for c in want if c not in cols]
            print(f"  planned columns missing: {missing or 'none'}")
            ok &= not missing
            for c in want:
                if c in cols:
                    _, r = lv.search(base, f'SELECT count(*) AS n FROM "{stream}" WHERE "{c}" IS NULL OR "{c}" = \'\'',
                                     start_us, end_us)
                    _, d = lv.search(base, f'SELECT "{c}" AS v, count(*) AS n FROM "{stream}" GROUP BY v ORDER BY n DESC',
                                     start_us, end_us)
                    vals = [(h.get("v"), h["n"]) for h in d.get("hits", [])][:8]
                    print(f"  {c}: empty in {r.get('hits', [{}])[0].get('n')} rows; top values {vals if c != 'body' else '(bodies)'}")
            _, s = lv.search(base, f'SELECT * FROM "{stream}" ORDER BY _timestamp DESC', start_us, end_us, size=1)
            print("  newest row:", s.get("hits", [None])[0])
        # Journal timestamps must be journald's, not read time.
        _, s = lv.search(base, 'SELECT min(_timestamp) AS lo, max(_timestamp) AS hi FROM "journal"', start_us, end_us)
        h = s["hits"][0]
        span = (h["hi"] - h["lo"]) / 1e6
        print(f"\njournal _timestamp span {span:.0f}s (written span ~1150s)")
        no_prio = sum(1 for w in written["journal"] if not w["has_priority"])
        no_unit = sum(1 for w in written["journal"] if not w["unit"])
        print(f"written journal entries without PRIORITY: {no_prio}, without _SYSTEMD_UNIT: {no_unit}")
    finally:
        lv.cleanup(PREFIX)
        lv.rm_tree(work)
    print("\nRESULT:", "planned columns present" if ok else "planned columns differ")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
