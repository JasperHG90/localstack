"""What lock makes OpenViking 0.5.6 answer 409 during an ov-sync burst, and does a folder summary hold it?
Runs as lab/jasper (local OIDC) against a throwaway local OpenViking v0.5.6-3 with stub models.
The fake model server's chat delay stands in for a slow VLM, so each summary holds whatever it holds for that long.
Writes are the consumer's: POST content/write {uri, content, wait: true, timeout: 120}; images are
temp_upload plus POST resources {to: D/name, source_name, wait: true}; deletes are DELETE fs?wait=true.
Only invented file names under resources/lockspike/. Prints counts and timings only.

Part 1, scope probes: hold one operation open (chat delay 8 s), then fire single-shot requests at
paths near it and record which answer 409.
Part 2, bursts: N files written by a pool of P workers, retrying a 409 after 0.5 s, so the
time from first try to success is the lock wait. Same folder vs spread folders, no summary vs a
summary (a write, or a semantic reindex of the folder) already running.
Exit 0 when it ran; the numbers are the result."""
import re, json, threading, time, io, random, collections, functools
import httpx

print = functools.partial(print, flush=True)
KINDS = collections.Counter()

OV = "http://ov:1933"
ROOT = "viking://user/jasper/resources/lockspike"
tok = httpx.get("http://fake:8000/mint", params={"ov_account": "lab", "ov_user": "jasper"}).json()["token"]
H = {"Authorization": "Bearer " + tok}
T0 = time.time()
RUN = str(int(T0))[-5:]


def cl():
    return httpx.Client(timeout=600, headers=H)


def delay(s):
    httpx.get("http://fake:8080/delay", params={"s": s, "kind": "chat"})


def short(r):
    try:
        e = r.json().get("error") or {}
        m = (e.get("message") or "")
        # keep the error kind, drop the URI it names
        return re.sub(r"\d+", "N", "%s %s" % (e.get("code"), m.split(":")[0][:60]))
    except Exception:
        return r.text[:60]


def kind(r):
    if r.status_code == 409:
        KINDS[short(r)] += 1


def write(c, uri, text=None, wait=True):
    t = time.time()
    r = c.post(OV + "/api/v1/content/write", json={"uri": uri, "content": text or ("# note\nwords %s %f" % (uri[-12:], t)),
                                                    "wait": wait, "timeout": 120})
    kind(r)
    return r.status_code, short(r) if r.status_code != 200 else "ok", time.time() - t


def png(seed):
    from PIL import Image, ImageDraw
    rnd = random.Random(seed)
    im = Image.new("RGB", (300, 200), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for _ in range(50):
        x, y = rnd.randrange(300), rnd.randrange(200)
        d.rectangle([x, y, x + 30, y + 20], outline=(rnd.randrange(256), 0, 0), width=2)
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def add_png(c, folder, name, seed):
    t = time.time()
    r = c.post(OV + "/api/v1/resources/temp_upload", files={"file": (name, png(seed), "image/png")})
    tid = r.json()["result"]["temp_file_id"]
    r = c.post(OV + "/api/v1/resources", json={"temp_file_id": tid, "to": folder + "/" + name, "source_name": name, "wait": True})
    kind(r)
    return r.status_code, short(r) if r.status_code != 200 else "ok", time.time() - t


def delete(c, uri, recursive=False):
    t = time.time()
    p = {"uri": uri, "wait": "true"}
    if recursive:
        p["recursive"] = "true"
    r = c.delete(OV + "/api/v1/fs", params=p)
    kind(r)
    return r.status_code, short(r) if r.status_code != 200 else "ok", time.time() - t


def reindex(c, uri):
    t = time.time()
    r = c.post(OV + "/api/v1/content/reindex", json={"uri": uri, "mode": "semantic_and_vectors", "force": True, "wait": True})
    return r.status_code, short(r) if r.status_code != 200 else "ok", time.time() - t


class Sampler:
    """Polls the lock observer (counts only, no paths) every 0.2 s."""
    def __init__(self):
        self.rows, self.stop = [], False
        self.t = threading.Thread(target=self.run, daemon=True); self.t.start()

    def run(self):
        c = cl()
        while not self.stop:
            try:
                s = c.get(OV + "/api/v1/observer/lock", params={"format": "json"}).json()["result"]["status"]
                self.rows.append((time.time(), s["active_locks"], s["waiting_locks"], s["conflict_count"]))
            except Exception:
                pass
            time.sleep(0.2)

    def held_span(self, t_from):
        """Seconds from t_from until active_locks last seen above zero."""
        last = None
        for t, a, _, _ in self.rows:
            if t >= t_from and a > 0:
                last = t
        return None if last is None else round(last - t_from, 1)

    def peak(self, t_from):
        return max([a for t, a, _, _ in self.rows if t >= t_from] or [0])

    def conflicts(self):
        return self.rows[-1][3] if self.rows else None


S = Sampler()


def bg(fn, *a):
    out = {}
    def run():
        out["r"] = fn(cl(), *a)
    th = threading.Thread(target=run); th.start()
    return th, out


def fmt(r):
    return "%d %s %.1fs" % r


def settle():
    """Wait until no lock is active, so parts do not overlap."""
    t = time.time()
    while time.time() - t < 300:
        time.sleep(1)
        recent = [a for tt, a, _, _ in S.rows if tt > time.time() - 2]
        if recent and max(recent) == 0:
            return round(time.time() - t, 1)
    return "timeout"


def probe(title, hold, probes):
    print("\n## probe: " + title)
    settle()
    t = time.time()
    th, out = bg(*hold)
    time.sleep(1.5)
    res = [(label, bg(fn, *args)) for label, fn, args in probes]
    for _, (pt, _) in res:
        pt.join()
    th.join()
    res = [(label, o["r"]) for label, (_, o) in res]
    print("holder: %s; locks active for %ss after start, peak %d" % (fmt(out["r"]), S.held_span(t), S.peak(t)))
    for label, r in res:
        print("  %-44s %s" % (label, fmt(r)))


def part1():
    print("# Part 1: what a held operation blocks (chat delay 8 s)")
    c = cl()
    base = ROOT + "/p" + RUN
    delay(0)
    for f in ("D1", "D3", "D4"):
        for n in ("a.md", "b.md", "c.md"):
            write(c, "%s/%s/%s" % (base, f, n))
    write(c, base + "/D2/x.md")
    delay(8)
    probe("content/write of D1/a.md (existing) running, so the file's and D1's summaries are running",
          (write, base + "/D1/a.md"),
          [("same file D1/a.md", write, (base + "/D1/a.md",)),
           ("DELETE same file D1/a.md", delete, (base + "/D1/a.md",)),
           ("sibling D1/b.md (existing)", write, (base + "/D1/b.md",)),
           ("new sibling D1/new.md", write, (base + "/D1/new.md",)),
           ("new subfolder file D1/sub/s.md", write, (base + "/D1/sub/s.md",)),
           ("other folder D2/x.md", write, (base + "/D2/x.md",)),
           ("DELETE folder D1 recursive", delete, (base + "/D1", True))])
    probe("content/write of NEW file D3/new.md running (D3's overview must be regenerated)",
          (write, base + "/D3/new.md"),
          [("sibling D3/a.md", write, (base + "/D3/a.md",)),
           ("new sibling D3/new2.md", write, (base + "/D3/new2.md",)),
           ("DELETE sibling D3/b.md", delete, (base + "/D3/b.md",))])
    probe("image add to D3/img.png running (tree lock on D3/img.png)",
          (add_png, base + "/D3", "img.png", 1),
          [("sibling D3/c.md", write, (base + "/D3/c.md",)),
           ("same image again", add_png, (base + "/D3", "img.png", 2)),
           ("DELETE D3/img.png recursive", delete, (base + "/D3/img.png", True))])
    probe("semantic reindex of folder D4 running",
          (reindex, base + "/D4"),
          [("file in D4: D4/a.md", write, (base + "/D4/a.md",)),
           ("new file in D4: D4/new.md", write, (base + "/D4/new.md",)),
           ("other folder D2/x.md", write, (base + "/D2/x.md",)),
           ("DELETE D4/b.md", delete, (base + "/D4/b.md",))])
    delay(0)


def burst(title, uris, pool, pre=None, rate=None):
    """Write every uri with `pool` workers; a 409 is retried after 0.5 s.
    rate, when set, spaces file starts like the consumer's RATE_PER_SECOND."""
    settle()
    gate = {"next": 0.0}
    stats = []
    lock = threading.Lock()
    todo = list(uris)
    t0 = time.time()
    pre_th = None
    if pre:
        pre_th, _ = bg(*pre)
        time.sleep(1.5)
        t0 = time.time()

    def worker():
        c = cl()
        while True:
            with lock:
                if not todo:
                    return
                u = todo.pop(0)
                if rate:
                    wait_s = gate["next"] - time.time()
                    gate["next"] = max(gate["next"], time.time()) + 1.0 / rate
                else:
                    wait_s = 0
            if wait_s > 0:
                time.sleep(wait_s)
            start, n409, other = time.time(), 0, 0
            while True:
                code, msg, _ = write(c, u)
                if code == 200:
                    break
                if code == 409:
                    n409 += 1
                else:
                    other += 1
                    if other > 3:
                        break
                if time.time() - start > 300:
                    other += 1
                    break
                time.sleep(0.5)
            with lock:
                stats.append((n409, other, time.time() - start))

    ths = [threading.Thread(target=worker) for _ in range(pool)]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    total = time.time() - t0
    if pre_th:
        pre_th.join()
    hit = [s for s in stats if s[0]]
    waits = sorted(s[2] for s in hit)
    print("  %-58s pool %d: %2d files, 409s %3d on %2d files, non-409 errors %d, max wait-to-success on a 409'd file %5.1fs, total %5.1fs"
          % (title, pool, len(stats), sum(s[0] for s in stats), len(hit), sum(s[1] for s in stats),
             waits[-1] if waits else 0.0, total))


def part1b():
    print("\n# Part 1b: the same file again (chat delay 8 s)")
    c = cl()
    base = ROOT + "/q" + RUN
    delay(0)
    write(c, base + "/E/a.md")
    delay(8)
    settle()
    r1 = write(c, base + "/E/a.md")
    r2 = write(c, base + "/E/a.md")
    print("  write E/a.md: %s; the same write sent right after its 200: %s" % (fmt(r1), fmt(r2)))
    settle()
    # A client that gives up before OpenViking is done, as the consumer does after 150 s
    # when the model is slow: the server keeps working and keeps the file's lock.
    t = time.time()
    try:
        httpx.post(OV + "/api/v1/content/write", headers=H, timeout=3,
                   json={"uri": base + "/E/a.md", "content": "# note\nchanged %f" % t, "wait": True, "timeout": 120})
        print("  client did not time out")
    except httpx.TimeoutException:
        pass
    n409, first = 0, time.time()
    while True:
        code, msg, _ = write(c, base + "/E/a.md")
        if code != 409:
            break
        n409 += 1
        time.sleep(0.5)
    print("  after the client gave up at 3 s, a retry every 0.5 s got %d x 409, then %d at %.1fs after the first send"
          % (n409, code, time.time() - t))
    delay(0)


def part2(chat):
    print("\n# Part 2: bursts, chat delay %s s" % chat)
    delay(chat)
    n = 12
    b = ROOT + "/b%s-%s" % (RUN, chat)
    for pool in (1, 4):
        burst("same folder, nothing running before", ["%s/same%d/f%02d.md" % (b, pool, i) for i in range(n)], pool)
        burst("spread over %d folders, nothing running before" % n, ["%s/spread%d/d%02d/f.md" % (b, pool, i) for i in range(n)], pool)
        burst("same folder, a write to that folder already running",
              ["%s/sw%d/f%02d.md" % (b, pool, i) for i in range(n)], pool, pre=(write, "%s/sw%d/seed.md" % (b, pool)))
        c = cl()
        delay(0)
        write(c, "%s/sr%d/seed.md" % (b, pool))
        delay(chat)
        burst("same folder, a semantic reindex of that folder running",
              ["%s/sr%d/f%02d.md" % (b, pool, i) for i in range(n)], pool, pre=(reindex, "%s/sr%d" % (b, pool)))
    delay(0)


def part3():
    print("\n# Part 3: consumer-shaped burst, 40 files over 4 folders, pool 4, 2 starts/s, chat delay 3 s")
    delay(3)
    b = ROOT + "/c" + RUN
    burst("40 files, 4 folders, nothing else running", ["%s/n/d%d/f%02d.md" % (b, i % 4, i) for i in range(40)], 4, rate=2)
    c = cl(); delay(0); write(c, "%s/r/d0/seed.md" % b); delay(3)
    burst("40 files, 4 folders, semantic reindex of folder d0 running", ["%s/r/d%d/f%02d.md" % (b, i % 4, i) for i in range(40)], 4,
          pre=(reindex, "%s/r/d0" % b), rate=2)
    delay(0)


part1()
part1b()
part2(3)
part2(0)
part3()
S.stop = True
print("\n409 messages seen: %s" % json.dumps(dict(KINDS), sort_keys=True))
print("\nlock observer conflict_count at end: %s; run took %.0fs; model calls: %s" % (
    S.conflicts(), time.time() - T0, json.dumps(httpx.get("http://fake:8080/counts").json(), sort_keys=True)))
