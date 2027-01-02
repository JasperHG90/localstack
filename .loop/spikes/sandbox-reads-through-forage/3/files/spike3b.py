import json,urllib.request,random
n=f"probe{random.randrange(10**6)}"
def r(u):
    b={"urls":[u],"formats":["html"],"only_main_content":False,"force_render":True,"engine":"trafilatura"}
    q=urllib.request.Request("http://127.0.0.1:3672/extract",json.dumps(b).encode(),{"Content-Type":"application/json","Cache-Control":"no-cache"})
    return json.loads(urllib.request.urlopen(q,timeout=110).read())["data"][0]
a=r(f"https://httpbin.org/cookies/set?{n}=1"); print("set:",a.get("error") or "ok", n in (a.get("content") or ""))
b=r("https://httpbin.org/cookies"); print("later read shows the cookie:",b.get("error") or (n in (b.get("content") or "")))
