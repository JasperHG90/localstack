"""Do fs/ls modTimes of payload files under D/name move with each add, as the consumer reads them?
As lab/jasper via OIDC on OpenViking v0.5.6-2. Each add is the consumer's: temp_upload, then
POST /api/v1/resources {temp_file_id, to: D/name, source_name: name, wait: true}.
The walk is the consumer's Walk: fs/ls show_all_hidden=true per folder, never recursive=true.
Payload files are non-folders that are not D'/.abstract.md or D'/.overview.md of their own folder.
For each type (pdf, small png, big png, csv), into a fresh D/name:
  v1 add, v2 add with changed bytes, v3 add with v2's bytes again.
Before each add it waits for the second after the newest payload file, as the consumer does.
 (a) after v1, the newest payload modTime is at or after the add's start cut to the second.
 (b) after v2, the newest payload modTime is at or after v2's start cut to the second, and later than v1's.
Exit 0 only when (a) and (b) hold for every type. v3 (identical bytes) is reported, not gated."""
import io, json, random, sys, time
from datetime import datetime, timezone
import httpx
from PIL import Image, ImageDraw

OV = "http://ov:1933"
R = "viking://user/jasper/resources/spike/mtime"
c = httpx.Client(timeout=900)
tok = httpx.get("http://fake:8000/mint", params={"ov_account": "lab", "ov_user": "jasper"}).json()["token"]
H = {"Authorization": "Bearer " + tok}


def pdf_bytes(words):
    text = b"BT /F1 18 Tf 72 720 Td (" + words + b") Tj ET"
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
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
    for _ in range(200):
        x, y = rnd.randrange(w), rnd.randrange(h)
        d.rectangle([x, y, x + rnd.randrange(5, 120), y + rnd.randrange(5, 80)],
                    outline=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)), width=3)
    d.text((10, 10), "diagram box %d" % seed, fill=(0, 0, 0))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


TYPES = [
    ("doc.pdf", pdf_bytes(b"Spike PDF about catchup loops"), pdf_bytes(b"Changed PDF about modTime checks")),
    ("small.png", png(400, 300, 1), png(400, 300, 2)),
    ("big.png", png(5000, 600, 1), png(5000, 600, 2)),
    ("data.csv", b"name,size\nalpha,1\nbeta,2\n", b"name,size\nalpha,1\nbeta,2\ngamma,3\n"),
]


def ls(uri):
    out, off = [], 0
    while True:
        r = c.get(OV + "/api/v1/fs/ls", headers=H,
                  params={"uri": uri, "show_all_hidden": "true", "node_limit": "1000", "offset": str(off)})
        if r.status_code == 404:
            return out
        r.raise_for_status()
        j = r.json()
        page = j.get("result") or []
        for e in page:
            e["uri"] = e["uri"].rstrip("/")
        out += page
        off += len(page)
        if not j.get("has_more") or not page:
            return out


def walk(uri):
    allx, q = [], [uri]
    while q:
        es = ls(q.pop(0))
        q += [e["uri"] for e in es if e.get("isDir")]
        allx += es
    return allx


def parent(u):
    return u.rsplit("/", 1)[0]


def payload(entries):
    dirs = {e["uri"] for e in entries if e.get("isDir")} | {parent(e["uri"]) for e in entries}
    return [e for e in entries if e["uri"] not in dirs
            and e["uri"] not in (parent(e["uri"]) + "/.abstract.md", parent(e["uri"]) + "/.overview.md")]


def parse(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def newest(files):
    ts = [parse(e.get("modTime", "")) for e in files]
    ts = [t for t in ts if t is not None]
    return max(ts) if ts else None


def iso(t):
    return "-" if t is None else datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds")


def add(d, name, data):
    r = c.post(OV + "/api/v1/resources/temp_upload", headers=H, files={"file": (name, data, "application/octet-stream")})
    r.raise_for_status()
    tid = r.json()["result"]["temp_file_id"]
    r = c.post(OV + "/api/v1/resources", headers=H,
               json={"temp_file_id": tid, "to": f"{d}/{name}", "source_name": name, "wait": True})
    return r.status_code


def step(label, d, name, data, prev_newest):
    if prev_newest is not None:
        nxt = prev_newest + 1
        if time.time() < nxt:
            time.sleep(nxt - time.time())
    start = time.time()
    code = add(d, name, data)
    end = time.time()
    files = payload(walk(f"{d}/{name}"))
    n = newest(files)
    floor = float(int(start))
    print(f"  [{label}] {len(data)} B, add HTTP {code}; host start {iso(start)} end {iso(end)} ({end - start:.1f}s)", flush=True)
    for e in sorted(files, key=lambda e: e["uri"]):
        t = parse(e.get("modTime", ""))
        rel = e["uri"].removeprefix(f"{d}/{name}/")
        flag = "" if t is not None and t >= floor else "  <-- before start second"
        print(f"     {rel:28s} modTime {e.get('modTime')!r:30s} start->modTime {'-' if t is None else f'{t - start:+.2f}s'}{flag}", flush=True)
    all_after = bool(files) and all((parse(e.get("modTime", "")) or 0) >= floor for e in files)
    return {"code": code, "start": start, "end": end, "newest": n, "files": len(files),
            "raw": files[0] if files else None, "all_after": all_after,
            "newest_ok": n is not None and n >= floor}


rows, fmt_samples = [], set()
for name, v1, v2 in TYPES:
    d = f"{R}/{name.replace('.', '_')}"
    print(f"######## {name}", flush=True)
    s1 = step("v1 create", d, name, v1, None)
    stable = newest(payload(walk(f"{d}/{name}")))
    s2 = step("v2 changed bytes", d, name, v2, s1["newest"])
    s3 = step("v3 identical to v2", d, name, v2, s2["newest"])
    if s1["raw"]:
        print("  raw entry:", json.dumps(s1["raw"]), flush=True)
    for s in (s1, s2, s3):
        if s["raw"]:
            fmt_samples.add(s["raw"].get("modTime", "")[19:])
    a = s1["newest_ok"]
    b = s2["newest_ok"] and s1["newest"] is not None and s2["newest"] > s1["newest"]
    moved3 = s3["newest"] is not None and s2["newest"] is not None and s3["newest"] > s2["newest"]
    rows.append((name, a, b, moved3, s1, s2, s3, stable == s1["newest"]))

print("\n######## table: type | files | (a) set on create | (b) moves on changed replace | every file moved (v1/v2) |"
      " identical replace moves | v1 newest - start | v2 newest - start | v1 newest stable on re-list", flush=True)
for name, a, b, m3, s1, s2, s3, st in rows:
    d1 = "-" if s1["newest"] is None else f"{s1['newest'] - s1['start']:+.2f}s"
    d2 = "-" if s2["newest"] is None else f"{s2['newest'] - s2['start']:+.2f}s"
    print(f"| {name} | {s1['files']}/{s2['files']}/{s3['files']} | {'yes' if a else 'NO'} | {'yes' if b else 'NO'} | "
          f"{s1['all_after']}/{s2['all_after']} | {'yes' if m3 else 'no'} | {d1} | {d2} | {st} |", flush=True)
print("modTime suffixes seen after the seconds:", sorted(fmt_samples), flush=True)
ok = all(a and b for _, a, b, *_ in rows)
print("######## summary", json.dumps({"ok": ok}), flush=True)
sys.exit(0 if ok else 1)
