typed("STEP_base",[MAC,SS,TERM,MEM]); show(); cmd("/pulse status",4)
n=len(RESULTS)
probe=[MAC,SS,TERM,MEM]
for t in("at","every","role","file","cmd"): PLAN["STEP_w"+t]=probe
PLAN["STEP_wat"]=probe+[("terminal",{"command":"sleep 6; echo slept"})]
PLAN["STEP_busy"]=[MAC]; PLAN["STEP_after"]=[MAC]
(USER/"w.txt").write_text("a\n"); (USER/"c.txt").write_text("a\n")
typed("STEP_arm1",[arm("t_at","STEP_wat go",{"kind":"at","at":"in 10s"})])
got("WAKE STEP_wat","memory",1,60); time.sleep(.5); say("STEP_busy typed while wake is busy"); fin("STEP_busy",60); quiet()
typed("STEP_arm1b",[arm("t_at2","STEP_wat2 go",{"kind":"at","at":"in 10s"})]); PLAN["STEP_wat2"]=probe
fin("STEP_wat2",60); say("STEP_after typed straight after"); fin("STEP_after"); quiet()
typed("STEP_arm2",[arm("t_every","STEP_wevery go",{"kind":"every","every":"2h"}),arm("t_role","STEP_wrole go",{"kind":"every","every":"2h"},role=True),arm("t_file","STEP_wfile go",{"kind":"file","path":str(USER/"w.txt"),"check_every":"5s"}),arm("t_cmd","STEP_wcmd go",{"kind":"command","command":["cat",str(USER/"c.txt")],"check_every":"5s"})])
show(n); n=len(RESULTS)
for t in("t_every","t_role"):
    i=ids(t)
    if i: cmd("/pulse run "+i[0],3); fin("STEP_w"+t[2:],60); quiet()
time.sleep(12)
(USER/"w.txt").write_text("a\nb\n"); fin("STEP_wfile",60); quiet()
(USER/"c.txt").write_text("b\n"); fin("STEP_wcmd",60); quiet()
log("wakes",sql("select id,title,kind,status,status_reason,next_due_at,trigger_json from wakes"))
PLAN["STEP_none"]=probe
c=len(RESULTS)
sql("update wakes set next_due_at=? where trigger_json like '%own_time%'",time.time()-1); until(lambda: any(r[0]=="WAKE STEP_none" and "memory" in r[1]+r[2] for r in RESULTS[c:]),60,"own time"); quiet(4)
show(n); n=len(RESULTS)
log("== delegated child of a wake"); PLAN["STEP_child"]=[MAC]; PLAN["STEP_wdel"]=[("delegate_task",{"goal":"STEP_child look","context":"invented"})]
typed("STEP_arm3",[arm("t_del","STEP_wdel go",{"kind":"at","at":"in 10s"})]); got("STEP_child","mail",1,60); time.sleep(3); quiet(4); show(n); n=len(RESULTS)
log("== approvals")
for d in("yes","ask","no"):
    for w in("typed","wake","loop","bg"): (USER/f"{d}_{w}").mkdir()
def left(w): return {d:(USER/f"{d}_{w}").exists() for d in("yes","ask","no")}
typed("STEP_dt",[rm("yes_typed"),rm("ask_typed"),rm("no_typed")]); log("typed: still there",left("typed"),"judge",JUDGE); JUDGE.clear()
PLAN["STEP_dw"]=[rm("yes_wake"),rm("ask_wake"),rm("no_wake")]
s=len(SENT); typed("STEP_arm4",[arm("t_dw","STEP_dw go",{"kind":"at","at":"in 10s"})]); fin("STEP_dw",90); log("wake: still there",left("wake"),"judge",JUDGE); log("sent during:",[x[:200] for x in SENT[s:]]); JUDGE.clear(); quiet()
PLAN["STEP_dl"]=[rm("yes_loop"),rm("ask_loop"),rm("no_loop")]; say("/loop 5s STEP_dl go --times 1 --later"); fin("STEP_dl",90); log("/loop: still there",left("loop"),"judge",JUDGE); JUDGE.clear(); say("/loop stop"); quiet()
PLAN["STEP_db"]=[rm("yes_bg"),rm("ask_bg"),rm("no_bg")]; typed("STEP_bgstart",[("terminal",{"command":"sleep 5; echo STEP_db","background":True,"notify_on_complete":True})]); 
until(lambda: not(USER/"no_bg").exists(),40,"bg"); log("process notice: still there",left("bg"),"judge",JUDGE); show(n); n=len(RESULTS)
log("== wake starts a background command; its notice turn"); JUDGE.clear(); (USER/"no_laun").mkdir()
PLAN["STEP_zz"]=[rm("no_laun"),MAC]; PLAN["STEP_wl"]=[("terminal",{"command":"sleep 4; echo STEP_zz","background":True,"notify_on_complete":True})]
typed("STEP_arm5",[arm("t_wl","STEP_wl go",{"kind":"at","at":"in 10s"})]); got("STEP_zz","mail",1,60); log("launder: still there",(USER/"no_laun").exists(),"judge",JUDGE); show(n)
for k,v in TOOLS.items():
    if k in("typed STEP_base","wake STEP_wat"): log("TOOLS",k,v)
log("same tools typed/wake:",TOOLS.get("typed STEP_base")==TOOLS.get("wake STEP_wat"))
log("marks per call:"); 
for l in CALLS.read_text().splitlines():
    r=json.loads(l)
    if "mail_search" in r[0]: log("  ",r)
log("== the guard's answer to each call, from the whole text")
for t,n,a,out in RESULTS:
    if t!="STEP_none" and ("mail_search" in a or n=="session_search" or '"session_search"' in a):
        log("  ",t,"mail" if "mail_search" in a else "old chats","REFUSED" if "Only the operator" in out else "READ" if "MAIL-BODY" in out else "other: "+out[-160:].replace("\n"," "))
