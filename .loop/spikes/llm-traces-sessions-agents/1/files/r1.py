"""R1: does Bifrost 2.7.0 turn `x-bf-dim-gen_ai.conversation.id` into column gen_ai_conversation_id in
OpenObserve v1.2.0, and on which spans? Does `x-bf-session-id` land as session_id?
Two calls through one virtual key: one with only the dim header, one with only the session header.
Exits 0 only when the dim header's value lands in column gen_ai_conversation_id.
"""

import sys
import time

from harness import check, chat, cleanup, results, spans, start_bifrost, start_o2_alloy_upstream, where_value

DIM, SESS = "s-dim-123", "s-sess-456"
try:
    start_o2_alloy_upstream()
    vk = start_bifrost()
    chat(vk, {"x-bf-dim-gen_ai.conversation.id": DIM})
    time.sleep(1)
    chat(vk, {"x-bf-session-id": SESS})
    time.sleep(20)
    hits = spans()
    print(f"spans: {len(hits)}; operations: {sorted({h.get('operation_name') for h in hits})}")
    for h in hits:
        cols = {k: str(v)[:40] for k, v in sorted(h.items()) if any(t in k for t in ("conversation", "session", "dim", "virtual_key"))}
        print(f"  trace={h.get('trace_id')[:8]} span '{h.get('operation_name')}' kind={h.get('span_kind')} {cols}")
    dim_at = where_value(hits, DIM)
    sess_at = where_value(hits, SESS)
    print("dim value found at (span, column):", dim_at)
    print("session value found at (span, column):", sess_at)
    check("x-bf-session-id value lands as session_id (informational)", any(c == "session_id" for _, c in sess_at), sess_at)
    results.pop()
    check("x-bf-dim-gen_ai.conversation.id lands as gen_ai_conversation_id",
          any(c == "gen_ai_conversation_id" for _, c in dim_at), dim_at)
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
