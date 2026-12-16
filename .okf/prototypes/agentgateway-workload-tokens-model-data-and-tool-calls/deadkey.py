"""One of two keys answers 429. Does any metric show which?"""
from lib import *
import collections, re
H = bear(mint("hermes", "hermes"))
def metrics(): return [l for l in http("GET", "http://localhost:35020/metrics")[1].decode().splitlines() if l.startswith("agentgateway_requests_total") and "ollama/big" in l + "ollama/big" and 'caller="hermes"' in l]
for label, path in (("both keys fine", "/_reset"), ("key up-a answers 429", "/_fail/up-a")):
    http("GET", UP + path); before = metrics()
    r = collections.Counter(http("POST", GW + "/v1/chat/completions", chat("ollama/big"), H)[0] for _ in range(20))
    print(label, "| callers saw", dict(r), "| provider saw", dict(collections.Counter(x["auth"] for x in J(http("GET", UP + "/_log")[1]))))
    for l in metrics():
        if l not in before: print("   ", re.sub(r"^\S+?\{", "{", l))
http("GET", UP + "/_reset")
s, b = http("GET", "http://localhost:35020/metrics")
print("series naming a key:", [l[:260] for l in b.decode().splitlines() if "key-a" in l or "key-b" in l][:6])
