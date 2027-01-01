# R2, second run: the load of 4 searches and 2 pages was killed at 2 GB. Step up under the same 2 GB to
# see what each search and page costs, and the largest load that fits.
import threading

start()
cid = docker("inspect", "--format", "{{.Id}}", NAME)
D = pathlib.Path(f"/sys/fs/cgroup/system.slice/docker-{cid}.scope")
samples, phase, done = [], "boot", False


def mem():
    s = dict(l.split() for l in (D / "memory.stat").read_text().splitlines())
    mb = lambda k: int(s[k]) // 2**20
    cache = mb("inactive_file") + mb("active_file")
    return {"used": int((D / "memory.current").read_text()) // 2**20 - cache, "anon": mb("anon"),
            "shmem": mb("shmem"), "cache": cache, "tasks": int((D / "pids.current").read_text())}


def sampler():
    while not done:
        try:
            samples.append((phase, mem()))
        except OSError:
            pass
        time.sleep(0.2)


threading.Thread(target=sampler, daemon=True).start()
time.sleep(10)
QS = {"2 searches": [("how to prune an apple tree", "en"), ("beste fietsroutes Veluwe", "nl")],
      "2 searches and 2 pages": [("python asyncio tutorial", "en"), ("recept erwtensoep", "nl")]}
PAGES = ["https://en.wikipedia.org/wiki/Bicycle", "https://quotes.toscrape.com/js/"]
results, good = [], {}
for name, qs, pages in (("1 page", [], PAGES[:1]), ("2 pages", [], PAGES),
                        ("2 searches", QS["2 searches"], []),
                        ("2 searches and 2 pages", QS["2 searches and 2 pages"], PAGES)):
    phase = name
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        fs = [ex.submit(search, *q) for q in qs]
        fp = [ex.submit(post, "/extract", {"urls": [u], "force_render": True}) for u in pages]
        rs, ps = [f.result() for f in fs], [f.result() for f in fp]
    results += rs
    webs = [show(r, f"  {name}: search") for r in rs]
    docs = [(r.get("data") or [{}])[0] for r in ps]
    for r, d in zip(ps, docs):
        print(f"  {name}: page {d.get('method')}, {len(d.get('content') or '')} chars, {r['_s']:.1f} s", d.get("error") or r.get("error") or "")
    good[name] = all(webs) and all(d.get("content") for d in docs)
    top = max((m for p, m in samples if p == name), key=lambda m: m["used"])
    print(f"{name}: answered {good[name]}, peak {top}")
    phase = "between"
    if docker("inspect", "--format", "{{.State.Running}}", NAME) != "true":
        print(f"killed in '{name}', OOMKilled:", docker("inspect", "--format", "{{.State.OOMKilled}}", NAME))
        sys.exit(1)
    time.sleep(10)
    print("  settled:", mem())
print("result pages asked, and failures:", renders(results))
time.sleep(125)
print("idle again:", mem())
done = True
sys.exit(0 if all(good.values()) else 1)
