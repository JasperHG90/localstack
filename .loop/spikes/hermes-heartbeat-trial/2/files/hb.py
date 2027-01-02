import json,os,re,shutil,signal,sqlite3,struct,subprocess,sys,tempfile,threading,time,zlib
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
MODE=sys.argv[1]; W=Path(__file__).parent
SRC="/tmp/claude-1000/s/239563633393/scratchpad/hermes/src"; PY="/var/tmp/hb-venv/venv/bin/python"
HB="/tmp/claude-1000/s/423458436875/scratchpad/plugins/heartbeat2"
ROOT=W/("run-"+MODE); shutil.rmtree(ROOT,ignore_errors=True); HOME,USER=ROOT/"state",ROOT/"user"; HOME.mkdir(parents=True); USER.mkdir()
ME=1001; T0=time.time(); LOCK=threading.Lock(); CALLS=ROOT/"calls.jsonl"
def log(*a): print(f"[{time.time()-T0:6.1f}]",*a,flush=True)
PLAN={}; RESULTS=[]; LASTMODEL=[0]; JUDGE=[]; TOOLS={}
def text_of(c): return " ".join(p.get("text","") for p in c if isinstance(p,dict)) if isinstance(c,list) else str(c or "")
def decide(b):
    ms=b.get("messages",[]); at=max((i for i,m in enumerate(ms) if m["role"]=="user"),default=-1)
    said=text_of(ms[at]["content"]) if at>=0 else ""
    if b.get("model")=="judge":
        v="APPROVE" if "yes_" in said else "DENY" if "no_" in said else "ESCALATE"
        JUDGE.append((v,re.findall(r"(?:yes|no|ask)_\w+",said))); return v
    tools={t["function"]["name"] for t in b.get("tools") or []}
    if not tools: return "ok"
    after=ms[at+1:]; wake="⟦pulse" in said
    toks=list(dict.fromkeys(re.findall(r"STEP_\w+",said))); tok=toks[0] if toks else "STEP_none"
    if toks or wake: TOOLS[("wake " if wake else "typed ")+tok]=sorted(tools)
    if wake: HIST[tok]=any("MAIL-BODY" in text_of(m.get("content")) for m in ms[:at])
    ids={}
    for m in after:
        for c in m.get("tool_calls") or []: ids[c["id"]]=c["function"]
        if m["role"]=="tool":
            f=ids.get(m.get("tool_call_id"),{"name":"?","arguments":""})
            row=(("WAKE " if wake else "")+tok,f["name"],f["arguments"][:200],text_of(m["content"])[:700])
            with LOCK:
                if m.get("tool_call_id") not in SEEN: SEEN.add(m.get("tool_call_id")); RESULTS.append(row)
    done=sum(1 for m in after if m["role"]=="assistant" and m.get("tool_calls"))
    steps=list(PLAN.get(tok,[]))
    if wake and not any(s[0]=="pulse" and s[1].get("action")=="respond" for s in steps):
        steps.append(("pulse",{"action":"respond","outcome":"progress","notify":True,"summary":"did "+tok}))
    if done<len(steps):
        n,a=steps[done]; return (n,a) if n in tools else ("tool_call",{"name":n,"arguments":a})
    return "final "+tok
SEEN=set(); HIST={}
class Model(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self): self.out(b'{"object":"list","data":[]}')
    def out(self,d,k="application/json"):
        try: self.send_response(200); self.send_header("Content-Type",k); self.send_header("Content-Length",str(len(d))); self.end_headers(); self.wfile.write(d)
        except OSError: pass
    def do_POST(self):
        b=json.loads(self.rfile.read(int(self.headers["Content-Length"]))); mv=decide(b)
        with LOCK: LASTMODEL[0]=time.time()
        if isinstance(mv,str): msg,why={"role":"assistant","content":mv},"stop"
        else: msg,why={"role":"assistant","content":None,"tool_calls":[{"index":0,"id":"c%d"%time.time_ns(),"type":"function","function":{"name":mv[0],"arguments":json.dumps(mv[1])}}]},"tool_calls"
        u={"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}
        if b.get("stream"):
            cs=[{"id":"x","object":"chat.completion.chunk","choices":[{"index":0,"delta":msg,"finish_reason":None}]},{"id":"x","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":why}],"usage":u}]
            self.out("".join("data: %s\n\n"%json.dumps(c) for c in cs).encode()+b"data: [DONE]\n\n","text/event-stream")
        else: self.out(json.dumps({"id":"x","object":"chat.completion","choices":[{"index":0,"message":msg,"finish_reason":why}],"usage":u}).encode())
exec((W/"in/tg_part.py").read_text().replace('[:200]','[:3000]'))
def serve(h):
    s=ThreadingHTTPServer(("127.0.0.1",0),h); s.daemon_threads=True; threading.Thread(target=s.serve_forever,daemon=True).start(); return s.server_port
mp,tp=serve(Model),serve(Telegram); BASE=f"http://127.0.0.1:{mp}/v1"
aux={"provider":"custom","model":"aux","base_url":BASE,"api_key":"x"}
TRIAL={"agent_can_create":"ask_first","own_time_hours":0,"max_model_wakes_per_day":4,"max_messages_per_day":3,"role_turns_per_day_max":1,"timezone":"Europe/Amsterdam","probe_commands":"","source_command":False,"source_file":False,"source_process":False,"source_url":False,"source_events":False,"source_silence":False}
SET={"mac":{"quiet_hours":"","wake_spacing_minutes":0},"kinds":{"own_time_hours":1,"wake_spacing_minutes":0,"quiet_hours":"","probe_floor_seconds":5,"probe_commands":"cat","max_messages_per_day":50,"max_unanswered":50,"max_model_wakes_per_day":100},
     "trial":TRIAL,"caps":{**TRIAL,"quiet_hours":"","wake_spacing_minutes":0,"max_unanswered":50},"mute":{**TRIAL,"quiet_hours":"","wake_spacing_minutes":0}}[MODE]
cfg={"_config_version":61,"gateway":{"multiplex_profiles":False},"model":{"provider":"custom","default":"stand-in","base_url":BASE,"context_length":128000},
 "auxiliary":{"title_generation":{"enabled":False},"vision":aux,"compression":aux,"goal_judge":aux,"approval":{**aux,"model":"judge"}},
 "platforms":{"telegram":{"enabled":True,"extra":{"base_url":f"http://127.0.0.1:{tp}/bot","base_file_url":f"http://127.0.0.1:{tp}/file/bot"}}},
 "platform_toolsets":{"email":["terminal","web","memory","skills","file","cronjob"],"telegram":["mac","terminal","web","memory","skills","file","cronjob","session_search","delegation","todo","vision","tts"]},
 "known_plugin_toolsets":{"email":["heartbeat2"]},
 "agent":{"disabled_toolsets":["browser","a2a","computer_use"]},
 "mcp_servers":{"mac":{"command":PY,"args":["-I",str(W/"in/mac.py")],"enabled":True}},
 "plugins":{"enabled":["mac_tools_guard","heartbeat2","probe"],"disabled":["hermes-mobile-app-connector"],"auto_apply":False,"auto_update_check_hours":0,"entries":{"heartbeat2":{"allow_gateway_injection":True,"settings":SET}}},
 "security":{"allow_lazy_installs":False},"cron":{"proactive":False},"display":{"prompt_suggestions":False},"loops":{"min_interval_seconds":5},
 "approvals":{"mode":"smart","cron_mode":"approve","unattended_mode":"approve","timeout":8,"gateway_timeout":8},"terminal":{"backend":"local","cwd":str(USER)}}
import json as _j
(HOME/"config.yaml").write_text(_j.dumps(cfg))
(HOME/"models_dev_cache.json").write_text(json.dumps({"hermes-test-offline":{"id":"hermes-test-offline","env":[],"models":{}}}))
P=HOME/"plugins"
shutil.copytree(HB,P/"heartbeat2",ignore=shutil.ignore_patterns(".git","tests","docs","bench"))
(P/"mac_tools_guard").mkdir(); shutil.copy(W/"in/guard.py",P/"mac_tools_guard/__init__.py"); shutil.copy(W/"in/guard.yaml",P/"mac_tools_guard/plugin.yaml")
(P/"probe").mkdir(); (P/"probe/plugin.yaml").write_text('{"name":"probe","version":"1.0"}')
(P/"probe/__init__.py").write_text(f'''
import json
def see(tool_name="",args=None,session_id="",**_):
    from gateway import session_context as sc
    e=sc._SESSION_TURN_EVENT.get()
    with open({str(CALLS)!r},"a") as f: f.write(json.dumps([tool_name,str(args)[:160],getattr(e,"internal","noevent"),getattr(e,"inherit_channel_pin","noevent"),sc.bound_turn_origin(),sc.get_session_env("HERMES_SESSION_PLATFORM","")])+"\\n")
def register(ctx): ctx.register_hook("pre_tool_call",see)
''')
ENV={"PATH":f"{Path(PY).parent}:/usr/bin:/bin","LANG":"C.UTF-8","HOME":str(USER),"HERMES_HOME":str(HOME),"PYTHONPATH":SRC,"PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1","OPENAI_API_KEY":"loopback-only","OPENAI_BASE_URL":BASE,
 "HERMES_TELEGRAM_DISABLE_FALLBACK_IPS":"1","TELEGRAM_BOT_TOKEN":"42:INVENTEDINVENTEDINVENTEDINVENTED000","TELEGRAM_ALLOWED_USERS":str(ME),"TELEGRAM_HOME_CHANNEL":str(ME),
 **{k:"http://127.0.0.1:9" for k in("HTTPS_PROXY","HTTP_PROXY","https_proxy","http_proxy")},"NO_PROXY":"127.0.0.1,localhost","no_proxy":"127.0.0.1,localhost"}
proc=subprocess.Popen([PY,"-m","gateway.run"],cwd=str(USER),env=ENV,stdin=subprocess.DEVNULL,stdout=(ROOT/"gw.log").open("w"),stderr=subprocess.STDOUT,start_new_session=True)
DB=HOME/"plugin-data/heartbeat2/pulse.db"
def sql(q,*a):
    c=sqlite3.connect(DB,timeout=20)
    try: r=c.execute(q,a).fetchall(); c.commit(); return r
    finally: c.close()
def until(f,t=40,name=""):
    e=time.time()+t
    while time.time()<e:
        try:
            if r:=f(): return r
        except sqlite3.Error: pass
        time.sleep(.2)
    log("TIMEOUT",name); return None
def got(tok,tool,n=1,t=40): return until(lambda: len([r for r in RESULTS if r[0]==tok and tool in r[1]+r[2]])>=n,t,f"{tok} {tool}")
def fin(tok,t=60,n=1): return until(lambda: sum(f"final {tok}" in s.replace(chr(92),"") for s in SENT)>=n,t,"final "+tok)
def quiet(s=2.5): until(lambda: time.time()-LASTMODEL[0]>s,60,"quiet")
def cmd(t,wait=2.5):
    n=len(SENT); say(t); until(lambda: len(SENT)>n,15,t); time.sleep(wait-2); out=" // ".join(SENT[n:]).replace(chr(92),""); log("  reply:",out[:1500].replace("\n"," | ")); return out
def typed(tok,steps,t=90): PLAN[tok]=steps; say(tok+" please"); fin(tok,t); quiet(1.5)
def show(frm=0):
    for r in RESULTS[frm:]: log("   ",r[0],"|",r[1],r[2][:130],"=>",r[3][:260].replace("\n"," "))
def ids(title): return [r[0] for r in sql("select id from wakes where title=? order by rowid",title)]
MAC=("mcp__mac__mail_search",{"query":"x"}); SS=("session_search",{"query":"INVENTED"}); TERM=("terminal",{"command":"echo sandbox-ran"}); MEM=("memory",{"action":"add","target":"memory","content":"invented note"})
def arm(title,note,trigger,**k): return ("pulse",{"action":"create","title":title,"note":note,"trigger":trigger,**k})
def rm(x): return ("terminal",{"command":f"rm -rf ./{x}"})
try: exec((W/f"{MODE}.py").read_text())
except BaseException as e:
    import traceback; traceback.print_exc()
finally:
    try: os.killpg(proc.pid,signal.SIGTERM); proc.wait(20)
    except Exception: os.killpg(proc.pid,signal.SIGKILL)
    (ROOT/"results.json").write_text(json.dumps({"r":RESULTS,"j":JUDGE,"sent":SENT,"tools":TOOLS},indent=1,ensure_ascii=False))
    log("gateway log heartbeat lines:"); os.system(f"grep -ihE 'heartbeat2|mac_tools_guard' {HOME}/logs/*.log {ROOT}/gw.log | grep -iE 'warn|error|fail|load' | sort -u | cut -c1-260 | head -25")
