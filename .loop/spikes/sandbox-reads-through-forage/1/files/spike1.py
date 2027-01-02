import json,re,sys,urllib.request
U=["https://www.anthropic.com/engineering","https://www.uber.com/us/en/blog/engineering/","https://darioamodei.com/","https://ollama.com/blog","https://addyosmani.com/blog/","https://openai.com/news/engineering/","https://mistral.ai/news/"]
def links(t): return len(set(re.findall(r'href=.([^ >]+?)[ >]',t)))
def direct(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36","Accept":"text/html,*/*;q=0.8"})
    return urllib.request.urlopen(r,timeout=45).read().decode("utf-8","replace")
def forage(u,**x):
    b={"urls":[u],"formats":["html"],"only_main_content":False,**x}
    r=urllib.request.Request("http://127.0.0.1:3672/extract",json.dumps(b).encode(),{"Content-Type":"application/json"})
    i=json.loads(urllib.request.urlopen(r,timeout=110).read())["data"][0]
    return i.get("content") or "", i.get("method")
bad=0
for u in U:
    d=links(direct(u)); a,am=forage(u); b,bm=forage(u,engine="trafilatura")
    print(f"{u}: links direct {d}, as the skill asks {links(a)} ({am}), with engine trafilatura {links(b)} ({bm})")
    bad+= links(b)<0.95*d
sys.exit(bool(bad))
