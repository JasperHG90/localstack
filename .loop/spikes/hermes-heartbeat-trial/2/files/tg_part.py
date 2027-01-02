# ---------------------------------------------------------------- stand-in Telegram Bot API
UPDATES, NEXT, SENT = [], [1], []
def png():
    raw = b"".join(b"\0" + b"\x80" * 24 for _ in range(8))
    def chunk(k, d): return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
CHAT = {"id": ME, "type": "private", "first_name": "Op"}

class Telegram(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def answer(self, result, ok=True):
        data = json.dumps({"ok": ok, "result": result} if ok else {"ok": False, "error_code": 400, "description": result}).encode()
        try:
            self.send_response(200 if ok else 400); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass
    def do_GET(self):
        data = b"OggS" + b"\0" * 400 if self.path.endswith(".oga") else png()
        self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        kind = self.headers.get("Content-Type", "")
        if "json" in kind: form = json.loads(raw or b"{}")
        elif "multipart" in kind:
            form = {}
            for p in BytesParser().parsebytes(b"Content-Type: " + kind.encode() + b"\r\n\r\n" + raw).walk():
                if name := p.get_param("name", header="content-disposition"): form[name] = (p.get_payload(decode=True) or b"").decode("utf-8", "replace")
        else: form = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
        method = self.path.rsplit("/", 1)[-1].lower()
        if method == "getupdates":
            offset, until = int(form.get("offset") or 0), time.time() + min(float(form.get("timeout") or 0), 3)
            while True:
                with LOCK:
                    if offset > 0: UPDATES[:] = [u for u in UPDATES if u["update_id"] >= offset]
                    ready = list(UPDATES)
                if ready or time.time() > until: return self.answer(ready)
                time.sleep(.05)
        if method == "getme":
            return self.answer({"id": 42, "is_bot": True, "first_name": "Bot", "username": "invented_bot", "can_join_groups": True,
                                "can_read_all_group_messages": False, "supports_inline_queries": False})
        if method == "getwebhookinfo": return self.answer({"url": "", "has_custom_certificate": False, "pending_update_count": 0})
        if method == "getchat": return self.answer({**CHAT, "accent_color_id": 0, "max_reaction_count": 1, "accepted_gift_types": {k: False for k in ("unlimited_gifts", "limited_gifts", "unique_gifts", "premium_subscription", "gifts_from_channels")}})
        if method == "getfile": return self.answer({"file_id": form["file_id"], "file_unique_id": "u" + form["file_id"], "file_size": 404, "file_path": "voice/v.oga" if form["file_id"] == "voice" else "photos/p.png"})
        if method == "createforumtopic": return self.answer("Bad Request: the chat is not a forum", ok=False)
        if method.startswith("send") and method != "sendchataction" or method.startswith("editmessage"):
            with LOCK:
                SENT.append(str(form.get("text", ""))[:200]); NEXT[0] += 1; mid = NEXT[0]
            return self.answer({"message_id": int(form.get("message_id") or mid), "date": int(time.time()), "chat": CHAT, "text": form.get("text", "x")})
        return self.answer(True)

def say(text=None, **extra):
    with LOCK:
        NEXT[0] += 1; n = NEXT[0]
        message = {"message_id": n, "date": int(time.time()), "chat": CHAT,
                   "from": {"id": ME, "is_bot": False, "first_name": "Op"}, **extra}
        if text is not None:
            message["text"] = text
            if text.startswith("/"): message["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        UPDATES.append({"update_id": n, "message": message})
    log("operator sends:", text or extra.get("caption") or "(voice)")

