import sys,re,subprocess
from pathlib import Path
sys.path.insert(0,sys.argv[1]+'/scripts')
import loop_board_sync as L
led=Path(sys.argv[2]); T=L.read_tickets(led)
B={s:L.issue_body(led,'JasperHG90/localstack',t) for s,t in T.items()}
print('rendered',len(B),'of',len(T)); print('longest body',max(map(len,B.values())),'(limit 65536)')
print('bodies with an email',sum(bool(re.search(r'[\w.]+@(<!-- -->)?[\w-]+\.\w+',b)) for b in B.values()))
print('bodies with a live @',sum('@' in b.replace('@<!-- -->','') for b in B.values()))
bad=[u for b in B.values() for u in re.findall(r'blob/loop-state/([^)]+)',b) if not (led/u).is_file()]; print('dead file links',len(bad))
for h in('Result','Files','Reviews','Spikes','Judgements'): print(h,sum(f'### {h}' in b for b in B.values()),end='; ')
print()
shas=set(re.findall(r'/commit/(\w+)', '\n'.join(B.values()))); main=set(subprocess.check_output(['git','rev-list','origin/main'],text=True).split())
print('commit links',len(shas),'not on main',len(shas-main))
if len(sys.argv)>3: print(*(B[s] for s in sys.argv[3:]),sep='\n=======\n')
