"""ov-sync-consumer-catchup-loop risk 1 (folder as the acceptance signal), as lab/jasper via OIDC on
OpenViking v0.5.6-2. Upload the consumer's way: temp_upload, then POST /api/v1/resources
{to: D/name, source_name: name, wait: true}. Checks, each printed with its evidence:
 P1 every non-empty sample: add 200, `fs/ls D` lists name with isDir true, D/name is non-empty
 P2 empty file: add 400 and no D/name
 P3 a second add of changed bytes to the same `to` replaces D/name's contents (same entry names,
    new content, no nested D/name/name/ folder)
 P4 recursive DELETE of D/name: gone from ls D, or a ghost holding no files at any depth (recorded;
    run 2 showed big.png keeps an empty tiles/ dir, so `ls D/name` alone is not empty)
 P5 client drops the add after 1 s (model calls slowed to 1 s each): poll ls D/name; final state
    must be absent/empty or the same tree a full add makes (never a partial tree)
Exit 0 only when P1 to P5 all hold."""
import hashlib, io, json, random, sys, time
import httpx
from PIL import Image, ImageDraw

OV = "http://ov:1933"
R = "viking://user/jasper/resources"
D = R + "/spike/catchup2"
c = httpx.Client(timeout=600)
tok = httpx.get("http://fake:8000/mint", params={"ov_account": "lab", "ov_user": "jasper"}).json()["token"]
H = {"Authorization": "Bearer " + tok}
sha = lambda b: hashlib.sha256(b).hexdigest()[:12]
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


def ls(uri):
    r = c.get(OV + "/api/v1/fs/ls", headers=H, params={"uri": uri, "show_all_hidden": "true",
                                                      "node_limit": "1000", "offset": "0"})
    if r.status_code != 200:
        return r.status_code, None
    res = r.json().get("result")
    return 200, res if isinstance(res, list) else (res or {}).get("items") or []


def entry(d, name):
    code, items = ls(d)
    for e in items or []:
        if e.get("uri", "").rstrip("/").rsplit("/", 1)[-1] == name:
            return e
    return None


def tree(uri, base=None, acc=None):
    base, acc = base or uri, [] if acc is None else acc
    code, items = ls(uri)
    if items is None:
        return acc
    for e in items:
        u = e.get("uri", "").rstrip("/")
        isdir = e.get("isDir", e.get("is_dir"))
        acc.append(u.removeprefix(base + "/") + ("/" if isdir else ""))
        if isdir:
            tree(u, base, acc)
    return sorted(acc)


def download(uri):
    r = c.get(OV + "/api/v1/content/download", headers=H, params={"uri": uri})
    return r.status_code, r.content


def upload(name, data):
    r = c.post(OV + "/api/v1/resources/temp_upload", headers=H, files={"file": (name, data, "application/octet-stream")})
    return r.json()["result"]["temp_file_id"] if r.status_code == 200 else None


def add(d, name, data, timeout=None):
    tid = upload(name, data)
    t0 = time.time()
    r = c.post(OV + "/api/v1/resources", headers=H, timeout=timeout,
               json={"temp_file_id": tid, "to": f"{d}/{name}", "source_name": name, "wait": True, "timeout": 300})
    return r, time.time() - t0


def delete(uri):
    r = c.delete(OV + "/api/v1/fs", headers=H, params={"uri": uri, "recursive": "true", "wait": "true"})
    return r.status_code, r.text[:200]


def text_of(d, files):
    out = b""
    for f in files:
        if not f.endswith("/"):
            out += download(f"{d}/{f}")[1]
    return out


res = {}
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
]
first = {}
print("######## P1: add, then the exact `ls D` entry and the tree under D/name", flush=True)
ok1 = True
for name, data in SAMPLES:
    r, took = add(D, name, data)
    e = entry(D, name)
    t = tree(f"{D}/{name}")
    first[name] = t
    good = r.status_code == 200 and bool(e) and e.get("isDir") is True and bool(t)
    ok1 &= good
    print(f"[{name}] add HTTP {r.status_code} in {took:.1f}s -> {'ok' if good else 'FAIL'}\n"
          f"  ls D entry: {json.dumps(e)}\n  D/{name} holds: {t}", flush=True)
res["P1"] = ok1

print("\n######## P2: empty files", flush=True)
ok2 = True
for name in ("empty.png", "empty.csv"):
    r, took = add(D, name, b"")
    e = entry(D, name)
    code, items = ls(f"{D}/{name}")
    good = r.status_code == 400 and e is None
    ok2 &= good
    print(f"[{name}] add HTTP {r.status_code} {r.text[:200]}\n  ls D entry: {e}; ls D/{name}: HTTP {code} {items}"
          f" -> {'ok' if good else 'FAIL'}", flush=True)
res["P2"] = ok2

print("\n######## P3: second add of changed bytes to the same `to`", flush=True)
ok3 = True
V2 = {"small.png": png(400, 300, 3),
      "data.csv": b"name,size,kind\nzulu,9,secondversion\nyankee,8,secondversion\n",
      "page.html": b"<html><body><h1>Second</h1><p>secondversion of the page</p></body></html>\n"}
for name, data in V2.items():
    before_txt = text_of(f"{D}/{name}", first[name])
    r, took = add(D, name, data)
    t = tree(f"{D}/{name}")
    nested = [p for p in t if p.startswith(name + "/")]
    after_txt = text_of(f"{D}/{name}", t)
    if name.endswith(".png"):
        st, got = download(f"{D}/{name}/{name}")
        fresh = st == 200 and got == data
        how = f"D/{name}/{name} {'== v2 bytes' if fresh else f'HTTP {st} sha {sha(got)} (v2 {sha(data)})'}"
    else:
        fresh = b"secondversion" in after_txt and b"alpha" not in after_txt and b"Catchup" not in after_txt
        how = f"text has v2 marker={b'secondversion' in after_txt}, v1 text left={b'alpha' in after_txt or b'Catchup' in after_txt}"
    good = r.status_code == 200 and t == first[name] and not nested and fresh
    ok3 &= good
    print(f"[{name}] re-add HTTP {r.status_code} in {took:.1f}s {r.text[:300]}\n  before: {first[name]}\n  after:  {t}\n"
          f"  nested: {nested}; {how} -> {'ok' if good else 'FAIL'}", flush=True)
res["P3"] = ok3

print("\n######## P4: recursive DELETE of D/name", flush=True)
ok4 = True
for name in ("doc.pdf", "big.png", "small.png"):
    print(f"[{name}] DELETE {delete(f'{D}/{name}')}", flush=True)
    for wait in (0, 5):
        time.sleep(wait)
        e = entry(D, name)
        code, items = ls(f"{D}/{name}")
        print(f"  +{wait}s ls D entry: {json.dumps(e)}; ls D/{name}: HTTP {code} {items}", flush=True)
    left = tree(f"{D}/{name}")
    files = [p for p in left if not p.endswith("/")]
    print(f"  everything left under D/{name}: {left}", flush=True)
    state = "gone" if e is None else "ghost (no files, dirs only)" if not files else "STILL HOLDS FILES"
    ok4 &= state != "STILL HOLDS FILES"
    print(f"  -> {state}", flush=True)
res["P4"] = ok4

print("\n######## P5: client disconnects 1 s into the add (each model call slowed to 1 s)", flush=True)
D5 = R + "/spike/catchup2-drop"
name, data = "big.png", SAMPLES[4][1]
httpx.get("http://fake:8080/delay", params={"s": "1"})
ref_r, ref_took = add(R + "/spike/catchup2-ref", name, data)
ref = tree(f"{R}/spike/catchup2-ref/{name}")
print(f"[reference full add, slowed] HTTP {ref_r.status_code} in {ref_took:.1f}s holds {ref}", flush=True)
t0 = time.time()
try:
    r, took = add(D5, name, data, timeout=httpx.Timeout(600, read=1.0))
    print(f"[dropped add] did not drop: HTTP {r.status_code} in {took:.1f}s", flush=True)
except httpx.ReadTimeout:
    print(f"[dropped add] client closed the connection at {time.time() - t0:.1f}s", flush=True)
seen, last, final = [], None, []
while time.time() - t0 < 180:
    e = entry(D5, name)
    t = tree(f"{D5}/{name}") if e else None
    if (e is not None, t) != last:
        seen.append((round(time.time() - t0, 1), e is not None, t))
        print(f"  +{time.time() - t0:.1f}s D/{name} listed={e is not None} isDir={(e or {}).get('isDir')} holds={t}", flush=True)
        last = (e is not None, t)
    final = t or []
    if t == ref and time.time() - t0 > ref_took + 10:
        break
    time.sleep(0.5)
httpx.get("http://fake:8080/delay", params={"s": "0"})
state = "finished (same tree as the full add)" if final == ref else "absent/empty" if not final else "PARTIAL"
res["P5"] = state != "PARTIAL"
print(f"  final after {time.time() - t0:.1f}s: {state}: {final}", flush=True)

print("\n######## summary", json.dumps(res), flush=True)
sys.exit(0 if all(res.values()) else 1)
