"""R3: does OpenObserve Enterprise v1.2.0 take an agent mapping that reads the agent name from
Bifrost's virtual key, and does its Agents API then list the key's name?
Endpoints from the v1.2.0 UI bundle: GET/PUT /api/{org}/settings/gen_ai/agent_mapping (body: agent_name_fields,
agent_id_fields, env_fields, version_fields) and GET /api/{org}/gen_ai/agents?start_time&end_time.
Order: a call with key agent-zero before any PUT (does a mapping apply to old spans?), PUT the dotted
form ["bifrost.virtual_key.name"] and call with agent-alpha, then PUT the column form
["bifrost_virtual_key_name"] and call with agent-beta.
The Agents API lags ingest, so each form is polled for up to 150 s.
Exits 0 only when the Agents API lists a virtual key name under some field form.
"""

import json
import sys
import time

from harness import (O2, ROOT, call, check, chat, cleanup, create_vk, get, results, spans, start_bifrost,
                     start_o2_alloy_upstream, window)

MAP = "/api/default/settings/gen_ai/agent_mapping"


def agents():
    s, b = get("/api/default/gen_ai/agents", window())
    print("agents API:", s, b[:800], flush=True)
    return [a.get("name") for a in json.loads(b).get("agents", [])] if s == 200 else []


def poll_agent(name, secs=150):
    """Seconds until the Agents API lists `name`, or None. The registry lags ingest."""
    t0 = time.time()
    while time.time() - t0 < secs:
        if name in agents():
            return round(time.time() - t0)
        time.sleep(10)
    return None


def put_mapping(fields):
    body = {"agent_name_fields": fields, "agent_id_fields": [], "env_fields": [], "version_fields": []}
    s, b = call(O2, "PUT", MAP, ROOT, body)
    print(f"PUT mapping {fields}:", s, b[:300], flush=True)
    s2, b2 = call(O2, "GET", MAP, ROOT)
    print("GET mapping after:", s2, b2[:300], flush=True)
    stored = json.loads(b2).get("agent_name_fields") if s2 == 200 else None
    check(f"PUT {fields} accepted and GET returns it", s in (200, 201, 204) and stored == fields, f"{s} stored={stored}")


def agent_columns(vk_name):
    hits = [h for h in spans() if h.get("bifrost_virtual_key_name") == vk_name]
    trace_ids = {h["trace_id"] for h in hits}
    all_spans = [h for h in spans() if h["trace_id"] in trace_ids]
    for h in all_spans:
        cols = {k: str(v)[:30] for k, v in sorted(h.items()) if "agent" in k or "virtual_key" in k}
        print(f"  [{vk_name}] span '{h.get('operation_name')}' kind={h.get('span_kind')} {cols}")


try:
    start_o2_alloy_upstream()
    vk0 = start_bifrost()  # creates agent-alpha too
    s, b = call(O2, "GET", MAP, ROOT)
    print("GET mapping before any PUT:", s, b[:600])
    vk_zero = create_vk("agent-zero")
    chat(vk_zero)
    time.sleep(15)
    agent_columns("agent-zero")
    print("agents before PUT:", agents())

    put_mapping(["bifrost.virtual_key.name"])
    time.sleep(3)
    print("agents right after dotted PUT (old spans only):", agents())
    chat(vk0)
    time.sleep(20)
    agent_columns("agent-alpha")
    t = poll_agent("agent-alpha")
    dotted_ok = t is not None
    print(f"dotted form lists agent-alpha: {dotted_ok} after {t}s more; agent-zero (pre-PUT) listed:",
          "agent-zero" in agents())

    put_mapping(["bifrost_virtual_key_name"])
    vk_beta = create_vk("agent-beta")
    time.sleep(3)
    chat(vk_beta)
    time.sleep(20)
    agent_columns("agent-beta")
    t = poll_agent("agent-beta")
    col_ok = t is not None
    after_col = agents()
    print(f"column form lists agent-beta: {col_ok} after {t}s more; agent-zero listed:", "agent-zero" in after_col)
    check("Agents API lists the virtual key name (dotted or column form)", dotted_ok or col_ok,
          {"dotted": dotted_ok, "column": col_ok, "agents": after_col})
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
