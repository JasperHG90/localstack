"""Signs alice (operators) and bob in to the UI through Vault, then calls models with their ID tokens."""
import json,os,urllib.request as u,urllib.parse as q,http.cookiejar as cj,base64
A="http://agentgateway-oidc:4000"; V="http://vault:8200/v1/"
class N(u.HTTPRedirectHandler):
    def redirect_request(s,*a): return None
def go(o,url,h={},b=None,m=None):
    try: r=o.open(u.Request(url,b,h,method=m),timeout=60)
    except u.HTTPError as e: r=e
    return r.status,r.headers,r.read().decode(errors="replace")
def login(n):
    jar=cj.CookieJar(); o=u.build_opener(N,u.HTTPCookieProcessor(jar)); nav={"accept":"text/html","sec-fetch-mode":"navigate","sec-fetch-dest":"document"}
    s,h,_=go(o,A+"/ui/",nav); loc=h.get("location"); print(n,"/ui without login:",s,(loc or "")[:75]); s,h,_=go(o,A+"/api/auth/login?returnTo=%2Fui",nav); loc=h.get("location") or ""; print("  login button:",s,loc[:75]); p=dict(q.parse_qsl(q.urlparse(loc).query)); print("  scope:",p.get("scope"),"pkce:",p.get("code_challenge_method"))
    plain=u.build_opener(N)
    t=json.loads(go(plain,V+"auth/userpass/login/"+n,b=b'{"password":"pw"}')[2])["auth"]["client_token"]
    s,_,b=go(plain,V+"identity/oidc/provider/lab/authorize?"+q.urlencode(p),{"X-Vault-Token":t}); code=json.loads(b).get("code"); print("  vault authorize:",s)
    s,h,b=go(o,A+"/oauth/callback?"+q.urlencode({"code":code,"state":p["state"]}),nav); print("  callback:",s,h.get("location"),b[:120])
    s,h,b=go(o,A+"/ui/",nav); print("  /ui after login:",s,"html" if "<html" in b.lower() else b[:120])
    s,h,b=go(o,A+"/api/config/resources"); print("  config api:",s,b[:80])
    # separate ID token for inference
    import hashlib,secrets
    ver=secrets.token_urlsafe(40); ch=base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).decode().rstrip("=")
    b=go(plain,V+"identity/oidc/provider/lab/authorize?"+q.urlencode({"client_id":p["client_id"],"redirect_uri":p["redirect_uri"],"response_type":"code","scope":"openid groups email","state":"s","nonce":"n","code_challenge":ch,"code_challenge_method":"S256"}),{"X-Vault-Token":t})[2]
    b=go(plain,V+"identity/oidc/provider/lab/token",{"authorization":"Basic "+base64.b64encode(SEC.encode()).decode(),"content-type":"application/x-www-form-urlencoded"},q.urlencode({"grant_type":"authorization_code","code":json.loads(b)["code"],"redirect_uri":p["redirect_uri"],"code_verifier":ver}).encode())[2]
    return json.loads(b)["id_token"]
SEC=os.environ["CID"]+":"+os.environ["CSEC"]
def chat(l,m,h):
    s,_,b=go(u.build_opener(N),A+"/v1/chat/completions",{"content-type":"application/json",**h},json.dumps({"model":m,"max_tokens":3,"messages":[{"role":"user","content":"hi"}]}).encode()); print(f"{l:28}",m,s,"" if s==200 else b[:90])
toks={n:login(n) for n in ("alice","bob")}
print()
chat("no credential","ollama/small",{}); chat("forged token","ollama/small",{"authorization":"Bearer "+toks["bob"][:-6]+"AAAAAA"})
for n,t in toks.items():
    for m in ("ollama/small","ollama/big","trap/big"): chat(n+" vault token",m,{"authorization":"Bearer "+t})
for m in ("ollama/small","ollama/other","ollama/big"): chat("ci api key",m,{"x-api-key":"vk-ci"})
s,_,b=go(u.build_opener(N),A+"/api/config/resources"); print("config api, no login:",s,b[:60])
