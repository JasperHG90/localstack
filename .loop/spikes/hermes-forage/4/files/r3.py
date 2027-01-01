# R3: 12 ordinary queries one after another, with forage's default engines (google, bing, duckduckgo).
import statistics

BUDGET = 15  # no new query once this many result pages were asked: one query can cost five
QS = [("best way to descale a kettle", "en"), ("difference between tcp and udp", "en"),
      ("when does daylight saving time start in europe 2027", "en"), ("postgres index types explained", "en"),
      ("sourdough starter not rising", "en"), ("latest stable linux kernel version", "en"),
      ("hoe laat gaat de zon onder in januari", "nl"), ("verschil tussen hypotheekvormen", "nl"),
      ("beste tijd om tulpenbollen te planten", "nl"), ("openingstijden rijksmuseum", "nl"),
      ("fiets lekke band plakken stappen", "nl"), ("wat is de btw op boeken", "nl")]
start()
results, rows = [], []
for q, lang in QS:
    n, _ = renders(results)
    if n > BUDGET:
        print(f"stopped: {n} result pages asked")
        break
    r = search(q, lang)
    results.append(r)
    web = show(r, f"[{lang}] {q}")
    eng = engines(r)
    usable = [w for w in web if w.get("url")]
    rows.append((r["_s"], len(web), len(usable), eng))
    print(f"    with a URL {len(usable)}, url_source {sorted(w.get('url_source', '') for w in web)}, no-URL count per engine", {k: v.get("url_fallback", 0) for k, v in eng.items()})
    for w in web[:3]:
        print("    -", (w.get("url") or "(no url)")[:80], "|", w["title"][:60])
    time.sleep(3)
n, bad = renders(results)
print(f"\n{len(rows)} queries, {n} result pages asked, failed pages: {bad or 'none'}")
for e in ("google", "bing", "duckduckgo"):
    seen = [x[3][e] for x in rows if e in x[3]]
    print(f"{e}: asked in {len(seen)} queries, answered {sum(v['status'] == 'ok' for v in seen)}, challenged pages {sum(b == (e, 'challenge') for b in bad)}")
if rows:
    t = [x[0] for x in rows]
    print(f"time: median {statistics.median(t):.1f} s, fastest {min(t):.1f} s, slowest {max(t):.1f} s")
    print(f"results: {sum(x[1] for x in rows)} in all, {sum(x[2] for x in rows)} with a URL, of {5 * len(rows)} asked")
fine = sum(x[2] >= 3 for x in rows)
print(f"queries with 3 or more results that have a URL: {fine} of {len(rows)}")
sys.exit(0 if len(rows) == 12 and fine >= 11 else 1)
