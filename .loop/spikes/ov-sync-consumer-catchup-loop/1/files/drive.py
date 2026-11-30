"""ov-sync-consumer-catchup-loop risk 1, as lab/jasper (USER via OIDC) on OpenViking v0.5.6-2.
For each sample, upload the way the consumer does: temp_upload (filename=name), then
POST /api/v1/resources {to: D/name, source_name: name, wait: true}. Record status, time,
the tree under D/name (hidden files too), whether D/name/name holds the bytes, and the
model calls the fake served. Then probe content/write on new and existing .html/.csv/.drawio.
Exit 0 only when every non-empty sample lands byte for byte at D/name/name and every other
entry it creates is a dotfile or under tiles/."""
import hashlib, io, json, random, sys, time
import httpx
from PIL import Image, ImageDraw

OV = "http://ov:1933"
R = "viking://user/jasper/resources"
D = R + "/spike/catchup"
c = httpx.Client(timeout=600)
tok = httpx.get("http://fake:8000/mint", params={"ov_account": "lab", "ov_user": "jasper"}).json()["token"]
H = {"Authorization": "Bearer " + tok}
sha = lambda b: hashlib.sha256(b).hexdigest()[:12]
short = lambda u: (u or "").removeprefix(D + "/")


def counts():
    return httpx.get("http://fake:8080/counts").json()


def delta(a, b):
    return {k: b[k] - a.get(k, 0) for k in b if b[k] != a.get(k, 0)}


def settle(before, limit=120):
    """Wait until the fake's counts stop moving for 10 s (async semantic work)."""
    last, still, t0 = counts(), 0, time.time()
    while time.time() - t0 < limit and still < 10:
        time.sleep(1)
        now = counts()
        still = still + 1 if now == last else 0
        last = now
    return delta(before, last)


def pdf_bytes():
    text = b"BT /F1 18 Tf 72 720 Td (Spike PDF about catchup loops and tiles) Tj ET"
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(text) + text + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, o in enumerate(objs, 1):
        offs.append(out.tell())
        out.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
    x = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for o in offs:
        out.write(b"%010d 00000 n \n" % o)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x))
    return out.getvalue()


def png(w, h, seed):
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for _ in range(400):
        x, y = rnd.randrange(w), rnd.randrange(h)
        d.rectangle([x, y, x + rnd.randrange(5, 200), y + rnd.randrange(5, 120)],
                    outline=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)), width=3)
    for i in range(0, w, 300):
        d.text((i + 10, 10), f"box {i}", fill=(0, 0, 0))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


SAMPLES = [
    ("doc.pdf", pdf_bytes()),
    ("page.html", b"<!doctype html><html><head><title>Spike page</title></head><body><h1>Catchup</h1>"
                  b"<p>The consumer lists folders and deletes what it did not write.</p></body></html>\n"),
    ("data.csv", b"name,size,kind\nalpha,1,text\nbeta,2,image\ngamma,3,pdf\n"),
    ("flow.drawio", b'<mxfile host="app.diagrams.net"><diagram id="p1" name="Page-1"><mxGraphModel>'
                    b'<root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="2" value="Consumer" '
                    b'style="rounded=1;" vertex="1" parent="1"><mxGeometry x="40" y="40" width="120" '
                    b'height="60" as="geometry"/></mxCell></root></mxGraphModel></diagram></mxfile>\n'),
    ("big.png", png(5000, 600, 1)),
    ("small.png", png(400, 300, 2)),
    ("empty.png", b""),
    ("empty.csv", b""),
]


def ls(uri):
    out, off = [], 0
    while True:
        r = c.get(OV + "/api/v1/fs/ls", headers=H, params={"uri": uri, "show_all_hidden": "true",
                                                              "node_limit": "1000", "offset": str(off)})
        if r.status_code != 200:
            return r.status_code, None
        res = r.json().get("result")
        items = res if isinstance(res, list) else (res or {}).get("items") or (res or {}).get("entries") or []
        out += items
        if isinstance(res, dict) and res.get("has_more"):
            off += len(items)
            continue
        return 200, out


def tree(uri, depth=0, acc=None):
    acc = [] if acc is None else acc
    code, items = ls(uri)
    if items is None:
        acc.append((short(uri) + "/", f"ls HTTP {code}"))
        return acc
    for e in items:
        u = e.get("uri", "").rstrip("/")
        isdir = e.get("isDir", e.get("is_dir"))
        acc.append((short(u) + ("/" if isdir else ""), e.get("size")))
        if isdir and depth < 6:
            tree(u, depth + 1, acc)
    return acc


def download(uri):
    r = c.get(OV + "/api/v1/content/download", headers=H, params={"uri": uri})
    return r.status_code, r.content


def write(uri, text):
    r = c.post(OV + "/api/v1/content/write", headers=H, json={"uri": uri, "content": text, "wait": True, "timeout": 120})
    return r.status_code, r.text[:300]


ok = True
table = []
for name, data in SAMPLES:
    folder = f"{D}/{name}"
    before = counts()
    t0 = time.time()
    r = c.post(OV + "/api/v1/resources/temp_upload", headers=H, files={"file": (name, data, "application/octet-stream")})
    print(f"\n######## {name} ({len(data)} B, sha {sha(data)})\n[temp_upload] HTTP {r.status_code} {r.text[:300]}", flush=True)
    if r.status_code != 200:
        table.append((name, f"temp_upload {r.status_code}", "", "", ""))
        ok = ok and len(data) == 0
        continue
    tid = r.json()["result"]["temp_file_id"]
    r = c.post(OV + "/api/v1/resources", headers=H, json={"temp_file_id": tid, "to": folder, "source_name": name,
                                                           "wait": True, "timeout": 300})
    took = time.time() - t0
    in_req = delta(before, counts())
    print(f"[add to=D/{name}] HTTP {r.status_code} in {took:.1f}s\n  body: {r.text[:700]}", flush=True)
    total = settle(before)
    print(f"  model calls during request: {in_req}\n  model calls after settle: {total}", flush=True)
    t = tree(folder)
    print(f"  tree under D/{name}:", flush=True)
    for p, s in t:
        print(f"    {p}  size={s}", flush=True)
    code, got = download(f"{folder}/{name}")
    home = "byte-equal" if code == 200 and got == data else f"HTTP {code}, {len(got)} B sha {sha(got)}" if code == 200 else f"HTTP {code}"
    print(f"  D/{name}/{name}: {home}", flush=True)
    extra = [p for p, _ in t if p.rstrip("/") != f"{name}/{name}"]
    foreign = [p for p in extra if not (p.rsplit("/", 1)[-1].startswith(".") or p.rstrip("/").split("/")[-1].startswith(".")
                                       or "/tiles/" in p or p.endswith("/tiles/"))]
    print(f"  generated (not dotfile, not tiles/): {foreign}", flush=True)
    if data:
        ok = ok and r.status_code == 200 and home == "byte-equal" and not foreign
    table.append((name, r.status_code, f"{took:.1f}s", home, [p for p in extra], total))

print("\n######## content/write probes", flush=True)
for name in ("page.html", "data.csv", "flow.drawio"):
    print(f"[write new D/new-{name}] {write(f'{D}/new-{name}', 'x,y')}", flush=True)
    target = f"{D}/{name}/{name}"
    st, body = download(target)
    if st == 200:
        print(f"[write existing D/{name}/{name}] {write(target, 'replaced ' + name)}", flush=True)
        st2, b2 = download(target)
        print(f"  after: HTTP {st2} {b2[:60]!r}", flush=True)
    else:
        print(f"[write existing] skipped: D/{name}/{name} download HTTP {st}", flush=True)

print("\n######## FACT: batch-write (content/content_base64) at exact URIs, one batch per file", flush=True)
import base64
BW = D + "/bw"
for name, data in SAMPLES[:6]:
    before = counts()
    t0 = time.time()
    op = {"uri": f"{BW}/{name}", "mode": "upsert"}
    if name.endswith((".pdf", ".png")):
        op["content_base64"] = base64.b64encode(data).decode()
    else:
        op["content"] = data.decode()
    r = c.post(OV + "/api/v1/content/batch-write", headers=H, json={"root_uri": D, "operations": [op], "wait": True})
    took = time.time() - t0
    total = settle(before)
    st, got = download(f"{BW}/{name}")
    same = "byte-equal" if st == 200 and got == data else f"HTTP {st} {len(got)} B"
    print(f"[batch-write D/bw/{name}] HTTP {r.status_code} in {took:.1f}s, download {same}, model calls {total}\n  body: {r.text[:300]}", flush=True)
print("  tree under D/bw:", flush=True)
for p_, s_ in tree(BW):
    print(f"    {p_}  size={s_}", flush=True)
print("[content/write existing D/bw/page.html]", write(f"{BW}/page.html", "<p>replaced</p>"), flush=True)
st, got = download(f"{BW}/page.html")
print(f"  after: HTTP {st} {got[:40]!r}", flush=True)
print("[content/write existing D/bw/data.csv]", write(f"{BW}/data.csv", "a,b\n1,2\n"), flush=True)
print("[content/write existing D/bw/flow.drawio]", write(f"{BW}/flow.drawio", "<mxfile/>"), flush=True)
r = c.post(OV + "/api/v1/content/write", headers=H, json={"uri": f"{D}/mv-src.md", "content": "seed", "wait": True})
r2 = c.post(OV + "/api/v1/fs/mv", headers=H, json={"from_uri": f"{D}/mv-src.md", "to_uri": f"{D}/mv-dst.html"})
print(f"[write D/mv-src.md] {r.status_code}; [mv to D/mv-dst.html] {r2.status_code} {r2.text[:200]}", flush=True)
print("[content/write existing D/mv-dst.html]", write(f"{D}/mv-dst.html", "<p>after mv</p>"), flush=True)

print("\n######## summary", flush=True)
for row in table:
    print("  " + json.dumps(row, default=str), flush=True)
print(f"tree of D after all:", flush=True)
for p, s in tree(D):
    print(f"  {p}  size={s}", flush=True)
print("RESULT", "risk does not hold" if ok else "risk holds", flush=True)
sys.exit(0 if ok else 1)
