import sys,re,subprocess,json,concurrent.futures as cf
from pathlib import Path
sys.path.insert(0,sys.argv[1]+'/scripts')
import loop_board_sync as L
led=Path(sys.argv[2]); T=L.read_tickets(led); B={s:L.issue_body(led,'JasperHG90/localstack',t) for s,t in T.items()}
for s,b in B.items():
    for m in re.finditer(r'[\w.]+@(<!-- -->)?[\w-]+\.\w+',b): print('email-like:',s,m[0])
main=set(subprocess.check_output(['git','rev-list','origin/main'],text=True).split())
off={}
for s,b in B.items():
    for h in re.findall(r'/commit/(\w+)',b):
        if h not in main: off[s]=h
def ok(h): return subprocess.run(['gh','api',f'repos/JasperHG90/localstack/commits/{h}','--silent'],capture_output=True).returncode==0
with cf.ThreadPoolExecutor(8) as ex: res=dict(zip(off,ex.map(ok,off.values())))
print('off main',len(off),'on GitHub anyway',sum(res.values()))
miss=[s for s in off if not res[s]]
print('land shas among missing',sum(1 for s in miss if any(e['kind']=='land' for e in L._events(led,s,'lifecycle'))))
print('missing but ticket commit on main',sum(T[s].commit in main for s in miss))
subj=lambda h:subprocess.run(['git','log','-1','--format=%h %cd %s','--date=short',h],capture_output=True,text=True).stdout.strip() or 'not in local git'
for s in miss[:5]: print(s,'|',subj(off[s])[:110])
tr=subprocess.check_output(['git','log','origin/main','--format=%H%x09%(trailers:key=Loop-Ticket,valueonly,separator=%x2C)'],text=True)
by={}
for l in tr.splitlines():
    h,_,t=l.partition('\t')
    for x in t.split(','): 
        if x.strip(): by.setdefault(x.strip(),h)
print('missing found by Loop-Ticket trailer on main',sum(s in by for s in miss),'of',len(miss),'| all done tickets with trailer',sum(s in by for s,t in T.items() if t.stage=='done'),'of',sum(t.stage=='done' for t in T.values()))
print('no trailer:',[s for s in miss if s not in by][:12])
