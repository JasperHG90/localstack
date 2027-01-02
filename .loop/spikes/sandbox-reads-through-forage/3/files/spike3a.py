import re,subprocess,sys,os
t=subprocess.run(["sed","/^cache:/,/^[a-z]/s/^  enabled: .*/  enabled: false/","/etc/forage/config.yaml"],capture_output=True,text=True,check=True).stdout
open("/dev/shm/spike-cache.yaml","w").write(t)
sys.path.insert(0,"/srv/forage")
from app import config as c
load=next(getattr(c,n) for n in ("load_config","load","get_config") if hasattr(c,n))
try:
    for p in ("/etc/forage/config.yaml","/dev/shm/spike-cache.yaml"):
        k=load(p).cache; print(p,"cache",k.enabled,"extract",k.extract.enabled,"search",k.search.enabled)
finally: os.remove("/dev/shm/spike-cache.yaml")
sys.exit(k.enabled)
