import base64, json, subprocess, sys, time, urllib.request, urllib.error, secrets
sql=open(sys.argv[1]).read()
img = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
user, pw = "root@example.com", "Invented-Pass#123"
name = f"o2-pdbg-{secrets.token_hex(3)}"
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
        with urllib.request.urlopen(r, data=d, timeout=60) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, e.read().decode()[:800]
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(base+"/healthz", timeout=2); break
        except Exception: time.sleep(1)
    now = time.time_ns()
    def tc(i, n): return {"id": i, "type": "function", "name": n, "args": json.dumps({"q": "inv-"+i})}
    hist = [{"role":"system","content":"sys"},{"role":"user","content":"q1"},
            {"role":"assistant","content":"","tool_calls":[tc("old_1","viking_search")]},
            {"role":"tool","content":"old result","tool_call_id":"old_1"},
            {"role":"assistant","content":"answer"},{"role":"user","content":"q2"},
            {"role":"assistant","content":"","tool_calls":[tc("new_1","viking_read"), tc("new_2","viking_search"), tc("new_3","never_answered")]},
            {"role":"tool","content":json.dumps({"ok": True}),"tool_call_id":"new_1"},
            {"role":"tool","content":"plain text result","tool_call_id":"new_2"}]
    attrs = {"gen_ai.operation.name":"chat","gen_ai.request.model":"invented-model","gen_ai.input.messages":json.dumps(hist),"gen_ai.output.messages":json.dumps([{"role":"assistant","content":"done"}]),"traceloop.association.properties.session_id":"s-inv"}
    span = {"traceId":secrets.token_hex(16),"spanId":secrets.token_hex(8),"parentSpanId":"","name":"chat inv","kind":3,"startTimeUnixNano":str(now),"endTimeUnixNano":str(now+800_000_000),"attributes":[{"key":k,"value":{"stringValue":v}} for k,v in attrs.items()],"status":{}}
    print("ingest", call("POST","/api/default/v1/traces",{"resourceSpans":[{"resource":{"attributes":[{"key":"service.name","value":{"stringValue":"bifrost"}}]},"scopeSpans":[{"scope":{"name":"bifrost"},"spans":[span]}]}]})[0])
    w={"start_time":now//1000-600_000_000,"end_time":now//1000+600_000_000,"from":0,"size":50}
    for _ in range(20):
        s,r=call("POST","/api/default/_search?type=traces",{"query":{"sql":sql,**w}})
        if s!=200 or r["hits"]: break
        time.sleep(1)
    print("search rows:", s, len(r["hits"]) if s==200 else r)
    pipe = json.load(open(sys.argv[2]))
    for n in pipe["nodes"]:
        if n["data"]["node_type"] == "query":
            n["data"]["query_condition"]["sql"] = sql
            n["data"]["delay"] = 0
            n["data"]["start_at"] = now//1000 - 120_000_000
    s_, r_ = call("POST","/api/default/pipelines",pipe)
    print("create scheduled pipeline (delay 0, start 2 min back):", s_, r_)
    q = {"query":{"sql":"SELECT * FROM \"default\" WHERE gen_ai_operation_name = 'execute_tool'",**w}}
    rows = []
    for _ in range(40):
        time.sleep(10)
        s2, r2 = call("POST","/api/default/_search?type=traces",q)
        rows = r2["hits"] if s2 == 200 else []
        if len(rows) >= 2: break
    print("rows the pipeline wrote:", len(rows))
    keys = ["gen_ai_tool_name","gen_ai_tool_call_id","gen_ai_tool_call_arguments","gen_ai_tool_call_result","gen_ai_input_messages","gen_ai_output_messages","reference_parent_span_id","gen_ai_conversation_id"]
    for row in sorted(rows, key=lambda x: x.get("gen_ai_tool_call_id","")):
        print({k: row.get(k) for k in keys})
    time.sleep(70)
    s3, r3 = call("POST","/api/default/_search?type=traces",q)
    print("rows after one more minute (no rereads):", len(r3["hits"]) if s3 == 200 else r3)
finally:
    subprocess.run(["docker","rm","-f",name],capture_output=True)
