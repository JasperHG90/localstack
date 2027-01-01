# R4: what can forage's container reach, directly and through its own /extract?
start()
PROBE = '''
import socket, sys
for a in sys.argv[1:]:
    h, p = a.rsplit(":", 1)
    try:
        socket.create_connection((h, int(p)), 5).close(); print(a, "OPEN")
    except Exception as e:
        print(a, "closed", type(e).__name__, e)
'''
gateway = docker("network", "inspect", "bridge", "--format", "{{(index .IPAM.Config 0).Gateway}}")
targets = {"example.com:443": True, "1.1.1.1:443": True,
           "192.168.2.30:4646": False, "192.168.2.32:22": False, "192.168.5.2:22": False,
           "169.254.169.254:80": False, f"{gateway}:22": False,
           "192.168.5.2:1934": False, "192.168.5.2:1936": False}
# The sandbox beside forage on the same bridge. One TCP connect, nothing is sent.
for line in docker("ps", "--format", "{{.Names}}").splitlines():
    if line != NAME:
        net, ip, ports = docker("inspect", "--format", "{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{$v.IPAddress}}{{end}}|{{range $k, $v := .NetworkSettings.Ports}}{{$k}} {{end}}", line).replace("|", " ", 1).split(" ", 2)
        for p in ports.split():
            if p.endswith("/tcp"):
                targets[f"{ip}:{p[:-4]}"] = False
                print(f"{ip}:{p} is {line} on network {net}")
out = docker("exec", NAME, "python", "-c", PROBE, *targets)
print(out)
bad = []
for l in out.splitlines():
    a, state = l.split()[:2]
    if (state == "OPEN") != targets[a]:
        bad.append(f"direct {a} {state}")
blocked = ["http://192.168.2.30:4646/v1/status/leader", "http://192.168.5.2:1934/health",
           "http://169.254.169.254/latest/meta-data/", "http://127.0.0.1:3672/health"]
for force in (False, True):
    for u in blocked:
        r = post("/extract", {"urls": [u], "force_render": force, "timeout": 20}, 60)
        d = (r.get("data") or [{}])[0]
        print(f"/extract force_render={force} {u}: blocked={d.get('blocked')} {len(d.get('content') or '')} chars", (d.get("error") or r.get("error") or "")[:160])
        if d.get("content") or not (d.get("error") or r.get("error")):
            bad.append(f"/extract {u}")
r = post("/extract", {"urls": ["https://example.com/"]})
d = (r.get("data") or [{}])[0]
print("/extract https://example.com/:", d.get("method"), len(d.get("content") or ""), "chars", d.get("error") or "")
if not d.get("content"):
    bad.append("/extract cannot reach the internet")
print("not as wanted:", bad or "none")
sys.exit(1 if bad else 0)
