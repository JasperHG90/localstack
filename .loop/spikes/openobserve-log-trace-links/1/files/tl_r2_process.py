"""openobserve-log-trace-links R2, local docker only, invented data.

Alloy v1.19.2 runs alloy.hcl's nomad_alloc file source (cut verbatim from the
worktree's alloy.hcl) with forward_to fanned out to:
  - loki.write "default" pointed at a fake Loki (fake_loki.py) that decodes
    every push, so its labels can be checked;
  - loki.process "nomad_trace_id" (stage.json extracting trace_id, then
    stage.labels) -> otelcol.receiver.loki "nomad" -> OpenObserve stream nomad;
  - a control: otelcol.receiver.loki "nomadraw" with no loki.process, to show
    whether OpenObserve lifts trace_id out of a JSON body by itself.
Exit 0 iff the JSON line with a 32-hex trace_id lands in nomad with a
top-level trace_id column equal to it, the non-JSON line, the JSON line
without trace_id and one with trace_id nested under another key land with
body unchanged and no trace_id, and the fake Loki gets all lines with no
trace_id label. A JSON line with "trace_id":"" is reported, not judged.
"""

import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logviews as lv  # noqa: E402
from common import sh  # noqa: E402

PREFIX, PORT, APORT = "spktl2", 15630, 15631
HERE = os.path.dirname(os.path.abspath(__file__))
TRACE = os.urandom(16).hex()
LINES = {
    "json_trace": json.dumps({"level": "info", "msg": "handled request", "trace_id": TRACE}),
    "plain": "GET /healthz 200 3ms plain text line",
    "json_no_trace": json.dumps({"level": "warn", "msg": "no trace here"}),
    "json_empty_trace": json.dumps({"level": "info", "msg": "empty trace", "trace_id": ""}),
    "json_nested_trace": json.dumps({"level": "info", "msg": "nested", "ctx": {"trace_id": "ab" * 16}}),
}

PROCESS = r"""
loki.write "default" {
  endpoint {
    url = "http://FAKELOKI:3100/loki/api/v1/push"
  }
}

loki.process "nomad_trace_id" {
  forward_to = [otelcol.receiver.loki.nomad.receiver]

  stage.json {
    expressions = { trace_id = "" }
  }

  stage.labels {
    values = { trace_id = "" }
  }
}
"""


def config(o2, fake):
    text = open("deployments/infrastructure/services/alloy.hcl").read()
    start = text.index("// ---- Nomad task logs ----")
    end = text.index("// ---- OTLP traces ----")
    body = "\n".join(l[8:] if l.startswith("        ") else l for l in text[start:end].splitlines())
    old = "forward_to = [loki.write.default.receiver]"
    assert body.count(old) == 1
    body = body.replace(old, "forward_to = [loki.write.default.receiver, loki.process.nomad_trace_id.receiver, "
                             "otelcol.receiver.loki.nomadraw.receiver]")
    body = body.replace('{{ env "node.unique.name" }}', "node1")
    return body + PROCESS.replace("FAKELOKI", fake) + lv.legs(o2, "nomad", "nomadraw")


def main():
    work = tempfile.mkdtemp(prefix="tl2-", dir=HERE)
    start_us = int((time.time() - 3600) * 1e6)
    base, net, o2, token = lv.start_o2(PREFIX, PORT)
    ok = True
    try:
        out = os.path.join(work, "loki")
        os.makedirs(out)
        os.chmod(out, 0o777)
        fake = f"{PREFIX}-fakeloki"
        sh("docker", "run", "-d", "--name", fake, "--network", net, "-v", f"{HERE}/fake_loki.py:/s/fake_loki.py:ro",
           "-v", f"{out}:/out", "python:3.12-alpine", "python", "-I", "/s/fake_loki.py")
        alloc = "0badf00d-0000-4000-8000-000000000001"
        d = os.path.join(work, "nomad", alloc, "alloc", "logs")
        os.makedirs(d)
        with open(os.path.join(d, "web.stdout.0"), "w") as f:
            f.write("\n".join(LINES.values()) + "\n")
        cfg = config(o2, fake)
        print(cfg[cfg.index('loki.source.file'):cfg.index('otelcol.auth.basic')])
        lv.start_alloy(f"{PREFIX}-alloy", net, work, cfg, token, APORT, mounts=[f"{work}/nomad:/nomad/alloc:ro"])
        n = lv.wait_count(base, "nomad", len(LINES), start_us)
        r = lv.wait_count(base, "nomadraw", len(LINES), start_us)
        print(f"rows: nomad {n}/{len(LINES)}, nomadraw {r}/{len(LINES)}")
        ok &= n == len(LINES)
        end_us = int(time.time() * 1e6) + 600 * 10**6
        for stream in ("nomad", "nomadraw"):
            cols = lv.schema(base, stream)
            print(f"\n{stream} columns: {cols}")
            _, j = lv.search(base, f'SELECT * FROM "{stream}"', start_us, end_us)
            rows = {h["body"]: h for h in j.get("hits", [])}
            for name, line in LINES.items():
                h = rows.get(line)
                tid = h.get("trace_id") if h else "ROW MISSING"
                extra = sorted(k for k in (h or {}) if k not in ("_timestamp", "body", "alloc_id", "task", "stream",
                                                                 "host", "job", "filename", "log_file_name",
                                                                 "log_file_path", "loki_attribute_labels",
                                                                 "dropped_attributes_count"))
                print(f"  {name}: body unchanged {h is not None}, trace_id={tid!r}, other columns {extra}")
                if stream == "nomad" and name != "json_empty_trace":
                    want = TRACE if name == "json_trace" else None
                    ok &= h is not None and tid == want
            if stream == "nomad":
                ok &= "trace_id" in (cols or [])
                if rows.get(LINES["json_trace"]):
                    print("  json_trace loki_attribute_labels:", rows[LINES["json_trace"]].get("loki_attribute_labels"))
        time.sleep(3)
        pushed = [json.loads(l) for l in open(os.path.join(out, "pushes.jsonl"))] if os.path.exists(
            os.path.join(out, "pushes.jsonl")) else []
        print(f"\nfake Loki got {len(pushed)} entries; label sets: {sorted({p['labels'] for p in pushed})}")
        print("  structured metadata seen:", [p["structured_metadata"] for p in pushed if p["structured_metadata"]])
        got_lines = sorted(p["line"] for p in pushed)
        loki_ok = got_lines == sorted(LINES.values()) and not any("trace_id" in p["labels"] for p in pushed)
        print("  loki.write got every line unchanged and no trace_id label:", loki_ok)
        ok &= loki_ok
    finally:
        lv.cleanup(PREFIX)
        lv.rm_tree(work)
    print("\nRESULT:", "trace_id lifted only where it should be" if ok else "R2 holds")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
