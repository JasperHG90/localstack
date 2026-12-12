"""Spike: on a local OpenObserve at the production digest, can the realtime
tool_calls pipeline and its 8 functions be replaced by a scheduled pipeline
of the same name, and does the scheduled one keep start_at?"""
import base64, json, subprocess, sys, time, urllib.request, urllib.error, secrets
from pathlib import Path

repo = Path(sys.argv[1]); sql = Path(sys.argv[2]).read_text()
gen = repo / "deployments/applications/openobserve/gen_ai"
img = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
user, pw = "root@example.com", "Invented-Pass#123"
name = f"o2-spike-{secrets.token_hex(3)}"
subprocess.run(["docker","run","-d","--name",name,"-p","127.0.0.1::5080","-e",f"ZO_ROOT_USER_EMAIL={user}","-e",f"ZO_ROOT_USER_PASSWORD={pw}","-e","ZO_DATA_DIR=/data","-e","ZO_TELEMETRY=false",img],check=True,capture_output=True)
port = subprocess.run(["docker","port",name,"5080"],capture_output=True,text=True).stdout.split(":")[-1].strip()
base = f"http://127.0.0.1:{port}"
def call(m, p, b=None):
    r = urllib.request.Request(base+p, method=m)
    r.add_header("Authorization","Basic "+base64.b64encode(f"{user}:{pw}".encode()).decode())
    d = None
    if b is not None:
        d = json.dumps(b).encode(); r.add_header("Content-Type","application/json")
    try:
        with urllib.request.urlopen(r, data=d, timeout=30) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, e.read().decode()[:300]
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(base+"/healthz", timeout=2); break
        except Exception: time.sleep(1)
    now = time.time_ns()
    msgs = json.dumps([{"role":"assistant","content":"","tool_calls":[{"id":"call_inv_1","name":"invented_a","type":"function","args":"{}"},{"id":"call_inv_2","name":"invented_b","type":"function","args":"{}"}]}])
    attrs = [{"key":k,"value":{"stringValue":v}} for k,v in {"gen_ai.operation.name":"chat","gen_ai.request.model":"invented-model","gen_ai.output.messages":msgs,"traceloop.association.properties.session_id":"s-inv","bifrost.virtual_key.name":"inv-agent"}.items()]
    span = {"traceId":secrets.token_hex(16),"spanId":secrets.token_hex(8),"parentSpanId":"","name":"chat inv","kind":3,"startTimeUnixNano":str(now),"endTimeUnixNano":str(now+800_000_000),"attributes":attrs,"status":{}}
    print("ingest span:", call("POST","/api/default/v1/traces",{"resourceSpans":[{"resource":{"attributes":[{"key":"service.name","value":{"stringValue":"bifrost"}}]},"scopeSpans":[{"scope":{"name":"bifrost"},"spans":[span]}]}]})[0])
    time.sleep(8)
    s_,r_ = call("POST","/api/default/_search?type=traces",{"query":{"sql":sql,"start_time":now//1000-600_000_000,"end_time":now//1000+600_000_000,"from":0,"size":50}})
    print("rows.sql over the span:", s_, [(h["gen_ai_tool_name"], h["gen_ai_tool_call_id"], h["reference_parent_span_id"]==span["spanId"]) for h in r_["hits"]] if s_==200 else r_)
    vrl = (gen/"tool_call.vrl").read_text()
    for i in range(8):
        s,_ = call("POST","/api/default/functions",{"name":f"tool_call_{i}","function":vrl.replace("__INDEX__",str(i)),"params":"row","transType":0})
        assert s == 200, s
    rt = json.loads((gen/"tool_calls_pipeline.json").read_text())
    print("POST realtime:", call("POST","/api/default/pipelines",rt)[0])
    [have] = [p for p in call("GET","/api/default/pipelines")[1]["list"] if p["name"]=="tool_calls"]
    print("DELETE function in use (before pipeline):", call("DELETE","/api/default/functions/tool_call_0"))
    sched = {"name":"tool_calls","description":"spike","source":{"source_type":"scheduled"},
      "nodes":[{"id":"q","io_type":"input","position":{"x":0,"y":0},"data":{"node_type":"query","org_id":"default","stream_type":"traces",
        "query_condition":{"type":"sql","sql":sql},"trigger_condition":{"period":1,"frequency":1,"frequency_type":"minutes","operator":">=","threshold":0,"silence":0,"cron":"","timezone":"UTC"},"tz_offset":0,"delay":5}},
       {"id":"out","io_type":"output","position":{"x":0,"y":200},"data":{"node_type":"stream","org_id":"default","stream_name":"default","stream_type":"traces"}}],
      "edges":[{"id":"e1","source":"q","target":"out"}]}
    put = {**sched, "pipeline_id": have["pipeline_id"], "version": have["version"]}
    print("PUT realtime->scheduled in place:", call("PUT","/api/default/pipelines",put))
    print("POST scheduled while a pipeline of that name exists:", call("POST","/api/default/pipelines",sched)[0])
    named = [p for p in call("GET","/api/default/pipelines")[1]["list"] if p["name"]=="tool_calls"]
    print("pipelines named tool_calls now:", len(named), [p["source"]["source_type"] for p in named])
    for p in named:
        print("DELETE pipeline:", call("DELETE",f"/api/default/pipelines/{p['pipeline_id']}")[0])
    for i in range(8):
        print(f"DELETE tool_call_{i}:", call("DELETE",f"/api/default/functions/tool_call_{i}")[0])
    start_at = time.time_ns()//1000
    print("POST scheduled with start_at:", call("POST","/api/default/pipelines",{**sched, "nodes":[{**sched["nodes"][0],"data":{**sched["nodes"][0]["data"],"start_at":start_at}}, sched["nodes"][1]]}))
    lst = [p for p in call("GET","/api/default/pipelines")[1]["list"] if p["name"]=="tool_calls"]
    print("pipelines named tool_calls:", len(lst), "source_type:", lst[0]["source"]["source_type"], "enabled:", lst[0]["enabled"])
    print("stored start_at matches:", lst[0]["source"].get("start_at") == start_at, "stored delay:", lst[0]["source"].get("delay"))
    print("functions left:", [f["name"] for f in call("GET","/api/default/functions")[1]["list"]])
    have = lst[0]
    put = {**sched, "pipeline_id": have["pipeline_id"], "version": have["version"]}
    print("PUT scheduled in place:", call("PUT","/api/default/pipelines",put)[0])
    lst = [p for p in call("GET","/api/default/pipelines")[1]["list"] if p["name"]=="tool_calls"]
    print("after PUT start_at:", lst[0]["source"].get("start_at"), "version:", lst[0]["version"])
    print("GET keys of stored source:", sorted(lst[0]["source"]))
finally:
    subprocess.run(["docker","rm","-f",name],capture_output=True)
