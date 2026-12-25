"""R3: does a $0 org pricing definition make OpenObserve v1.2.0 mark these models' spans cost_status 'free'?

Pushes one definition per model in the shape the plan's model_pricing.json would hold: a pattern matching the
whole name with or without a <provider>/ prefix, one Default tier with input and output 0. inkling-2-small is
first created with a wrong price and then PUT to $0, to exercise the update path. deepseek-v4.1-flash also
matches a built-in priced definition, so it shows whether the org one wins. clef:27b gets no definition (control).
Calls go through Bifrost 2.7.0 (ollama provider for chat, embark for embeddings) and the planned transform.
Exits 0 only when every check passes.
"""

import json
import re
import sys
import time

from harness import (LABEL, O2, ROOT, by_label, call, chat, check, cleanup, create_vk, embed, llm_spans,
                     put_agent_mapping, results, sessions, start_stack, wait_ingest)

API = "/api/default/llm/models"
FREE = ["inkling-2-small", "deepseek-v4.1-flash", "gpt-oss:120b", "embedding"]


def definition(model, price=0.0):
    return {"name": f"Lab flat-fee {model}", "match_pattern": f"^(?:[^/]+/)?{re.escape(model)}$", "enabled": True,
            "description": "spike: invented $0 definition",
            "tiers": [{"name": "Default", "prices": {"input": price, "output": price}}]}


try:
    start_stack()
    put_agent_mapping()
    vk = create_vk("vk-pricer")

    ids = {}
    for m in FREE:
        s, b = call(O2, "POST", API, ROOT, definition(m, 1e-6 if m == "inkling-2-small" else 0.0))
        print(f"POST {m}: {s} {b[:300]}", flush=True)
        check(f"POST definition for {m} accepted", s in (200, 201), s)
        ids[m] = json.loads(b).get("id") if s in (200, 201) else None
    s, b = call(O2, "POST", API, ROOT, definition("embedding"))
    check("POST with a taken name is refused", s and s >= 400, f"{s} {b[:200]}")
    s, b = call(O2, "PUT", f"{API}/{ids['inkling-2-small']}", ROOT, definition("inkling-2-small"))
    print("PUT inkling-2-small to $0:", s, b[:300], flush=True)
    check("PUT to an all-zero tier accepted", s == 200, s)
    s, b = call(O2, "GET", API, ROOT)
    org = {d["name"]: d for d in json.loads(b) if d.get("source") == "org"} if s == 200 else {}
    for name, d in org.items():
        print(f"  org def {name}: pattern={d['match_pattern']} tiers={d['tiers']}")
    check("GET lists 4 org definitions, all tiers $0", len(org) == 4 and all(
        v == 0 for d in org.values() for t in d["tiers"] for v in t["prices"].values()), len(org))
    time.sleep(5)

    for m in ("inkling-2-small", "deepseek-v4.1-flash", "gpt-oss:120b", "clef:27b"):
        chat(vk, f"ollama/{m}", {LABEL: m})
    embed(vk, headers={LABEL: "embedding"})
    wait_ingest(25)
    groups = by_label(__import__("harness").spans())
    status = {}
    for m in FREE + ["clef:27b"]:
        ls = llm_spans(groups.get(m, []))
        h = ls[0] if ls else {}
        status[m] = h.get("gen_ai_usage_cost_status")
        print(f"  {m}: LLM spans={len(ls)} request_model={h.get('gen_ai_request_model')} "
              f"response_model={h.get('gen_ai_response_model')} cost_status={status[m]} cost={h.get('gen_ai_usage_cost')} "
              f"pricing cols={ {k: v for k, v in h.items() if 'pric' in k or 'cost' in k} }", flush=True)
    for m in FREE:
        check(f"{m} span is cost_status 'free'", status[m] == "free", status[m])
    check("clef:27b (no definition) stays 'unpriced'", status["clef:27b"] == "unpriced", status["clef:27b"])
    sessions()
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
