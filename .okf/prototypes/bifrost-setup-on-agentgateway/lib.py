"""What every check uses: both gateways, the recording upstream, plain HTTP."""
import collections,json,time,urllib.error,urllib.request
G={"bifrost":("http://localhost:28080",json.load(open("work/bifrost_keys.json"))),"agentgateway":("http://localhost:24000",json.load(open("work/agentgateway_keys.json")))}
UP="http://localhost:29001"
def http(m,u,b=None,h={},t=60):
    q=urllib.request.Request(u,json.dumps(b).encode() if b is not None else None,{"content-type":"application/json",**h},method=m)
    try:
        r=urllib.request.urlopen(q,timeout=t); return r.status,r.read()
    except urllib.error.HTTPError as e: return e.code,e.read()
    except Exception as e: return 0,repr(e).encode()
def log(): return [x for x in json.loads(http("GET",UP+"/_log")[1]) if not x["path"].split("?")[0].endswith("/models")]
def reset(**c):
    http("GET",UP+"/_reset")
    if c: http("POST",UP+"/_ctl",c)
def J(b):
    try: return json.loads(b)
    except Exception: return {}
M=[{"role":"user","content":"Say hi. /no_think"}]
def chat(m,**k): return {"model":m,"messages":M,"max_tokens":40,**k}
Q={"model":"ollama/clef:27b","input":"Say hi.","questions":[{"name":"tier","type":"choice","instructions":"How complex?","choices":[{"value":"SIMPLE"},{"value":"COMPLEX"}]}]}
S1={"model":"ollama/clef:27b","state":"Say hi.","questions":{"tier":{"type":"choice","instructions":"How complex?","criteria":{"SIMPLE":"a","COMPLEX":"b"}}}}
TOOL=[{"type":"function","function":{"name":"get_weather","description":"Get weather for a city","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}]
def ups(): return [f'{x["prov"]}:{x["path"].split("?")[0]}:{(x["body"] or {}).get("model")}' for x in log()]
