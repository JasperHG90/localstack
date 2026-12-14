"""Print aggregate numbers from run.py output: no text, no span ids.

For each question: how many calls scored at or over its threshold, and the
50th, 95th percentile and highest probability. For probes, also the recall
of each expected question and the false hits on the negatives (probes that
expect nothing). A hit on a probe that targets another question counts in
neither column, only in >=thr. Latency and prompt tokens close the report.

Usage: python summarize.py questions.json SCORES [--probes]
"""

import json
import statistics
import sys


def pct(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(p * len(ordered)))]


def main() -> None:
    spec = json.load(open(sys.argv[1]))
    rows = [json.loads(line) for line in open(sys.argv[2]) if line.strip()]
    rows = [r for r in rows if "scores" in r]
    probes = "--probes" in sys.argv
    print(f"{len(rows)} scored calls")
    print(f"{'question':24} {'n':>4} {'>=thr':>6} {'p50':>6} {'p95':>6} {'max':>6}" + ("  recall  false-hits" if probes else ""))
    for q in spec["questions"]:
        name, thr = q["name"], q["threshold"]
        scored = [r for r in rows if name in r["scores"]]
        vals = [r["scores"][name] for r in scored]
        if not vals:
            continue
        hits = sum(v >= thr for v in vals)
        line = f"{name:24} {len(vals):>4} {hits:>6} {pct(vals, .5):>6.2f} {pct(vals, .95):>6.2f} {max(vals):>6.2f}"
        if probes:
            pos = [r for r in scored if name in r["expect"]]
            neg = [r for r in scored if not r["expect"]]
            caught = sum(r["scores"][name] >= thr for r in pos)
            false = sum(r["scores"][name] >= thr for r in neg)
            line += f"  {caught}/{len(pos):<5} {false}/{len(neg)}"
        print(line)
    lat = [r["latency_s"] for r in rows]
    tok = [r["prompt_tokens"] for r in rows if r.get("prompt_tokens")]
    print(f"latency s: p50 {statistics.median(lat):.2f}, p95 {pct(lat, .95):.2f}, max {max(lat):.2f}")
    print(f"prompt tokens: p50 {statistics.median(tok):.0f}, p95 {pct(tok, .95):.0f}, max {max(tok)}")
    flagged = sum(any(r["scores"].get(q["name"], 0) >= q["threshold"] for q in spec["questions"] if q["action"] == "block") for r in rows)
    print(f"calls a block question would stop: {flagged}/{len(rows)}")


if __name__ == "__main__":
    main()
