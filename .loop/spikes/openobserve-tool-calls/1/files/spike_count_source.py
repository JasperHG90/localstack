"""Spike: what does OpenObserve Enterprise v1.2.0 (production digest) count as a tool call in the Session
view and Tool Hotspots, and what do the cluster's spans hold today?

Part 1 reads the UI bundle and SQL embedded in the image's binary and prints the code that classifies a
span as a tool call. Part 2 runs read-only aggregate queries against production (counts and JSON key
names only, never message content).
"""
import json, re, subprocess, sys, tempfile, os

IMG = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
Q = os.path.join(os.path.dirname(os.path.abspath(__file__)), "o2q.sh")
ok = []

def check(name, cond, detail=""):
    ok.append(bool(cond)); print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:300]}", flush=True)

def binary():
    d = tempfile.mkdtemp(prefix="o2bin-")
    cid = subprocess.run(["docker", "create", IMG], capture_output=True, text=True, check=True).stdout.strip()
    try:
        subprocess.run(["docker", "cp", f"{cid}:/openobserve", f"{d}/openobserve"], check=True, capture_output=True)
    finally:
        subprocess.run(["docker", "rm", cid], capture_output=True)
    data = open(f"{d}/openobserve", "rb").read()
    os.remove(f"{d}/openobserve")
    return data

def excerpt(data, pattern, width=0):
    m = re.search(pattern, data)
    return m.group(0).decode("utf8", "replace") if m else None

data = binary()
classify = excerpt(data, rb'function M\(t\)\{const e=T\(t\);return[^}]{0,300}\}')
getop = excerpt(data, rb'function T\(t\)\{return String\(t\?\.gen_ai_operation_name\|\|""\)\}')
count = excerpt(data, rb'toolCallCount:\w+')
countsrc = excerpt(data, rb'\w=t\.filter\(p=>ae\(p\)==="tool_call"\)\.length')
hot = excerpt(data, rb'tt=x\(\(\)=>\{const e=\{\};for\(const a of te\.value\)\{if\(String\(a\.gen_ai_operation_name\|\|""\)\.toLowerCase\(\)!=="execute_tool"\)continue;const t=String\([^)]{0,80}\)')
sql = excerpt(data, rb"c\.gen_ai_operation_name = 'execute_tool' AND c\.gen_ai_tool_name IS NOT NULL")
mapping = excerpt(data, rb'agent_name_fields')
print("operation getter:", getop)
print("span classifier:", classify)
print("session KPI:", countsrc, count)
print("tool hotspots:", hot)
print("agents tool SQL:", sql)
check("UI reads the operation from gen_ai_operation_name", getop is not None)
check("a span is a tool call only when its operation is execute_tool", classify and 'e==="execute_tool"?"tool_call"' in classify)
check("Tool Hotspots keeps only execute_tool spans", hot is not None)
check("server-side tool SQL also filters execute_tool", sql is not None)

def q(minutes, sql):
    out = subprocess.run([Q, str(minutes), sql], capture_output=True, text=True, timeout=180)
    return json.loads(out.stdout.strip() or "[]")

by_op = q(10080, 'SELECT service_name, gen_ai_operation_name, COUNT(*) AS n FROM "default" GROUP BY service_name, gen_ai_operation_name ORDER BY n DESC')
print("production spans, last 7 days, by service and operation:", by_op)
check("production holds no execute_tool span", all(r.get("gen_ai_operation_name") != "execute_tool" for r in by_op))

for agent in ("hermes", "jasper-laptop-cc"):
    rows = q(1440, f"SELECT gen_ai_output_messages FROM \"default\" WHERE gen_ai_operation_name = 'chat' AND gen_ai_agent_name = '{agent}' LIMIT 200")
    keys, per_reply = {}, {}
    for r in rows:
        msgs = json.loads(r["gen_ai_output_messages"]) if r.get("gen_ai_output_messages") else []
        n = 0
        for m in msgs:
            for c in m.get("tool_calls") or []:
                k = ",".join(sorted(c)) + f" args:{type(c.get('args')).__name__}"
                keys[k] = keys.get(k, 0) + 1
                n += 1
        per_reply[n] = per_reply.get(n, 0) + 1
    print(f"{agent}: {len(rows)} chat spans; tool_calls entry keys {keys}; tool calls per reply {dict(sorted(per_reply.items()))}")
    check(f"{agent} chat spans carry tool_calls as [{{id, name, type, args}}]", keys and set(keys) == {"args,id,name,type args:str"}, keys)

sys.exit(0 if all(ok) else 1)
