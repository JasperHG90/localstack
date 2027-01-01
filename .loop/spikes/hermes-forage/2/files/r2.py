# R2: memory of forage idle, after one search, and with 4 searches and 2 browser pages at once.
import threading

CG = pathlib.Path("/sys/fs/cgroup/system.slice")


def mem(cid):
    d = CG / f"docker-{cid}.scope"
    stat = dict(l.split() for l in (d / "memory.stat").read_text().splitlines())
    cur = int((d / "memory.current").read_text())
    cache = int(stat["inactive_file"]) + int(stat["active_file"])
    return {"total": cur / 2**20, "used": (cur - cache) / 2**20,
            "peak_total": int((d / "memory.peak").read_text()) / 2**20,
            "max": (d / "memory.max").read_text().strip(),
            "events": (d / "memory.events").read_text().split()}


def fmt(m):
    return f"used {m['used']:.0f} MB, with file cache {m['total']:.0f} MB, peak with cache {m['peak_total']:.0f} MB"


print("image on disk:", docker("images", "--format", "{{.Size}}", IMAGE.split("@")[0]),
      "| uncompressed size from inspect:", int(docker("image", "inspect", "--format", "{{.Size}}", IMAGE)) // 10**6, "MB")
print("neighbours now:")
neighbours = 0
for line in docker("ps", "--no-trunc", "--format", "{{.ID}} {{.Names}} {{.Status}}").splitlines():
    cid, rest = line.split(" ", 1)
    m = mem(cid)
    neighbours += m["used"]
    job = docker("inspect", "--format", "{{.HostConfig.NetworkMode}}", cid)
    print(f"  {rest} network={job} limit={m['max']} {fmt(m)}")

start()
cid = docker("inspect", "--format", "{{.Id}}", NAME)
samples, phase, done = [], "boot", False


def sampler():
    while not done:
        try:
            samples.append((phase, mem(cid)["used"]))
        except OSError:
            pass
        time.sleep(0.25)


threading.Thread(target=sampler, daemon=True).start()
time.sleep(15)
phase = "idle"; time.sleep(5); print("idle:", fmt(mem(cid)))
results = []
phase = "one search"
results.append(search("history of the bicycle", "en")); show(results[0], "one search")
phase = "after one search"; time.sleep(10); print("10 s after it:", fmt(mem(cid)))
phase = "4 searches and 2 pages"
QS = [("how to prune an apple tree", "en"), ("beste fietsroutes Veluwe", "nl"),
      ("python asyncio tutorial", "en"), ("recept erwtensoep", "nl")]
PAGES = ["https://en.wikipedia.org/wiki/Bicycle", "https://quotes.toscrape.com/js/"]
t = time.time()
with concurrent.futures.ThreadPoolExecutor(6) as ex:
    fs = [ex.submit(search, *q) for q in QS]
    fp = [ex.submit(post, "/extract", {"urls": [u], "force_render": True}) for u in PAGES]
    rs = [f.result() for f in fs]
    ps = [f.result() for f in fp]
print(f"all six done after {time.time() - t:.1f} s")
for q, r in zip(QS, rs):
    show(r, "  search " + q[0])
for u, r in zip(PAGES, ps):
    d = (r.get("data") or [{}])[0]
    print(f"  page {u}: {d.get('method')}, {len(d.get('content') or '')} chars, {r['_s']:.1f} s", d.get("error") or r.get("error") or "")
results += rs
phase = "after all"; time.sleep(15); print("15 s after all:", fmt(mem(cid)))
phase = "idle again"; time.sleep(140); print("155 s after all:", fmt(mem(cid)))
done = True
peaks = {}
for p, v in samples:
    peaks[p] = max(peaks.get(p, 0), v)
for p, v in peaks.items():
    print(f"highest used in phase '{p}': {v:.0f} MB")
last = mem(cid)
print("memory events:", last["events"], "| OOM killed:", docker("inspect", "--format", "{{.State.OOMKilled}}", NAME))
print("result pages asked, and failures:", renders(results))
top = max(peaks.values())
total = int(open("/proc/meminfo").readline().split()[1]) // 1024
print(f"VM {total} MB = neighbours now {neighbours:.0f} + forage peak {top:.0f} + 2048 reserve + {total - neighbours - top - 2048:.0f} left")
answered = all((r.get("data") or {}).get("web") for r in results) and all((r.get("data") or [{}])[0].get("content") for r in ps)
ev = dict(zip(last["events"][::2], last["events"][1::2]))
print("all answered:", answered)
sys.exit(0 if top < 1900 and ev["oom_kill"] == "0" and answered and total - neighbours - top - 2048 > 0 else 1)
