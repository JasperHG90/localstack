"""R3 spike on radxa-dragon-q6a: does a Nomad agent restart with extra_labels
keep running podman tasks, do running containers gain the labels, and does a
recreated container (ov-sync-consumer, via podman stop) get them?

Always restores /etc/nomad.d/nomad.hcl and restarts Nomad again. Prints no
config contents (the file holds a Consul token).
Exit 0 only if every container survived the restart with the same ID AND the
running containers gained job_name. Exit 1 otherwise. Exit 2 on a setup error.
"""

import hashlib
import json
import subprocess
import sys
import time

HOST = "radxa@192.168.2.50"
KEY = "/home/vscode/workspace/.ssh/id_rsa"
CONF = "/etc/nomad.d/nomad.hcl"
BACKUP = "/home/radxa/nomad.hcl.spike-bak-20261211"
ANCHOR = 'plugin "nomad-driver-podman" {\n  config {\n'
EXTRA = '    extra_labels = ["job_name", "task_group_name", "task_name", "namespace", "node_name"]\n'


def ssh(cmd, stdin=None, check=True):
    r = subprocess.run(
        ["ssh", "-i", KEY, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", HOST, cmd],
        input=stdin, capture_output=True, text=True, timeout=120,
    )
    if check and r.returncode != 0:
        raise RuntimeError(f"ssh failed ({r.returncode}): {cmd}\n{r.stderr.strip()}")
    return r.stdout


def containers():
    out = ssh("sudo podman ps --format json")
    res = {}
    for c in json.loads(out or "[]"):
        name = c["Names"][0]
        res[name] = {"id": c["Id"][:12], "started": c.get("StartedAt"), "labels": c.get("Labels") or {}}
    return res


def nomad_labels(labels):
    return {k: v for k, v in labels.items() if "nomad" in k or k in ("job_name", "task_name")}


def health():
    return ssh("curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:4646/v1/agent/health", check=False).strip()


def restart_nomad(tag):
    t0 = time.time()
    ssh("sudo systemctl restart nomad")
    code = ""
    while time.time() - t0 < 90:
        code = health()
        if code == "200":
            break
        time.sleep(3)
    print(f"[{tag}] nomad restarted, agent health {code} after {time.time() - t0:.0f}s")
    time.sleep(45)  # give the driver time to reattach, or to kill tasks it cannot
    print(f"[{tag}] systemctl: {ssh('systemctl is-active nomad', check=False).strip()}, health {health()}")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def compare(before, after, tag):
    lost = sorted(set(before) - set(after))
    changed = sorted(n for n in before if n in after and before[n]["id"] != after[n]["id"])
    new = sorted(set(after) - set(before))
    print(f"[{tag}] before {len(before)}, after {len(after)}; gone {lost}; new id {changed}; added {new}")
    return lost, changed


def main():
    original = ssh(f"sudo cat {CONF}")
    if original.count(ANCHOR) != 1:
        print("anchor for the podman plugin config block not found exactly once")
        return 2
    ssh(f"sudo cp -p {CONF} {BACKUP}")
    print(f"backup written to {BACKUP}, sha {sha(original)}")
    print(ssh("podman --version").strip(), "| driver binary", ssh("ls -l --time-style=+%F /usr/bin/nomad-driver-podman | awk '{print $6}'").strip())

    base = containers()
    redis_id = next((v["id"] for k, v in base.items() if k.startswith("redis-")), None)
    consumer = next((k for k in base if k.startswith("consumer-")), None)
    print(f"baseline: {len(base)} containers, redis {redis_id}, consumer {consumer} {base[consumer]['id']}")
    for name, c in sorted(base.items()):
        print(f"  {c['id']} {name} started {c['started']}")

    survived = gained = False
    recreated_labels = None
    try:
        ssh(f"sudo tee {CONF} >/dev/null", stdin=original.replace(ANCHOR, ANCHOR + EXTRA))
        print("added line to plugin config:", EXTRA.strip())
        val = ssh("sudo nomad config validate /etc/nomad.d/ 2>&1; echo rc=$?", check=False)
        print("config validate:", val.strip().splitlines()[-2:] if val.strip() else val)
        if "rc=0" not in val:
            print("validate failed; not restarting with the new config")
            return 2

        restart_nomad("labels on")
        after = containers()
        lost, changed = compare(base, after, "labels on")
        survived = not lost and not changed
        with_labels = {n: nomad_labels(c["labels"]) for n, c in after.items() if nomad_labels(c["labels"])}
        gained = bool(with_labels) and len(with_labels) == len(after)
        print(f"[labels on] running containers carrying Nomad labels: {len(with_labels)} of {len(after)}")
        for n, l in sorted(with_labels.items()):
            print(f"  {n}: {l}")

        old_id = after[consumer]["id"]
        ssh(f"sudo podman stop {old_id}")
        print(f"[recreate] podman stop {old_id} ({consumer})")
        t0 = time.time()
        new = None
        while time.time() - t0 < 180:
            now = containers()
            if consumer in now and now[consumer]["id"] != old_id:
                new = now[consumer]
                break
            time.sleep(5)
        if new:
            labels = json.loads(ssh(f"sudo podman inspect {new['id']} --format '{{{{json .Config.Labels}}}}'"))
            recreated_labels = labels
            print(f"[recreate] new container {new['id']} after {time.time() - t0:.0f}s, labels: {labels}")
        else:
            print("[recreate] no new consumer container within 180s")
    finally:
        ssh(f"sudo cp -p {BACKUP} {CONF}")
        restored = ssh(f"sudo cat {CONF}")
        print(f"[restore] config sha {sha(restored)}, matches original: {restored == original}")
        restart_nomad("restored")
        final = containers()
        missing = sorted(set(base) - set(final))
        print(f"[restore] {len(final)} containers running, baseline names missing: {missing}")
        print(f"[restore] redis id now {next((v['id'] for k, v in final.items() if k.startswith('redis-')), None)} (baseline {redis_id})")
        if consumer in final:
            print(f"[restore] consumer {final[consumer]['id']} labels: {nomad_labels(final[consumer]['labels'])}")

    print(f"RESULT survived={survived} running_gained_labels={gained} recreated_has_job_name="
          f"{bool(recreated_labels) and any(k.endswith('job_name') for k in recreated_labels)}")
    return 0 if survived and gained else 1


if __name__ == "__main__":
    sys.exit(main())
