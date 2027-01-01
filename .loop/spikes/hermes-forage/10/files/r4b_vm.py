import json, os, pathlib, subprocess, sys, time

RULES = pathlib.Path("/etc/nftables.d/sandbox-egress.nft")
IMAGE = "python:3.12-alpine"
SERVE = ("import http.server, sys\n"
         "class H(http.server.BaseHTTPRequestHandler):\n"
         "    def do_GET(s): s.send_response(200); s.end_headers(); s.wfile.write(sys.argv[1].encode())\n"
         "    def log_message(s, *a): pass\n"
         "http.server.ThreadingHTTPServer(('0.0.0.0', int(sys.argv[2])), H).serve_forever()\n")
PROBE = '''
import json, socket, sys
out = {}
for a in sys.argv[1:]:
    h, p = a.rsplit(":", 1)
    try:
        socket.create_connection((h, int(p)), 4).close(); out[a] = "OPEN"
    except socket.gaierror: out[a] = "no DNS"
    except TimeoutError: out[a] = "dropped"
    except OSError as e: out[a] = "refused: " + str(e.strerror or e)
print(json.dumps(out))
'''


def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"{cmd[:120]}: {r.stderr[-600:]}")
    return r.stdout.strip()


def docker(*a):
    r = subprocess.run(["docker", *a], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"docker {a[:4]}: {r.stderr[-600:]}")
    return r.stdout.strip()


def ip(name):
    return docker("inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", name)


def spawn(cmd):
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def stand_ins():
    """A listener on the VM itself, and one behind a link that owns the metadata address and a 10.x one."""
    spawn([sys.executable, "-c", SERVE, "vm", "8099"])
    sh("ip netns add fake; ip link add vfake type veth peer name vpeer netns fake; ip addr add 10.99.0.1/30 dev vfake; ip link set vfake up;"
       "ip -n fake addr add 10.99.0.2/30 dev vpeer; ip -n fake addr add 169.254.169.254/32 dev vpeer; ip -n fake link set vpeer up; ip -n fake link set lo up;"
       "ip -n fake route add default via 10.99.0.1; ip route add 169.254.169.254/32 via 10.99.0.2")
    spawn(["ip", "netns", "exec", "fake", sys.executable, "-c", SERVE, "fake", "80"])
    time.sleep(2)


# As hermes-ship-runtime.hcl does it: Docker's own resolver does not answer under gVisor.
RESOLV = "echo nameserver 1.1.1.1 > /etc/resolv.conf && "


def run(name, *opts, own_dns=False):
    docker("run", "-d", "--name", name, "--restart", "always", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
           *opts, IMAGE, "sh", "-c", (RESOLV if own_dns else "") + 'exec python -c "$0" "$@"', SERVE, name, "8000")


def targets():
    vm = json.loads(sh("ip -j -4 addr show dev eth0"))[0]["addr_info"][0]["local"]
    gateway = docker("network", "inspect", "forage", "--format", "{{(index .IPAM.Config 0).Gateway}}")
    return {"example.com:443": "internet, by name", "1.1.1.1:443": "internet, by address",
            "192.168.5.2:1934": "Hermes's OpenViking proxy", "192.168.5.2:1936": "Hermes's push proxy",
            "192.168.5.2:22": "the Mac's ssh",
            f"{ip('on-docker0')}:8000": "a container on docker0", f"{ip('on-ship0')}:8000": "a container on ship0",
            f"{vm}:8099": "the VM", f"{gateway}:8099": "the VM, at the network's gateway",
            "192.168.2.30:4646": "the lab's Nomad", "192.168.2.32:22": "the Mac's LAN address",
            "169.254.169.254:80": "metadata address (stand-in)", "10.99.0.2:80": "a 10.x address (stand-in)"}


def check(label, who="probe"):
    t = targets()
    got = json.loads(docker("exec", who, "python", "-c", PROBE, *t))
    print(f"\n-- {label}")
    for a, what in t.items():
        print(f"   {got[a]:<10} {a:<24} {what}")
    return got


def published():
    return sh("curl -s -m 8 http://127.0.0.1:13673/", check=False) or "no answer"


def good(got):
    return all((v == "OPEN") == (a in ("example.com:443", "1.1.1.1:443")) and (v in ("OPEN", "dropped")) for a, v in got.items())


fine = []
if STAGE == "all":
    assert sh("nft list table inet sandbox_egress").count("forage0") == 0
    print("Docker", docker("version", "--format", "{{.Server.Version}}"), "| default runtime", docker("info", "--format", "{{.DefaultRuntime}}"))
    docker("pull", "-q", IMAGE)
    docker("network", "create", "--opt", "com.docker.network.bridge.name=forage0", "forage")
    run("on-docker0")
    run("on-ship0", "--network", "ship")
    run("probe", "--network", "forage", "-p", "127.0.0.1:13673:8000", own_dns=True)
    run("plain", "--network", "forage")
    stand_ins()
    time.sleep(4)
    print("probe's kernel:", docker("exec", "probe", "cat", "/proc/version")[:40], "| resolv.conf:", docker("exec", "probe", "cat", "/etc/resolv.conf").replace("\n", " ; ")[:200])
    check("the network added, today's rules (none for it)")
    print("   published port asked from the VM:", published())
    print("   a container without its own resolv.conf:", docker("exec", "plain", "python", "-c", PROBE, "example.com:443", "1.1.1.1:443"))
    docker("rm", "-f", "plain")
    RULES.write_text(NEW)
    sh(f"nft -f {RULES}")
    got = check("the new rules, loaded without a restart")
    print("   published port asked from the VM:", published())
    fine += [good(got), published() == "probe"]
    # Docker itself keeps its networks apart. Open that up, so the last two rounds show our rules alone.
    sh("iptables -P FORWARD ACCEPT; iptables -F FORWARD; iptables -t raw -F PREROUTING")
    alone = check("the new rules, with Docker's own separation off")
    fine.append(good(alone))
    sh("nft delete table inet sandbox_egress")
    bare = check("no rules, with Docker's own separation off")
    fine.append(all(v == "OPEN" for v in bare.values()))
    sh(f"nft -f {RULES}")
    print("\nexit checks (new rules good, port answers, good without Docker's separation, everything open without rules):", fine)
    docker("restart", "probe")
else:
    for _ in range(30):
        if sh("docker ps --format '{{.Names}}'", check=False).count("\n") >= 2:
            break
        time.sleep(2)
    stand_ins()
    time.sleep(3)
    print("rules for forage0 after the restart:", sh("nft list table inet sandbox_egress").count("forage0"), "mentions")
    got = check("the new rules, after a restart of the VM")
    print("   published port asked from the VM:", published())
    fine += [good(got), published() == "probe"]
sys.exit(0 if all(fine) else 1)
