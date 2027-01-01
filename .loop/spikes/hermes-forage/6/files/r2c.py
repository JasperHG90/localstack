# R2 at 4 GB: five heavy pages in the browser at once, in one request and in five; then ten pages,
# and the load that was killed at 2 GB. Each load gets a fresh container.
import threading

PAGES = ["https://www.theguardian.com/international", "https://www.bbc.com/news", "https://www.theverge.com/",
         "https://www.nasa.gov/", "https://en.wikipedia.org/wiki/List_of_Unicode_characters"]
MORE = ["https://nos.nl/", "https://github.com/torvalds/linux", "https://www.ikea.com/nl/nl/",
        "https://www.nationalgeographic.com/", "https://en.wikipedia.org/wiki/World_War_II"]
QS = [("how to prune an apple tree", "en"), ("beste fietsroutes Veluwe", "nl"),
      ("python asyncio tutorial", "en"), ("recept erwtensoep", "nl")]


def extract(urls):
    r = post("/extract", {"urls": urls, "force_render": True, "timeout": 60})
    docs = r.get("data") or [{"url": u, "error": r.get("error")} for u in urls]
    for d in docs:
        print(f"    {d.get('url')}: {d.get('method')}, {len(d.get('content') or '')} chars", (d.get("error") or "")[:120])
    return [str(d.get("method")).startswith("browser") and bool(d.get("content")) for d in docs]


def load(name, jobs):
    remove()
    print(f"\n== {name}")
    start("4g")
    cid = docker("inspect", "--format", "{{.Id}}", NAME)
    d = pathlib.Path(f"/sys/fs/cgroup/system.slice/docker-{cid}.scope")
    print("limit:", (d / "memory.max").read_text().strip())
    samples, done = [], threading.Event()

    def sampler():
        while not done.is_set():
            try:
                s = dict(l.split() for l in (d / "memory.stat").read_text().splitlines())
                cache = int(s["inactive_file"]) + int(s["active_file"])
                samples.append(((int((d / "memory.current").read_text()) - cache) >> 20,
                                int((d / "memory.peak").read_text()) >> 20, int((d / "pids.current").read_text())))
            except OSError:
                pass
            time.sleep(0.2)

    time.sleep(8)
    threading.Thread(target=sampler, daemon=True).start()
    t = time.time()
    with concurrent.futures.ThreadPoolExecutor(12) as ex:
        out = [f.result() for f in [ex.submit(j) for j in jobs]]
    took = time.time() - t
    state = docker("inspect", "--format", "{{.State.Running}} {{.State.OOMKilled}}", NAME).split()
    alive = state == ["true", "false"]
    try:
        m = urllib.request.urlopen(URL + "/metrics", timeout=5).read().decode()
        for l in m.splitlines():
            if re.match(r"\w*browser_renders_total", l):
                print("    metric:", l)
    except OSError as e:
        print("    no metrics:", e)
    done.set()
    print(f"{name}: {took:.1f} s, killed: {not alive}, peak used {max(s[0] for s in samples)} MB, "
          f"peak with file cache {max(s[1] for s in samples)} MB, most tasks {max(s[2] for s in samples)}")
    return alive, out


ok = []
for name, jobs in (("5 pages in one request", [lambda: extract(PAGES)]),
                   ("5 pages in five requests", [lambda u=u: extract([u]) for u in PAGES])):
    alive, out = load(name, jobs)
    good = sum(out, [])
    print(f"pages the browser rendered: {sum(good)} of {len(good)}")
    ok.append(alive and all(good))
alive, out = load("10 pages in ten requests", [lambda u=u: extract([u]) for u in PAGES + MORE])
print(f"pages the browser rendered: {sum(sum(out, []))} of 10")
found = []


def one(q):
    r = search(*q)
    show(r, "    search " + q[0])
    found.append(r)
    return [bool((r.get("data") or {}).get("web"))]


load("4 searches and 2 pages", [lambda q=q: one(q) for q in QS] + [lambda u=u: extract([u]) for u in
     ("https://en.wikipedia.org/wiki/Bicycle", "https://quotes.toscrape.com/js/")])
print("result pages asked, and failures:", renders(found))
sys.exit(0 if all(ok) else 1)
