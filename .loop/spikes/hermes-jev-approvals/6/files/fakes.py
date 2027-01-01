"""A made-up Telegram Bot API and a made-up model, both on loopback, that record what they get."""
import json, queue, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Base(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def body(self):
        if "chunked" in self.headers.get("Transfer-Encoding", ""):
            out = b""
            while size := int(self.rfile.readline().strip() or b"0", 16):
                out += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
            return out
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def reply(self, code, data, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass


def serve(handler):
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]


class Telegram:
    def __init__(self):
        self.calls, self.updates, self.n, self.update_id = [], queue.Queue(), 1000, 1
        outer = self

        class H(Base):
            def do_POST(self):
                raw = self.body()
                method = self.path.rsplit("/", 1)[-1].split("?")[0]
                ctype = self.headers.get("Content-Type", "")
                if "json" in ctype:
                    args = json.loads(raw or b"{}")
                elif "multipart" in ctype:
                    args = {"multipart": raw.decode("utf-8", "replace")}
                else:
                    args = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode()).items()}
                if method == "getUpdates":
                    out = []
                    try:
                        out.append(outer.updates.get(timeout=min(float(args.get("timeout") or 0), 2)))
                        while True:
                            out.append(outer.updates.get_nowait())
                    except queue.Empty:
                        pass
                    result = out
                else:
                    outer.calls.append((time.time(), method, args))
                    result = outer.answer(method, args)
                self.reply(200, json.dumps({"ok": True, "result": result}).encode())
            do_GET = do_POST

        self.port = serve(H)

    def answer(self, method, args):
        if method == "getMe":
            return {"id": 42, "is_bot": True, "first_name": "Bot", "username": "spike_bot",
                    "can_join_groups": True, "can_read_all_group_messages": False, "supports_inline_queries": False}
        if method.startswith(("send", "editMessage")) and method not in ("sendChatAction", "sendMessageDraft"):
            self.n += 1
            return {"message_id": self.n, "date": int(time.time()), "text": args.get("text", ""),
                    "chat": {"id": int(args.get("chat_id") or 0), "type": "private"}}
        if method == "getWebhookInfo":
            return {"url": "", "has_custom_certificate": False, "pending_update_count": 0}
        if method in ("getMyCommands", "getForumTopicIconStickers"):
            return []
        return True

    def type(self, text, user=111, quoted=None):
        self.update_id += 1
        self.n += 1
        m = {"message_id": self.n, "date": int(time.time()), "text": text,
             "chat": {"id": user, "type": "private", "first_name": "U"},
             "from": {"id": user, "is_bot": False, "first_name": "U"}}
        if quoted:
            m["reply_to_message"] = {"message_id": 5, "date": 1, "text": quoted, "chat": m["chat"],
                                     "from": {"id": 42, "is_bot": True, "first_name": "Bot", "username": "spike_bot"}}
        if text.startswith("/"):
            m["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        self.updates.put({"update_id": self.update_id, "message": m})

    def texts(self, since=0.0):
        return [(m, a.get("text") or a.get("rich_message") or a.get("multipart") or "", a) for t, m, a in self.calls
                if t >= since and m.startswith(("send", "editMessage")) and m != "sendChatAction"]


class Model:
    """Follows a script named [[like-this]] in the newest user message that names one."""

    def __init__(self, scripts):
        self.requests, self.scripts = [], scripts
        outer = self

        class H(Base):
            def do_GET(self):
                self.reply(200, json.dumps({"object": "list", "data": [{"id": "fake-model", "object": "model"}]}).encode())

            def do_POST(self):
                req = json.loads(self.body())
                outer.requests.append((time.time(), req))
                msg = outer.next(req)
                base = {"id": "x", "created": 1, "model": "fake-model"}
                use = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
                end = "tool_calls" if msg.get("tool_calls") else "stop"
                if not req.get("stream"):
                    self.reply(200, json.dumps({**base, "object": "chat.completion", "usage": use, "choices": [
                        {"index": 0, "message": msg, "finish_reason": end}]}).encode())
                    return
                for i, c in enumerate(msg.get("tool_calls") or []):
                    c["index"] = i
                parts = [{"choices": [{"index": 0, "delta": msg, "finish_reason": None}]},
                         {"choices": [{"index": 0, "delta": {}, "finish_reason": end}]}, {"choices": [], "usage": use}]
                data = "".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", **p}) + "\n\n" for p in parts)
                self.reply(200, (data + "data: [DONE]\n\n").encode(), "text/event-stream")

        self.port = serve(H)

    @staticmethod
    def text(m):
        c = m.get("content") or ""
        return c if isinstance(c, str) else " ".join(p.get("text", "") for p in c if isinstance(p, dict))

    def next(self, req):
        msgs, name, at = req["messages"], None, 0
        for i, m in enumerate(msgs):
            if m["role"] == "user" and "[ASYNC DELEGATION" in self.text(m):
                name, at = "dnext", i
            elif m["role"] == "user":
                for k in self.scripts:
                    if f"[[{k}]]" in self.text(m):
                        name, at = k, i
        done = [m for m in msgs[at:] if m["role"] == "assistant" and m.get("tool_calls")]
        if not req.get("tools") or name is None or len(done) >= len(self.scripts[name]):
            return {"role": "assistant", "content": f"final answer {name}"}
        step = self.scripts[name][len(done)]
        results = [self.text(m) for m in msgs[at:] if m["role"] == "tool"]
        step = step(results) if callable(step) else step
        return {"role": "assistant", "content": None, "tool_calls": [
            {"id": f"c{len(msgs)}_{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
            for i, (n, a) in enumerate(step)]}
