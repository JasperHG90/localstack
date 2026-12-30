import json, subprocess, sys, time
sys.path.insert(0, "/tmp/mactools")
import server as s
def t(name, f):
    a = time.time()
    try: print(name, f(), f"{time.time()-a:.1f}s")
    except s.Refused as e: print(name, "REFUSED", str(e)[:110])
    except Exception as e: print(name, "BROKEN", type(e).__name__, str(e)[:160])
t("permissions", s.permissions)
def mail():
    m = s.mail_search(days=3650, limit=100); r = 0; empty = 0; bad = 0
    for x in m:
        try: b = s.mail_read(x["id"]); r += 1; empty += not b["text"].strip()
        except s.Refused: bad += 1
    return len(m), "read", r, "without text", empty, "missing", bad
t("mail", mail)
def notes():
    n = s.notes_search(limit=100); e = sum(not s.notes_read(x["id"])["text"].strip() for x in n)
    title = sum(s.notes_read(x["id"])["text"].strip().startswith((x["title"] or "")[:15].strip()) for x in n)
    return len(n), "without text", e, "text starts with title", title
t("notes", notes)
def msgs():
    c = s.messages_chats(limit=100); n = e = 0
    for x in c[:40]:
        for m in s.messages_read(x["id"], 100): n += 1; e += not m["text"].strip() and not m["attachment"]
    return len(c), "messages", n, "empty without attachment", e
t("messages", msgs)
t("whatsapp", lambda: len(s.whatsapp_chats()))
t("files", lambda: len(s.files_list("Documents")))
