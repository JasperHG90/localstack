"""One call per thing Bifrost does for the lab today, sent to both gateways."""
import collections,json,sys,time
from lib import *
def run(g):
    B,K=G[g]; out=collections.OrderedDict()
    au=lambda k:{"authorization":"Bearer "+K[k]}
    def t(name,path,body,h,m="POST",show=None):
        reset(); s,b=http(m,B+path,body,h); out[name]=(s,show(J(b),b) if show and s==200 else b[:170].decode(errors="replace") if s!=200 else "",ups())
    con=lambda j,b:repr(j["choices"][0]["message"].get("content"))[:40]
    t("auth: no key","/v1/chat/completions",chat("ollama/gpt-oss:120b"),{})
    t("auth: bogus key","/v1/chat/completions",chat("ollama/gpt-oss:120b"),{"authorization":"Bearer nope"})
    for hn in ("x-api-key","x-bf-vk","x-goog-api-key"): t("auth via "+hn,"/v1/chat/completions",chat("ollama/gpt-oss:120b"),{hn:K["hermes"]},show=con)
    for n,m in [("ollama","ollama/gpt-oss:120b"),("gemini","gemini/gemini-flash-latest"),("local","local/qwen3:0.6b")]:
        t("chat "+n,"/v1/chat/completions",chat(m),au("hermes"),show=con)
        t("stream "+n,"/v1/chat/completions",chat(m,stream=True,stream_options={"include_usage":True}),au("hermes"),show=lambda j,b:f'{b.count(b"data:")} events, usage={b"prompt_tokens" in b}, done={b"[DONE]" in b}')
    t("tool call","/v1/chat/completions",{"model":"ollama/gpt-oss:120b","messages":[{"role":"user","content":"Weather in Paris? Use the tool. /no_think"}],"tools":TOOL,"max_tokens":300},au("hermes"),show=lambda j,b:str(j["choices"][0]["message"].get("tool_calls"))[:150])
    t("vision-shaped + extra field","/v1/chat/completions",chat("ollama/inkling-2-small",reasoning_effort="none"),au("openviking"),show=lambda j,b:"upstream reasoning_effort="+str(log()[-1]["body"].get("reasoning_effort")))
    for p in ("/v1/responses",):
        for n,m in [("ollama","ollama/gpt-oss:120b"),("local","local/qwen3:0.6b")]: t("responses "+n,p,{"model":m,"input":"Say hi. /no_think","max_output_tokens":40},au("hermes"),show=lambda j,b:j.get("status"))
    t("responses retrieve","/v1/responses/resp_1?model=local/qwen3:0.6b",None,{**au("hermes"),"x-model-provider":"local"},m="GET",show=lambda j,b:b[:80].decode())
    t("legacy /v1/completions local","/v1/completions",{"model":"local/qwen3:0.6b","prompt":"hi","max_tokens":5},au("hermes"),show=lambda j,b:b[:80].decode())
    an={"model":"ollama/deepseek-v4.1-flash","max_tokens":60,"messages":M}; ah=lambda k:{"x-api-key":K[k],"anthropic-version":"2023-06-01"}
    t("claude /anthropic/v1/messages","/anthropic/v1/messages",an,ah("localstack-claude"),show=lambda j,b:str([c["type"] for c in j["content"]])+j["stop_reason"])
    t("claude stream","/anthropic/v1/messages?beta=true",{**an,"stream":True},ah("localstack-claude"),show=lambda j,b:str(list(dict.fromkeys(l[7:] for l in b.decode().splitlines() if l.startswith("event: ")))))
    t("claude tool use","/anthropic/v1/messages",{**an,"max_tokens":300,"messages":[{"role":"user","content":"Weather in Paris? Use the tool. /no_think"}],"tools":[{"name":"get_weather","description":"Get weather","input_schema":TOOL[0]["function"]["parameters"]}]},ah("localstack-claude"),show=lambda j,b:str([(c["type"],c.get("input")) for c in j["content"]])[-110:])
    t("claude count_tokens","/anthropic/v1/messages/count_tokens",{"model":"ollama/deepseek-v4.1-flash","messages":M},ah("localstack-claude"),show=lambda j,b:b[:80].decode())
    for a in ("haiku-model","fable-model"): t("alias "+a,"/anthropic/v1/messages",{**an,"model":a},ah("openobserve"),show=lambda j,b:j.get("model"))
    t("embeddings","/v1/embeddings",{"model":"embark/embedding","input":["a","b"]},au("openviking"),show=lambda j,b:f'{len(j["data"])}x{len(j["data"][0]["embedding"])}')
    t("embeddings input_type","/v1/embeddings",{"model":"embark/embedding","input":"a","input_type":"query"},au("openviking"),show=lambda j,b:"upstream input_type="+str(log()[-1]["body"].get("input_type")))
    t("rerank strings","/v1/rerank",{"model":"embark/reranker","query":"q","documents":["a","b"]},au("openviking"),show=lambda j,b:str([r["relevance_score"] for r in j["results"]]))
    t("rerank objects","/v1/rerank",{"model":"embark/reranker","query":"q","documents":[{"text":"a"},{"text":"b"}]},au("openviking"),show=lambda j,b:str([r["relevance_score"] for r in j["results"]]))
    t("embark chat refused","/v1/chat/completions",chat("embark/embedding"),au("hermes"))
    t("local embeddings refused","/v1/embeddings",{"model":"local/qwen3:0.6b","input":"a"},au("hermes"))
    t("decisions clef","/v1/decisions",Q,au("router"),show=lambda j,b:b[:130].decode())
    t("decisions jev","/v1/decisions",{**Q,"model":"typesafe/jev-latest"},au("router"),show=lambda j,b:b[:130].decode())
    t("systemone /typesafe/v1","/typesafe/v1/systemone",S1,au("openobserve"),show=lambda j,b:b[:130].decode())
    t("allowlist: kmctl ok","/v1/chat/completions",chat("ollama/gemma4:31b"),au("kmctl-ci"),show=con)
    t("allowlist: kmctl denied","/v1/chat/completions",chat("ollama/mistral-large-4"),au("kmctl-ci"))
    t("allowlist: openobserve gemini denied","/v1/chat/completions",chat("gemini/gemini-flash-latest"),au("openobserve"))
    t("unknown model on wildcard key","/v1/chat/completions",chat("ollama/retired-model"),au("hermes"))
    for k in ("hermes","openobserve","kmctl-ci"): t("/v1/models "+k,"/v1/models",None,au(k),m="GET",show=lambda j,b:f'{len(j["data"])}: '+str([x["id"] for x in j["data"]])[:230])
    for n,p in [("simple","Say hi."),("medium","Write a function to sort"),("complex","Design a sharded multi-region event store")]:
        t("router "+n,"/v1/chat/completions",{"model":"ollama/deepseek-v4.1-flash","messages":[{"role":"user","content":p}],"max_tokens":5},au("router"))
    t("router via anthropic","/anthropic/v1/messages",{**an,"messages":[{"role":"user","content":"Design a sharded multi-region event store"}]},ah("router"))
    t("hermes skips classifier","/v1/chat/completions",{"model":"ollama/deepseek-v4.1-flash","messages":[{"role":"user","content":"Design a sharded store"}],"max_tokens":5},au("hermes"))
    def inj(name,ctl,model="ollama/gemma4:31b",key="hermes",n=1,path="/v1/chat/completions",body=None):
        rs=[];t0=time.time();reset(**ctl)
        for _ in range(n): rs.append(http("POST",B+path,body or chat(model,max_tokens=5),au(key))[0])
        out[name]=(dict(collections.Counter(rs)),f"{(time.time()-t0)/n:.1f}s each",dict(collections.Counter(f'{x["path"]}|{x["key"]}|{(x["body"] or {}).get("model")}' for x in log())))
    inj("key split, 40 calls",{},n=40)
    inj("one ollama key 429s, 20 calls",{"fail_key":"up-ollama-second","status":429},n=20)
    inj("one ollama key 401s, 20 calls",{"fail_key":"up-ollama-second","status":401},n=20)
    inj("embark 503 retries",{"fail_prov":"embark","status":503},path="/v1/embeddings",body={"model":"embark/embedding","input":"a"})
    inj("classifier slow 5s, asked gpt-oss",{"slow_systemone":5},model="ollama/gpt-oss:120b",key="router")
    reset(); return out
r={g:run(g) for g in (sys.argv[1:] or G)}
for n in next(iter(r.values())):
    print("##",n)
    for g in r: print(f"  {g:12}",*[str(x)[:330] for x in r[g][n]],sep=" | ")
