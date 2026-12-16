"""Agentgateway traces through Alloy, read back with the lab's own agent mapping and tool_calls.sql."""
import base64
from lib import *
OO="http://localhost:25080"; A={"authorization":"Basic "+base64.b64encode(b"root@example.com:Local-only-1").decode()}
REPO="../../../deployments/applications/openobserve/gen_ai/"
m=json.load(open(REPO+"agent_mapping.json")); s,b=http("PUT",OO+"/api/default/settings/gen_ai/agent_mapping",m,A); print("prod agent mapping PUT",s,b[:120])
B,K=G["agentgateway"]; sid="run-sess"
H={"authorization":"Bearer "+K["hermes"],"x-bf-dim-traceloop.association.properties.session_id":sid}
AH={"x-api-key":K["openobserve"],"anthropic-version":"2023-06-01","x-claude-code-session-id":"run-cc"}
o={"model":"ollama/gpt-oss:120b","max_tokens":60,"tools":TOOL,"messages":[{"role":"user","content":"Weather?"},{"role":"assistant","content":"","tool_calls":[{"id":"c1","type":"function","function":{"name":"get_weather","arguments":"{\"city\":\"Paris\"}"}}]},{"role":"tool","tool_call_id":"c1","content":"18C"}]}
a={"model":"sonnet-model","max_tokens":60,"tools":[{"name":"get_weather","description":"w","input_schema":{"type":"object"}}],"messages":[{"role":"user","content":"Weather?"},{"role":"assistant","content":[{"type":"tool_use","id":"t1","name":"get_weather","input":{"city":"Rome"}}]},{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","content":"21C"}]}]}
t0=int((time.time()-5)*1e6)
print("calls",[http("POST",B+"/v1/chat/completions",chat("ollama/gpt-oss:120b"),H)[0],http("POST",B+"/v1/chat/completions",{**o,"stream":True},H)[0],http("POST",B+"/anthropic/v1/messages",a,AH)[0],http("POST",B+"/v1/embeddings",{"model":"embark/embedding","input":"a"},H)[0],http("POST",B+"/v1/chat/completions",chat("ollama/gpt-oss:120b"),{"authorization":"Bearer bad"})[0]])
def q(sql,typ="traces"):
    s,b=http("POST",OO+f"/api/default/_search?type={typ}",{"query":{"sql":sql,"start_time":t0,"end_time":int(time.time()*1e6)+10**6,"from":0,"size":50}},A)
    return J(b).get("hits",[]) if s==200 else (s,b[:400])
for _ in range(30):
    time.sleep(2); h=q('select * from "default"')
    if isinstance(h,list) and len(h)>=9: break
print("spans",len(h) if isinstance(h,list) else h)
C=["service_name","span_kind","operation_name","gen_ai_operation_name","gen_ai_agent_name","gen_ai_conversation_id","gen_ai_response_model","gen_ai_usage_input_tokens","gen_ai_usage_output_tokens","span_status"]
for x in h: print("  ",[x.get(c) for c in C])
sql="\n".join(l for l in open(REPO+"tool_calls.sql").read().splitlines() if not l.startswith("--"))
r=q(sql); print("prod tool_calls.sql rows:",len(r) if isinstance(r,list) else r)
for x in r if isinstance(r,list) else []: print("  ",{c:x.get(c) for c in("gen_ai_tool_name","gen_ai_tool_call_id","gen_ai_tool_call_arguments","gen_ai_tool_call_result","gen_ai_conversation_id","gen_ai_agent_name")})
w=f"start_time={t0}&end_time={int(time.time()*1e6)}&from=0&size=20"
s,b=http("GET",OO+"/api/default/default/traces/session?"+w,None,A); print("Sessions API",s); print("\n".join("   "+str(x)[:420] for x in J(b).get("hits",[])) or b[:300])
for _ in range(30):
    s,b=http("GET",OO+f"/api/default/gen_ai/agents?start_time={t0}&end_time={int(time.time()*1e6)}",None,A)
    if J(b).get("agents"): break
    time.sleep(5)
print("Agents API",s,b[:400])
l=q('select * from "agentgateway"',"logs"); print("logs stream:",len(l) if isinstance(l,list) else l); 
if isinstance(l,list) and l: print("  ",{k:str(v)[:70] for k,v in l[0].items()})
