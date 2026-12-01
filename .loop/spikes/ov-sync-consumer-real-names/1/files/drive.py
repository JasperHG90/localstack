"""ov-sync-consumer-real-names risk 1, as lab/jasper via OIDC on OpenViking v0.5.6-2.
Keys come from the live bucket's key list (/keys.txt). Each key maps to EXPECTED = R + <path below owner/repo>,
the URI the consumer uses. Uploads go the consumer's way (temp_upload, then add {temp_file_id, to: EXPECTED,
source_name: base, wait: true}); text keys go through content/write {uri: EXPECTED, content, wait: true}.
 A  every non-text key with a character outside [A-Za-z0-9._/-], every text key with whitespace, a plain sample,
    and synthetic collision cases. For each: add/write status and body, which of EXPECTED and PREDICTED exist,
    what ls of the parent shows, and the files under where it landed.
    PREDICTED is the rule read from the source, re-implemented here: each path segment holding whitespace becomes
    VikingURI.sanitize_segment(segment) (non-[\\w latin/cyrillic/arabic/CJK . -] chars to "_", runs of "_" merged,
    "_" and "." stripped from both ends, cut to 50 chars, Win32 device names prefixed "_"); other segments stay.
    It is also checked against the server's own normalize_storage_target_uri, imported from this image.
 B  text-folder ghost: delete the last text file in a folder (non-recursive), then the folder (recursive), and
    see whether ls of the parent still lists it at 0, 5 and 30 s. Also the production folder's own sequence.
Exit 0 when every key landed at PREDICTED (and not at EXPECTED when the two differ) and the two functions agree."""
import io, json, random, re, sys, time
import httpx
from PIL import Image, ImageDraw
from openviking.utils.path_safety import normalize_storage_target_uri

OV = "http://ov:1933"
R = "viking://user/jasper/resources/spike/rn"
TEXT = (".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".py", ".js", ".ts")
c = httpx.Client(timeout=900)
tok = httpx.get("http://fake:8000/mint", params={"ov_account": "lab", "ov_user": "jasper"}).json()["token"]
H = {"Authorization": "Bearer " + tok}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
KEEP = r"[^\w\u0080-ʯЀ-ԯ؀-ݿ一-鿿぀-ゟ゠-ヿ가-힯㐀-䶿\U00020000-\U0002a6df\-.]"


def seg(t):
    s = re.sub(r"_+", "_", re.sub(KEEP, "_", t)).strip("_.")[:50]
    if s.split(".", 1)[0].rstrip(" .").upper() in RESERVED:
        s = "_" + s
    return s or "unnamed"


def predict(uri):
    head, path = uri.split("://", 1)
    return head + "://" + "/".join(seg(p) if any(ch.isspace() for ch in p) else p for p in path.split("/"))


def pdf_bytes(title):
    text = b"BT /F1 18 Tf 72 720 Td (" + title.encode("latin-1", "replace").replace(b"(", b"").replace(b")", b"") + b") Tj ET"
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


def image(seed, fmt):
    rnd = random.Random(seed)
    im = Image.new("RGB", (400, 300), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for _ in range(100):
        x, y = rnd.randrange(400), rnd.randrange(300)
        d.rectangle([x, y, x + rnd.randrange(5, 80), y + rnd.randrange(5, 60)],
                    outline=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)), width=3)
    b = io.BytesIO()
    im.save(b, fmt)
    return b.getvalue()


def body_for(name, i):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext == "pdf":
        return pdf_bytes(f"Spike document {i} about {name[:40]}")
    if ext in ("jpg", "jpeg"):
        return image(i, "JPEG")
    if ext == "png":
        return image(i, "PNG")
    if ext == "jsonl":
        return (json.dumps({"q": f"question {i}", "a": f"answer for {name[:30]}"}) + "\n").encode()
    return f"# Spike {i}\n\nText for {name}.\n".encode()


def ls(uri):
    r = c.get(OV + "/api/v1/fs/ls", headers=H, params={"uri": uri, "show_all_hidden": "true", "node_limit": "1000", "offset": "0"})
    if r.status_code != 200:
        return None
    res = r.json().get("result")
    return res if isinstance(res, list) else (res or {}).get("items") or []


def stat(uri):
    r = c.get(OV + "/api/v1/fs/stat", headers=H, params={"uri": uri})
    return r.status_code, (r.json().get("result") if r.status_code == 200 else None)


def files_under(uri):
    out, queue = [], [uri]
    while queue:
        for e in ls(queue.pop()) or []:
            u = e.get("uri", "").rstrip("/")
            if e.get("isDir", e.get("is_dir")):
                queue.append(u)
            else:
                out.append(u.removeprefix(uri + "/"))
    return sorted(out)


def add(uri, name, data):
    r = c.post(OV + "/api/v1/resources/temp_upload", headers=H, files={"file": (name, data, "application/octet-stream")})
    if r.status_code != 200:
        return r.status_code, "temp_upload: " + r.text[:300]
    tid = r.json()["result"]["temp_file_id"]
    r = c.post(OV + "/api/v1/resources", headers=H,
               json={"temp_file_id": tid, "to": uri, "source_name": name, "wait": True})
    return r.status_code, r.text


def write(uri, text):
    r = c.post(OV + "/api/v1/content/write", headers=H, json={"uri": uri, "content": text, "wait": True, "timeout": 120})
    return r.status_code, r.text


def delete(uri, recursive):
    q = {"uri": uri, "wait": "true"}
    if recursive:
        q["recursive"] = "true"
    r = c.delete(OV + "/api/v1/fs", headers=H, params=q)
    return r.status_code, r.text[:200]


def parent(u):
    return u[:u.rfind("/")]


def base(u):
    return u[u.rfind("/") + 1:]


keys = [k.strip() for k in open("/keys.txt") if k.strip()]
odd = [k for k in keys if re.search(r"[^A-Za-z0-9._/-]", k)]
plain = [k for k in keys if not re.search(r"[^A-Za-z0-9._/-]", k)]
chosen = [k for k in odd if not k.lower().endswith(TEXT)]
chosen += [k for k in odd if k.lower().endswith(TEXT) and re.search(r"\s", k)]
chosen += [k for k in plain if k.lower().endswith((".pdf", ".jpg", ".png"))][:3]
chosen += [k for k in plain if k.lower().endswith(".md")][:2]
T1946 = "JasperHG90/local/client-acme/context/TKT-1946/"
synthetic = [
    T1946 + "[TKT-1946] Implementing the production gate - ACME JIRA copy.pdf",  # same first 50 sanitized chars
    "JasperHG90/local/client-acme/context/TKT-572/datadog/Teams Datadog.pdf",  # sanitizes to Teams_Datadog.pdf too
    "JasperHG90/local/client-initech/context/files/odd+[x]&y:z#1,2.png",  # odd characters, no whitespace
    "JasperHG90/local/client-initech/context/files/con.pdf",  # Win32 name, no whitespace
    "JasperHG90/local/client-initech/context/files/con file.pdf",  # Win32 stem after sanitizing
    "JasperHG90/local/client-initech/context/sub dir/inner note.md",  # whitespace in a folder segment
    "JasperHG90/local/client-initech/context/sub dir/inner pic.png",
]
print(f"######## A: {len(chosen)} real keys ({len(odd)} odd in the bucket) and {len(synthetic)} synthetic", flush=True)

rows, mismatch = [], 0
for i, key in enumerate(chosen + synthetic):
    rest = key.split("/", 2)[2]
    exp = f"{R}/{key.split('/', 2)[1]}/{rest}"
    pred = predict(exp)
    srv = normalize_storage_target_uri(exp)
    up = not key.lower().endswith(TEXT)
    name = base(exp)
    data = body_for(name, i)
    code, body = add(exp, name, data) if up else write(exp, data.decode())
    try:
        res = json.loads(body).get("result")
    except Exception:
        res = None
    # add reports the stored folder as result.root_uri, content/write the stored file as result.uri
    root_uri = (res or {}).get("root_uri" if up else "uri") if isinstance(res, dict) else None
    se, _ = stat(exp)
    sp, _ = stat(pred)
    landed = files_under(pred) if up else ([base(pred)] if sp == 200 else [])
    sibs = sorted(base(e.get("uri", "").rstrip("/")) for e in ls(parent(pred)) or [])
    ok = code == 200 and sp == 200 and (pred == exp or se == 404) and pred == srv and (not up or landed)
    ok = ok and root_uri is not None and root_uri.rstrip("/") == pred
    mismatch += 0 if ok else 1
    rows.append((key, "add" if up else "write", code, exp, pred, se, sp, root_uri, landed, ok))
    print(f"[{i}] {'add' if up else 'write'} {key}\n  HTTP {code}; result keys {sorted(res) if isinstance(res, dict) else res!r}"
          f"\n  result: {json.dumps(res)[:500] if res is not None else body[:300]}"
          f"\n  expected {exp} -> stat {se}\n  predicted {pred} -> stat {sp} (server fn agrees: {pred == srv})"
          f"\n  reported location ({'root_uri' if up else 'uri'}) {root_uri}\n  files under predicted: {landed[:8]}"
          f"\n  ls parent ({len(sibs)}): {sibs}\n  {'OK' if ok else 'MISMATCH'}", flush=True)

print("\n######## A table: key base (expected) | via | HTTP | actual base (= predicted) | stat exp/pred | reported location (add root_uri, write uri) = pred | files", flush=True)
for key, via, code, exp, pred, se, sp, ru, landed, ok in rows:
    print(f"| {base(key)} | {via} | {code} | {'same' if pred == exp else base(pred)} | {se}/{sp} | "
          f"{'-' if ru is None else ru.rstrip('/') == pred} | {', '.join(landed[:3])}{' ...' if len(landed) > 3 else ''} | {'OK' if ok else 'MISMATCH'} |", flush=True)

print("\n######## A2: collisions (two keys, one stored folder: the later add replaced the earlier)", flush=True)
for a, b in [(T1946 + "[TKT-1946] Implementing the production gate - ACME JIRA.pdf", synthetic[0]),
             ("JasperHG90/local/client-acme/context/TKT-572/datadog/Teams _ Datadog.pdf", synthetic[1])]:
    pa, pb = (predict(f"{R}/{k.split('/', 2)[1]}/{k.split('/', 2)[2]}") for k in (a, b))
    first = next(r[8] for r in rows if r[0] == a)
    now = files_under(pa)
    print(f"  {base(a)!r} and {base(b)!r} -> same folder {pa == pb}: {base(pa)}\n"
          f"    after the first add: {first}\n    after the second add: {now}", flush=True)

print("\n######## B: text-folder ghost", flush=True)


def listed(dir_):
    return any(e.get("uri", "").rstrip("/") == dir_ for e in ls(parent(dir_)) or [])


def ghost(label, dir_, names, delete_uris):
    for n in names:
        print(f"  write {n}: {write(dir_ + '/' + n, '# ghost test ' + n + '\n')[0]}")
    print(f"  ls dir after writes: {[base(e['uri'].rstrip('/')) for e in ls(dir_) or []]}")
    for u in delete_uris:
        print(f"  DELETE {base(u)} (non-recursive): {delete(u, False)}")
    left = ls(dir_)
    print(f"  ls dir after file deletes: {None if left is None else [base(e['uri'].rstrip('/')) for e in left]}")
    print(f"  DELETE dir recursive: {delete(dir_, True)}")
    seen = []
    for wait in (0, 5, 30):
        time.sleep(wait - (seen[-1][0] if seen else 0))
        seen.append((wait, listed(dir_), stat(dir_)[0], ls(dir_)))
        print(f"  +{wait}s: listed in parent {seen[-1][1]}, stat {seen[-1][2]}, ls dir {seen[-1][3]}", flush=True)
    print(f"[{label}] folder still listed after recursive delete: {seen[-1][1]}", flush=True)
    return seen[-1][1]


F = R + "/ghost"
g1 = ghost("B1 plain names", F + "/plain-folder", ["only.md"], [F + "/plain-folder/only.md"])
g2 = ghost("B2 two plain files", F + "/two-folder", ["a.md", "b.txt"], [F + "/two-folder/a.md", F + "/two-folder/b.txt"])
prod = F + "/redesign-sprint-ai-native-domain-finance"
names = ["Week 1- As-Is Narrative.md", "Week 1- Intake.md"]
print("  B3 is the production folder: the consumer deletes the RAW uris (with spaces), which do not exist.", flush=True)
g3 = ghost("B3 consumer deletes raw names", prod, names, [prod + "/" + n for n in names])
g4 = ghost("B4 deletes sanitized names", F + "/sanitized-folder", names, [predict(F + "/sanitized-folder/" + n) for n in names])

print("\n######## summary", json.dumps({"keys": len(rows), "mismatch": mismatch,
                                         "ghost": {"B1": g1, "B2": g2, "B3": g3, "B4": g4}}), flush=True)
sys.exit(0 if mismatch == 0 else 1)
