"""Performance gate on the production image, never on prod.

Loads the exported busiest hour (client content, scratchpad only) plus one
invented span with a 1 MB history into a local OpenObserve capped at prod's
1536 MB, runs the SQL per one-minute window, and prints timings, row counts
and peak memory only."""
import base64, json, secrets, subprocess, sys, time, urllib.request, urllib.error
sql = open(sys.argv[1]).read()
export = sys.argv[2]
img = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
user, pw = "root@example.com", "Invented-Pass#123"
name = f"o2-perf-{secrets.token_hex(3)}"
subprocess.run(["docker","run","-d","--name",name,"--memory=1536m","--memory-swap=1536m","-p","127.0.0.1::5080",
  "-e",f"ZO_ROOT_USER_EMAIL={user}","-e",f"ZO_ROOT_USER_PASSWORD={pw}","-e","ZO_DATA_DIR=/data","-e","ZO_TELEMETRY=false",
  "-e","ZO_INGEST_ALLOWED_UPTO=240",img],check=True,capture_output=True)
port = subprocess.run(["docker","port",name,"5080"],capture_output=True,text=True).stdout.split(":")[-1].strip()
base = f"http://127.0.0.1:{port}"
def call(m, p, b=None, timeout=120):
    r = urllib.request.Request(base+p, method=m)
    r.add_header("Authorization","Basic "+base64.b64encode(f"{user}:{pw}".encode()).decode())
    d = None
    if b is not None:
        d = json.dumps(b).encode(); r.add_header("Content-Type","application/json")
    try:
        with urllib.request.urlopen(r, data=d, timeout=timeout) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, e.read().decode()[:300]
import threading
PEAK = [0]
def _sample():
    while True:
        out = subprocess.run(["docker","stats","--no-stream","--format","{{.MemUsage}}",name],capture_output=True,text=True).stdout.strip()
        try:
            v, unit = out.split("/")[0].strip()[:-3], out.split("/")[0].strip()[-3:]
            mb = float(v) * {"MiB": 1, "GiB": 1024, "KiB": 1/1024}.get(unit, 0)
            PEAK[0] = max(PEAK[0], mb)
        except Exception:
            pass
        if out == "": return
def mem():
    return round(PEAK[0])
def restarts():
    return subprocess.run(["docker","inspect","-f","{{.State.OOMKilled}} {{.RestartCount}} {{.State.Running}}",name],capture_output=True,text=True).stdout.strip()
def attr(k, v): return {"key": k, "value": {"stringValue": str(v)}}
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(base+"/healthz", timeout=2); break
        except Exception: time.sleep(1)
    threading.Thread(target=_sample, daemon=True).start()
    call("PUT","/api/default/settings/gen_ai/agent_mapping",{"agent_name_fields":["bifrost_virtual_key_name"],"agent_id_fields":[],"env_fields":[],"version_fields":[]})
    rows = [json.loads(l) for l in open(export)]
    hour0 = min(r["_timestamp"] for r in rows) // 3_600_000_000 * 3_600_000_000
    # one invented span with a ~1 MB history ending on 2 answered calls
    filler = [{"role": "user" if i % 2 == 0 else "assistant", "content": "x" * 2000} for i in range(500)]
    big = filler + [{"role":"assistant","content":"","tool_calls":[{"id":"inv_a","type":"function","name":"inv_tool","args":"{\"k\":1}"},{"id":"inv_b","type":"function","name":"inv_tool","args":"{\"k\":2}"}]},
                    {"role":"tool","content":"inv result a","tool_call_id":"inv_a"},{"role":"tool","content":"inv result b","tool_call_id":"inv_b"}]
    t_big = hour0 + 30*60_000_000 + 5_000_000
    rows.append({"_timestamp": t_big, "trace_id": secrets.token_hex(16), "span_id": secrets.token_hex(8), "start_time": t_big*1000, "end_time": t_big*1000+1_000_000, "gen_ai_request_model": "invented", "gen_ai_conversation_id": "s-inv-big", "gen_ai_agent_name": "inv", "gen_ai_input_messages": json.dumps(big, separators=(",",":"))})
    print("big span history bytes:", len(rows[-1]["gen_ai_input_messages"]))
    spans = []
    for r in rows:
        a = [attr("gen_ai.operation.name","chat"), attr("gen_ai.request.model", r.get("gen_ai_request_model") or "unknown")]
        if r.get("gen_ai_input_messages"): a.append(attr("gen_ai.input.messages", r["gen_ai_input_messages"]))
        if r.get("gen_ai_conversation_id"): a.append(attr("traceloop.association.properties.session_id", r["gen_ai_conversation_id"]))
        if r.get("gen_ai_agent_name"): a.append(attr("bifrost.virtual_key.name", r["gen_ai_agent_name"]))
        spans.append({"traceId": r["trace_id"], "spanId": r["span_id"], "parentSpanId": "", "name": "chat", "kind": 3,
                      "startTimeUnixNano": str(r["start_time"]), "endTimeUnixNano": str(r["end_time"]), "attributes": a, "status": {}})
    for i in range(0, len(spans), 20):
        s, _ = call("POST","/api/default/v1/traces",{"resourceSpans":[{"resource":{"attributes":[attr("service.name","bifrost")]},"scopeSpans":[{"scope":{"name":"bifrost"},"spans":spans[i:i+20]}]}]})
        assert s == 200, s
    time.sleep(10)
    s, r = call("POST","/api/default/_search?type=traces",{"query":{"sql":"SELECT count(*) AS n, sum(CASE WHEN gen_ai_input_messages LIKE '%tool_call_id%' THEN 1 ELSE 0 END) AS with_results FROM \"default\"","start_time":hour0,"end_time":hour0+3_600_000_000,"from":0,"size":1}})
    print("loaded:", r["hits"] if s == 200 else r, "| peak MB after load:", mem())
    PEAK[0] = 0
    time.sleep(3)
    print("memory before queries MB:", mem())
    tooks, total = [], 0
    for m in range(60):
        ws = hour0 + m*60_000_000
        s, r = call("POST","/api/default/_search?type=traces",{"query":{"sql":sql,"start_time":ws,"end_time":ws+60_000_000,"from":0,"size":1000}}, timeout=300)
        if s != 200:
            print(f"minute {m}: ERROR {s} {r}", "| state:", restarts()); break
        tooks.append(r["took"]); total += len(r["hits"])
        print(f"minute {m}: took {r['took']} ms, rows {len(r['hits'])}, peak MB {mem()}")
    print("slowest window ms:", max(tooks) if tooks else None, "| total rows:", total, "| peak MB:", mem(), "of 1536 | state:", restarts())
    s, r = call("POST","/api/default/_search?type=traces",{"query":{"sql":sql + " WHERE gen_ai_conversation_id = 's-inv-big'" if False else sql,"start_time":t_big-1,"end_time":t_big+1,"from":0,"size":10}})
    print("1 MB span alone: took", r.get("took") if s == 200 else r, "ms, rows", [ (h["gen_ai_tool_call_id"], h["gen_ai_tool_call_result"]) for h in r["hits"] if h.get("gen_ai_conversation_id") == "s-inv-big"] if s == 200 else None)
finally:
    subprocess.run(["docker","rm","-f",name],capture_output=True)
