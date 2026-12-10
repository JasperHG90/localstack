"""R2: does OpenObserve v1.2.0's Sessions API list one session holding both traces when two Bifrost
chat calls carry the same conversation id, which Bifrost sets on the root span only?
Endpoints from the v1.2.0 UI bundle: GET /api/{org}/{stream}/traces/session (list) and
/traces/session/details?session_id=... . Two calls with `x-bf-dim-gen_ai.conversation.id: s-123`.
If root-only fails, a second Bifrost run adds apply_trace_dimensions_to_child_spans, for the report.
Exits 0 only when the root-only run lists one session s-123 with both traces.
"""

import json
import sys
import time

from harness import (check, chat, cleanup, get, results, spans, start_bifrost, start_o2_alloy_upstream,
                     where_value, window)

SID = "s-123"


def session_api(sid):
    s, b = get("/api/default/default/traces/session",
               {"from": 0, "size": 25, **window(), "sort_by": "end_time", "sort_order": "desc"})
    print("session list:", s, b[:1500], flush=True)
    s2, b2 = get("/api/default/default/traces/session/details", {"session_id": sid, "from": 0, "size": 1000, **window()})
    print("session details:", s2, b2[:1500], flush=True)
    return (json.loads(b).get("hits", []) if s == 200 else []), (json.loads(b2).get("hits", []) if s2 == 200 else [])


def one_session_two_traces(sid, traces):
    lst, det = session_api(sid)
    mine = [h for h in lst if h.get("session_id") == sid]
    det_traces = sorted(h.get("trace_id") for h in det)
    ok = len(mine) == 1 and mine[0].get("trace_count") == 2 and len(det_traces) == 2 and (
        not traces or det_traces == traces)
    return ok, {"list": mine, "details_traces": det_traces,
                "details_tokens": [h.get("gen_ai_usage_total_tokens") for h in det]}


try:
    start_o2_alloy_upstream()
    vk = start_bifrost()
    chat(vk, {"x-bf-dim-gen_ai.conversation.id": SID}, "First message (invented)")
    time.sleep(2)
    chat(vk, {"x-bf-dim-gen_ai.conversation.id": SID}, "Second message (invented)")
    time.sleep(20)
    hits = spans()
    traces = sorted({h["trace_id"] for h in hits})
    print("traces:", traces, "conversation id at:", where_value(hits, SID))
    ok, mine = one_session_two_traces(SID, traces)
    check("root-only: Sessions API lists one session s-123 holding both traces", ok, mine)
    if not ok:
        root_ok = results.pop()
        vk = start_bifrost({"apply_trace_dimensions_to_child_spans": True})
        chat(vk, {"x-bf-dim-gen_ai.conversation.id": "s-124"}, "Third (invented)")
        chat(vk, {"x-bf-dim-gen_ai.conversation.id": "s-124"}, "Fourth (invented)")
        time.sleep(20)
        hits = spans()
        print("child-span variant: s-124 at:", where_value(hits, "s-124"))
        ok2, mine2 = one_session_two_traces("s-124", [])
        print("child-span variant one session:", ok2, mine2)
        results.append(root_ok)
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
