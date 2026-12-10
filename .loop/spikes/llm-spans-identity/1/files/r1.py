"""R1: does x-bf-dim-traceloop.association.properties.session_id reach Bifrost 2.7.0's chat span with
apply_trace_dimensions_to_child_spans on, and does OpenObserve v1.2.0 turn it into gen_ai_conversation_id
there, next to gen_ai_agent_name, so Sessions filtered by the agent lists the session with tokens?

Planned setup: production otel entry plus apply_trace_dimensions_to_child_spans, agent mapping on
bifrost.virtual_key.name, the planned Alloy transform on the OpenObserve leg. Two Hermes-like calls in one
invented session through key vk-chatter, one through vk-other with another session.
Exits 0 only when every check passes.
"""

import sys

from harness import (LABEL, by_label, chat, check, cleanup, create_vk, llm_spans, put_agent_mapping, results,
                     sessions, show, spans, start_stack, wait_ingest)

TL = "x-bf-dim-traceloop.association.properties.session_id"

try:
    start_stack()
    put_agent_mapping()
    vk = create_vk("vk-chatter")
    other = create_vk("vk-other")
    chat(vk, "ollama/inkling-2-small", {LABEL: "h1", TL: "sess-c1"})
    chat(vk, "ollama/inkling-2-small", {LABEL: "h2", TL: "sess-c1"})
    chat(other, "ollama/inkling-2-small", {LABEL: "o1", TL: "sess-o1"})
    wait_ingest(25)
    groups = by_label(spans())
    for label in ("h1", "h2", "o1"):
        ss = groups.get(label, [])
        print(f"call {label}: {len(ss)} spans")
        show(ss)
        chat_spans = [h for h in ss if str(h.get("operation_name", "")).startswith("chat ")]
        c = chat_spans[0] if chat_spans else {}
        want = "sess-o1" if label == "o1" else "sess-c1"
        agent = "vk-other" if label == "o1" else "vk-chatter"
        check(f"{label}: chat span carries traceloop dimension",
              c.get("traceloop_association_properties_session_id") == want,
              c.get("traceloop_association_properties_session_id"))
        check(f"{label}: chat span has gen_ai_conversation_id and gen_ai_agent_name",
              c.get("gen_ai_conversation_id") == want and c.get("gen_ai_agent_name") == agent,
              {"conv": c.get("gen_ai_conversation_id"), "agent": c.get("gen_ai_agent_name"),
               "tokens": c.get("gen_ai_usage_total_tokens")})
        check(f"{label}: exactly one LLM span (gen_ai_operation_name set)", len(llm_spans(ss)) == 1,
              [h.get("operation_name") for h in llm_spans(ss)])
    unf = sessions()
    print("unfiltered session ids:", sorted(s.get("session_id") for s in unf.get("hits", unf.get("sessions", []))))
    f = sessions("gen_ai_agent_name = 'vk-chatter'")
    rows = f.get("hits", f.get("sessions", []))
    ids = sorted(r.get("session_id") for r in rows)
    row = next((r for r in rows if r.get("session_id") == "sess-c1"), {})
    check("Sessions filtered by vk-chatter lists only sess-c1", ids == ["sess-c1"], ids)
    tok = row.get("gen_ai_usage_total_tokens") or 0
    check("sess-c1 row has non-zero tokens and 2 traces", float(tok or 0) > 0 and row.get("trace_count") == 2, row)
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
