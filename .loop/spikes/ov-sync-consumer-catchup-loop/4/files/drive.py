"""ov-sync-consumer-catchup-loop plan findings p1 and p4, as lab/jasper via OIDC on OpenViking v0.5.6-2.
Every add is the consumer's: temp_upload, then POST /api/v1/resources
{temp_file_id, to: D/name, source_name: name, wait: true, timeout: T}.
 A (p1) for each file type outside content/write's allow-list: add twice, each time to a fresh D/name.
   Record status, error text, the files left under D/name (any depth), and whether both tries agree.
 B (p4) chat calls slowed so the add outlasts its own `timeout`: B1 timeout 5 with a ~30 s add,
   B2 timeout 120 with a ~200 s add. Record status, elapsed time, body, and the files under D/name after.
Exit 0 when every type in A and both B cases produced a recorded result (the answer, whatever it is)."""
import io, json, random, sys, time, zipfile
import httpx
from PIL import Image, ImageDraw, PngImagePlugin

OV = "http://ov:1933"
R = "viking://user/jasper/resources/spike/types"
c = httpx.Client(timeout=900)
tok = httpx.get("http://fake:8000/mint", params={"ov_account": "lab", "ov_user": "jasper"}).json()["token"]
H = {"Authorization": "Bearer " + tok}


def pdf_bytes():
    text = b"BT /F1 18 Tf 72 720 Td (Spike PDF about catchup loops) Tj ET"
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


def image(w, h, seed, fmt, **kw):
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for _ in range(200):
        x, y = rnd.randrange(w), rnd.randrange(h)
        d.rectangle([x, y, x + rnd.randrange(5, 120), y + rnd.randrange(5, 80)],
                    outline=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)), width=3)
    d.text((10, 10), "diagram box", fill=(0, 0, 0))
    b = io.BytesIO()
    im.save(b, fmt, **kw)
    return b.getvalue()


def excalidraw_png():
    info = PngImagePlugin.PngInfo()
    info.add_text("application/vnd.excalidraw+json", json.dumps({"type": "excalidraw", "version": 2, "elements": []}))
    return image(600, 400, 7, "PNG", pnginfo=info)


def ooxml(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, s in files.items():
            z.writestr(n, s)
    return b.getvalue()


CT = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>%s</Types>'
REL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>'
OD = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"


def docx():
    return ooxml({
        "[Content_Types].xml": CT % '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
        "_rels/.rels": REL % f'<Relationship Id="rId1" Type="{OD}" Target="word/document.xml"/>',
        "word/document.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Spike docx about the catchup loop</w:t></w:r></w:p></w:body></w:document>'})


def xlsx():
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    return ooxml({
        "[Content_Types].xml": CT % ('<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                                     '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'),
        "_rels/.rels": REL % f'<Relationship Id="rId1" Type="{OD}" Target="xl/workbook.xml"/>',
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": REL % '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>catchup</t></is></c><c r="B1"><v>42</v></c></row></sheetData></worksheet>'})


def pptx():
    p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    return ooxml({
        "[Content_Types].xml": CT % ('<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
                                     '<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'),
        "_rels/.rels": REL % f'<Relationship Id="rId1" Type="{OD}" Target="ppt/presentation.xml"/>',
        "ppt/presentation.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentation xmlns:p="{p}" xmlns:r="{r}"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst><p:sldSz cx="9144000" cy="6858000"/></p:presentation>',
        "ppt/_rels/presentation.xml.rels": REL % '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>',
        "ppt/slides/slide1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sld xmlns:p="{p}" xmlns:a="{a}" xmlns:r="{r}"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/><p:sp><p:nvSpPr><p:cNvPr id="2" name="T"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:p><a:r><a:t>Spike slide about the catchup loop</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>'})


def zipped():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("notes/readme.md", "# Zipped notes\n\nA markdown file inside a zip.\n")
        z.writestr("notes/data.csv", "a,b\n1,2\n")
    return b.getvalue()


DS_STORE = b"\x00\x00\x00\x01Bud1" + b"\x00\x00\x10\x00\x00\x00\x08\x00" + bytes(random.Random(3).randrange(256) for _ in range(6132))

SAMPLES = [
    ("doc.pdf", pdf_bytes()),
    ("page.html", b"<!doctype html><html><head><title>Spike</title></head><body><h1>Catchup</h1><p>Text.</p></body></html>\n"),
    ("data.csv", b"name,size\nalpha,1\nbeta,2\n"),
    ("flow.drawio", b'<mxfile host="app.diagrams.net"><diagram id="p1" name="Page-1"><mxGraphModel><root><mxCell id="0"/>'
                    b'<mxCell id="1" parent="0"/><mxCell id="2" value="Consumer" vertex="1" parent="1"><mxGeometry x="40" '
                    b'y="40" width="120" height="60" as="geometry"/></mxCell></root></mxGraphModel></diagram></mxfile>\n'),
    ("shot.png", image(400, 300, 1, "PNG")),
    ("photo.jpg", image(400, 300, 2, "JPEG")),
    ("photo.jpeg", image(400, 300, 4, "JPEG")),
    ("anim.gif", image(200, 150, 5, "GIF")),
    ("pic.webp", image(200, 150, 6, "WEBP")),
    ("sketch.excalidraw.png", excalidraw_png()),
    ("icon.svg", b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><title>Spike icon</title>'
                 b'<rect x="10" y="10" width="80" height="80" fill="#c33"/><text x="20" y="55">ov</text></svg>\n'),
    ("run.sh", b"#!/usr/bin/env bash\nset -euo pipefail\necho 'catchup spike'\n"),
    (".gitignore", b"__pycache__/\n*.pyc\n.venv/\n"),
    ("LICENSE", b"MIT License\n\nCopyright (c) 2026 Spike\n\nPermission is hereby granted, free of charge, to any person.\n"),
    ("Makefile", b"all:\n\techo catchup\n"),
    (".DS_Store", DS_STORE),
    ("report.docx", docx()),
    ("sheet.xlsx", xlsx()),
    ("deck.pptx", pptx()),
    ("bundle.zip", zipped()),
    ("blank.csv", b"   \n\n  \t\n"),
    ("blob.bin", bytes(random.Random(9).randrange(256) for _ in range(4096))),
]


def ls(uri):
    r = c.get(OV + "/api/v1/fs/ls", headers=H, params={"uri": uri, "show_all_hidden": "true", "node_limit": "1000", "offset": "0"})
    if r.status_code != 200:
        return None
    res = r.json().get("result")
    return res if isinstance(res, list) else (res or {}).get("items") or []


def tree(uri, base=None, acc=None):
    base, acc = base or uri, [] if acc is None else acc
    for e in ls(uri) or []:
        u = e.get("uri", "").rstrip("/")
        isdir = e.get("isDir", e.get("is_dir"))
        acc.append(u.removeprefix(base + "/") + ("/" if isdir else ""))
        if isdir:
            tree(u, base, acc)
    return sorted(acc)


def files_of(t):
    return [p for p in t if not p.endswith("/")]


def add(d, name, data, timeout=120, client_timeout=900):
    r = c.post(OV + "/api/v1/resources/temp_upload", headers=H, files={"file": (name, data, "application/octet-stream")})
    if r.status_code != 200:
        return r.status_code, "temp_upload: " + r.text[:300], 0.0
    tid = r.json()["result"]["temp_file_id"]
    t0 = time.time()
    r = c.post(OV + "/api/v1/resources", headers=H, timeout=client_timeout,
               json={"temp_file_id": tid, "to": f"{d}/{name}", "source_name": name, "wait": True, "timeout": timeout})
    return r.status_code, r.text, time.time() - t0


def err_text(code, body):
    if code == 200:
        return ""
    try:
        e = json.loads(body).get("error") or {}
        return f"{e.get('code')}: {e.get('message')}"[:220]
    except Exception:
        return body[:220]


answered = {}
print("######## A (p1): each type added twice, each to a fresh D/name", flush=True)
rows = []
for name, data in SAMPLES:
    tries = []
    for i in (1, 2):
        d = f"{R}/try{i}"
        code, body, took = add(d, name, data)
        t = tree(f"{d}/{name}")
        tries.append((code, err_text(code, body), t))
        print(f"[{name}] try {i}: {len(data)} B, add HTTP {code} in {took:.1f}s {err_text(code, body)}\n"
              f"  D/{name} holds {len(files_of(t))} file(s): {t}", flush=True)
    (c1, e1, t1), (c2, e2, t2) = tries
    det = c1 == c2 and e1.replace("/try1/", "/tryN/") == e2.replace("/try2/", "/tryN/") and files_of(t1) == files_of(t2)
    rows.append((name, c1, e1, len(files_of(t1)), files_of(t1), det))
    answered[name] = True

print("\n######## A table: name | status | files under D/name (try 1) | same on retry | error", flush=True)
for name, code, e, n, f, det in rows:
    payload = [p for p in f if not p.rsplit("/", 1)[-1].startswith(".")]
    print(f"| {name} | {code} | {n} ({', '.join(payload) or 'no payload'}) | {'yes' if det else 'NO'} | {e} |", flush=True)


def slow_add(label, d, name, data, delay, timeout):
    httpx.get("http://fake:8080/delay", params={"s": str(delay), "kind": "chat"})
    code, body, took = add(d, name, data, timeout=timeout)
    httpx.get("http://fake:8080/delay", params={"s": "0"})
    print(f"[{label}] chat calls slowed to {delay}s, add timeout={timeout}: HTTP {code} after {took:.1f}s\n  body: {body[:600]}", flush=True)
    t0, t = time.time(), []
    while time.time() - t0 < 300:
        t = tree(f"{d}/{name}")
        if files_of(t) and any(p.endswith(".overview.md") or p.endswith(".abstract.md") for p in t):
            break
        time.sleep(2)
    print(f"  D/{name} {time.time() - t0:.0f}s after the response holds {len(files_of(t))} file(s): {t}", flush=True)
    answered[label] = True
    return code, took


print("\n######## B (p4): add outlasts its own `timeout`", flush=True)
counts0 = httpx.get("http://fake:8080/counts").json()
slow_add("B1", R + "/slow1", "page.html", SAMPLES[1][1], 10, 5)
slow_add("B2", R + "/slow2", "shot.png", SAMPLES[4][1], 70, 120)
print("  fake counts before B:", json.dumps(counts0), "\n  after B:", httpx.get("http://fake:8080/counts").text, flush=True)

print("\n######## summary", json.dumps({"answered": len(answered), "expected": len(SAMPLES) + 2}), flush=True)
sys.exit(0 if len(answered) == len(SAMPLES) + 2 else 1)
