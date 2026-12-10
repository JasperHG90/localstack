"""A fake Loki push endpoint: decodes snappy+protobuf pushes, appends to /out/pushes.jsonl.

Each line written is {"labels": "{...}", "line": "..."} for one entry. Standard
library only: raw snappy and the few protobuf fields of PushRequest are
decoded by hand.
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer


def varint(b, i):
    n = shift = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << shift
        shift += 7
        if c < 0x80:
            return n, i


def snappy(b):
    n, i = varint(b, 0)
    out = bytearray()
    while i < len(b):
        tag = b[i]
        i += 1
        kind = tag & 3
        if kind == 0:
            ln = tag >> 2
            if ln >= 60:
                k = ln - 59
                ln = int.from_bytes(b[i:i + k], "little")
                i += k
            ln += 1
            out += b[i:i + ln]
            i += ln
            continue
        if kind == 1:
            ln = ((tag >> 2) & 7) + 4
            off = ((tag >> 5) << 8) | b[i]
            i += 1
        elif kind == 2:
            ln = (tag >> 2) + 1
            off = int.from_bytes(b[i:i + 2], "little")
            i += 2
        else:
            ln = (tag >> 2) + 1
            off = int.from_bytes(b[i:i + 4], "little")
            i += 4
        for _ in range(ln):
            out.append(out[-off])
    assert len(out) == n
    return bytes(out)


def fields(b):
    i = 0
    while i < len(b):
        key, i = varint(b, i)
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 2:
            ln, i = varint(b, i)
            v = b[i:i + ln]
            i += ln
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
        else:
            raise ValueError(wt)
        yield num, v


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        rows = []
        for num, stream in fields(snappy(body)):
            if num != 1:
                continue
            labels, lines = "", []
            for n2, v2 in fields(stream):
                if n2 == 1:
                    labels = v2.decode()
                elif n2 == 2:
                    meta = []
                    line = ""
                    for n3, v3 in fields(v2):
                        if n3 == 2:
                            line = v3.decode()
                        elif n3 == 3:
                            meta.append({k: v.decode() for k, v in
                                         zip(("name", "value"), [x for _, x in fields(v3)])})
                    lines.append((line, meta))
            rows += [{"labels": labels, "line": ln, "structured_metadata": m} for ln, m in lines]
        with open("/out/pushes.jsonl", "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


HTTPServer(("0.0.0.0", 3100), H).serve_forever()
