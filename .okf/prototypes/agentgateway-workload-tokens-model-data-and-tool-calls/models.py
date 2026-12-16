"""What callers see of config/models.json, and whether an edit needs a restart."""
from lib import *
def ls(h): return J(http("GET", GW + "/v1/models", None, h)[1]).get("data")
K = bear("vk-laptop")
for m in ls(K) or []: print(json.dumps(m))
print("as hermes:", [m["id"] for m in ls(bear(mint("hermes", "hermes"))) or []]); print("as ci-demo:", [m["id"] for m in ls(bear(mint("ci-demo", "ci-demo"))) or []]); print("no credential:", http("GET", GW + "/v1/models")[0])
print("one model:", http("GET", GW + "/v1/models/ollama/big", None, K))
c = json.load(open("config/models.json")); c["providers"]["ollama"]["models"]["small"]["limits"]["context"] = 999
open("work/cfg/models.json", "w").write(json.dumps(c))
for i in range(40):
    if any(m.get("context_length") == 999 for m in ls(K) or []): print(f"catalog edit seen within {i + 1} s, no restart"); break
    time.sleep(1)
else: print("catalog edit not seen in 40 s")
open("work/cfg/models.json", "w").write("{broken"); time.sleep(5); print("broken file, small's context:", [m.get("context_length") for m in ls(K) or [] if m["id"] == "ollama/small"])
open("work/cfg/models.json", "w").write(open("config/models.json").read())
