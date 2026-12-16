"""Makes the six Terraform virtual keys and four stand-in Claude alias rules in Bifrost."""
import base64,json,urllib.request,urllib.error
B="http://localhost:28080"; A="Basic "+base64.b64encode(b"admin:admin-local-only").decode()
def r(m,p,b=None):
    q=urllib.request.Request(B+p,json.dumps(b).encode() if b else None,{"authorization":A,"content-type":"application/json"},method=m)
    try: return json.load(urllib.request.urlopen(q))
    except urllib.error.HTTPError as e: print(p,e.code,e.read()[:400]); return {}
def pc(**k): return [dict(provider=p,allowed_models=m,key_ids=["*"],weight=1) for p,m in sorted(k.items())]
S=["*"]; keys={}
for n,c in {"hermes":pc(embark=S,gemini=S,local=S,ollama=S),"openviking":pc(embark=S,gemini=S,local=S,ollama=S),
 "router":pc(ollama=["clef:27b","deepseek-v4.1-flash","gpt-oss:120b","mistral-large-4"],typesafe=S),"openobserve":pc(ollama=S),
 "kmctl-ci":pc(ollama=["deepseek-v4.1-flash","gemma4:31b","inkling-2-small"]),"localstack-claude":pc(ollama=["deepseek-v4.1-flash"])}.items():
    keys[n]=r("POST","/api/governance/virtual-keys",{"name":n,"provider_configs":c})["virtual_key"]["value"]
for i,(a,m) in enumerate({"haiku-model":"gpt-oss:120b","sonnet-model":"deepseek-v4.1-flash","opus-model":"mistral-large-4","fable-model":"glm-5.3-flash"}.items()):
    r("POST","/api/governance/routing-rules",{"name":a,"scope":"global","priority":i,"enabled":True,"cel_expression":f'model == "{a}"',"targets":[{"provider":"ollama","model":m,"weight":1}]})
json.dump(keys,open("work/bifrost_keys.json","w")); print(list(keys)); print([x["name"] for x in r("GET","/api/governance/routing-rules").get("rules",[])])
