"""R4: does a Docker network of forage's own, with its own firewall chain, reach the internet and nothing private?

Makes a small throwaway Lima VM on the Mac under a LIMA_HOME of its own, from the repository's own
sandbox.yaml.j2, runs r4c_vm.py in it, and deletes it. The live VM `sandbox` is not touched.
Run from the root of a checkout.
"""
import pathlib, re, subprocess, sys, time

here = pathlib.Path(__file__).parent
ROLE = pathlib.Path("bootstrap/roles/macos_node")
SSH = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=15", "localstack@192.168.2.32"]
HOME = "/Users/localstack/.lima-spike-forage"
LIMA = f"LIMA_HOME={HOME} /opt/nomad/lima-2.3.2/bin/limactl"
VM = "forage-net"


def mac(cmd, stdin=None, check=True, quiet=False):
    r = subprocess.run(SSH + [cmd], input=stdin, capture_output=True, text=True)
    if not quiet and r.stdout.strip():
        print(r.stdout.rstrip())
    if check and r.returncode:
        raise SystemExit(f"failed on the Mac: {cmd[:120]}\n{r.stderr[-1500:]}")
    return r


def swap(text, old, new):
    assert text.count(old) == 1, (text.count(old), old)
    return text.replace(old, new)


defaults = dict(re.findall(r'^(macos_node_\w+): "?([^"\n{]+)"?$', (ROLE / "defaults/main.yml").read_text(), re.M))
text = (ROLE / "templates/sandbox.yaml.j2").read_text()
text = text.replace("{{ '{{.User}}' }}", "{{.User}}")
text = re.sub(r"\{\{ (macos_node_\w+) \}\}", lambda m: defaults[m[1]], text)
# The live VM's socket on the Mac must not be taken over.
text = re.sub(r"portForwards:\n(  .*\n)+", "", text)
text = swap(text, "cpus: 12", "cpus: 4")
text = swap(text, "memory: 20GiB", "memory: 3GiB")
text = swap(text, "disk: 200GiB", "disk: 20GiB")
assert "/opt/nomad" not in text

old = re.search(r"sandbox-egress\.nft <<'EOF'\n(.*?)\n +EOF", text, re.S)[1]
old = re.sub(r"^      ", "", old, flags=re.M) + "\n"
new = swap(old, "  chain forward {", """  chain forage_fence {
    ct state established,related accept
    ip daddr { 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10, 169.254.0.0/16 } drop
    meta nfproto ipv6 drop
  }
  chain forward {""")
new = swap(new, 'iifname "ship0" jump ship_fence', 'iifname "ship0" jump ship_fence\n    iifname "forage0" jump forage_fence')
new = swap(new, '{ "lo", "docker0", "ship0" }', '{ "lo", "docker0", "ship0", "forage0" }')
new = swap(new, '{ "docker0", "ship0" }', '{ "docker0", "ship0", "forage0" }')
print("rules under test:\n" + new)

free = int(re.search(r"(\d+)%", mac("memory_pressure -Q", quiet=True).stdout)[1])
print(f"Mac memory free: {free}%")
if free < 35:
    raise SystemExit("too little memory on the Mac, not starting")
# Setting up a new VM can hang (spikes 8 and 9), so this run may find it started by hand from the same text.
ready = mac(f"grep -q READY {HOME}/log && cat {HOME}/vm.yaml", check=False, quiet=True).stdout
if ready and ready != text:
    raise SystemExit("the VM that is up was made from another configuration")
try:
    t = time.time()
    if not ready:
      mac(f"mkdir -m 700 {HOME} && cat > {HOME}/vm.yaml", stdin=text)
      mac(f"{LIMA} create --tty=false --name={VM} {HOME}/vm.yaml >{HOME}/log 2>&1 && "
        f"{LIMA} start --tty=false --timeout 20m {VM} >>{HOME}/log 2>&1 </dev/null || {{ grep -v orwarding {HOME}/log | tail -15; exit 1; }}")
    print(f"throwaway VM up after {time.time() - t:.0f} s, started by hand before: {bool(ready)}")
    code = f"OLD = {old!r}\nNEW = {new!r}\n" + (here / "r4c_vm.py").read_text()
    shell = f"{LIMA} shell --workdir /tmp {VM}"
    if mac("curl -s -m 3 http://127.0.0.1:13673/", check=False, quiet=True).stdout:
        raise SystemExit("something answers on the Mac's port already")
    first = subprocess.run(SSH + [f"{shell} sudo python3 -u -"], input=code, text=True).returncode
    t, answer = time.time(), ""
    while answer != "probe" and time.time() - t < 30:
        answer = mac("curl -s -m 3 http://127.0.0.1:13673/", check=False, quiet=True).stdout.strip()
        if answer != "probe":
            time.sleep(1)
    print(f"published port asked from the Mac: {answer or 'no answer'}, after {time.time() - t:.1f} s")
    print("the same port on the Mac's LAN address:", mac("curl -s -m 3 http://192.168.2.32:13673/", check=False, quiet=True).stdout.strip() or "no answer")
    if answer != "probe":
        mac(f"grep 13673 {HOME}/log {HOME}/{VM}/ha.stderr.log | tail -20; lsof -nP -iTCP:13673", check=False)
        mac(f"{shell} sudo sh -c 'ss -ltnp | grep 13673; iptables -t nat -S; iptables -S; curl -s -m 5 http://127.0.0.1:13673/'", check=False)
    code = 0 if first == 0 and answer == "probe" else 1
finally:
    mac(f"{LIMA} delete --force {VM} >/dev/null 2>&1; rm -rf {HOME}", check=False)
    print("left of the throwaway VM:", mac(f"ls -d {HOME}; pgrep -fl {VM}", check=False, quiet=True).stdout.strip() or "nothing")
    mac("/opt/nomad/lima-2.3.2/bin/limactl list")
sys.exit(code)
