# R1: does Chromium run under gVisor with no capability and Docker's default /dev/shm?
start()
s = search("how do heat pumps work", "en")
for w in show(s, "search"):
    print("  ", w["url"][:100], "|", w["title"][:60])
print("result pages asked, and failures:", renders([s]))
ps = docker("exec", NAME, "sh", "-c", "for p in /proc/[0-9]*; do tr '\\0' ' ' < $p/cmdline; echo; done")
pages = {}
# The text of quotes.toscrape.com/js exists only after its JavaScript ran.
for label, url, force in (("static", "https://example.com/", False),
                          ("browser", "https://quotes.toscrape.com/js/", True)):
    r = post("/extract", {"urls": [url], "force_render": force})
    d = (r.get("data") or [{}])[0]
    pages[label] = d
    print(f"{label}: method {d.get('method')}, {len(d.get('content') or '')} chars, {r['_s']:.1f} s", d.get("error") or r.get("error") or "")
ps = docker("exec", NAME, "sh", "-c", "for p in /proc/[0-9]*; do tr '\\0' ' ' < $p/cmdline; echo; done")
print("browser flags seen:", sorted(set(re.findall(r"--(?:no-sandbox|disable-dev-shm-usage|single-process|no-zygote|disable-gpu)\b", ps))))
print("capabilities in the container:", docker("exec", NAME, "grep", "CapEff", "/proc/1/status"))
print("kernel:", docker("exec", NAME, "sh", "-c", "head -c 80 /proc/version; df -h /dev/shm | tail -1"))
log = subprocess.run(["docker", "logs", NAME], capture_output=True, text=True)
for l in (log.stdout + log.stderr).splitlines():
    if re.search("WARN|ERROR|Traceback|Xvfb|crash", l):
        print("log:", l[:250])
b = pages["browser"]
ok = str(b.get("method", "")).startswith("browser") and "Einstein" in (b.get("content") or "")
served = any(v["status"] in ("ok", "no_results") for v in engines(s).values())
print("browser page rendered:", ok, "| a search engine's page rendered:", served)
sys.exit(0 if ok and served else 1)
