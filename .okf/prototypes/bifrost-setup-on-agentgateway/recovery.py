"""When does a key that returned 429 get calls again, with and without traffic in between?"""
from lib import *

B, K = G["agentgateway"]
def burst(n):
    codes = collections.Counter(http("POST", B + "/v1/chat/completions", chat("ollama/gemma4:31b", max_tokens=3), {"authorization": "Bearer " + K["hermes"]})[0] for _ in range(n))
    keys = collections.Counter(x["key"] for x in log()); reset()
    return f"{dict(codes)} second key got {keys['up-ollama-second']} of {sum(keys.values())}"

reset(); print("healthy, 4 bursts of 40:", [burst(40) for _ in range(4)])
for gap in (10, 45, 90):
    reset(fail_key="up-ollama-second", status=429); print(f"\n429 on the second key: {burst(10)}. Then one burst of 20 every {gap} s:"); t0 = time.time()
    for _ in range(max(2, 90 // gap)):
        time.sleep(gap); print(f"  {time.time() - t0:.0f} s: {burst(20)}")
    for _ in range(3): time.sleep(2); print(f"  {time.time() - t0:.0f} s: {burst(20)}")
