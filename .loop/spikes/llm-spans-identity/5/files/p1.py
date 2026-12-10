"""p1: do streamed calls get the session dimension, conversation id, agent and tokens on their one LLM span?

Bifrost 2.7.0 (apply_trace_dimensions_to_child_spans) and Alloy v1.19.2 with the spike-3 transform, into
OpenObserve v1.2.0. Three streamed calls with x-bf-dim-traceloop.association.properties.session_id:
- OpenAI /v1/chat/completions stream=true, no stream_options
- the same with stream_options.include_usage
- Anthropic /anthropic/v1/messages stream=true
For each, in stream "default": exactly one span with gen_ai_operation_name, and it carries the dimension,
gen_ai_conversation_id, gen_ai_agent_name and tokens. Sessions filtered by the agent lists all three with
tokens. Exits 0 only when every check passes.
"""

import sys

from harness import (LABEL, SESSION_DIM, TRANSFORM_KEEP_POLICY_REFUSALS, by_label, chat_stream, check, cleanup,
                     create_vk, llm_spans, logs, messages, put_agent_mapping, results, sessions, show, spans,
                     start_stack, wait_ingest, UPN)

CALLS = {"oai": "sess-s-oai", "oaiusage": "sess-s-oaiu", "anth": "sess-s-anth"}

try:
    start_stack(TRANSFORM_KEEP_POLICY_REFUSALS)
    put_agent_mapping()
    vk = create_vk("vk-coder")
    M = "ollama/inkling-2-small"
    st = {
        "oai": chat_stream(vk, M, {LABEL: "oai", SESSION_DIM: CALLS["oai"]}),
        "oaiusage": chat_stream(vk, M, {LABEL: "oaiusage", SESSION_DIM: CALLS["oaiusage"]}, include_usage=True),
        "anth": messages(vk, M, {LABEL: "anth", SESSION_DIM: CALLS["anth"]}, stream=True),
    }
    print("stub log:\n" + logs(UPN)[-1500:], flush=True)
    wait_ingest(25)
    raw, out = by_label(spans("raw")), by_label(spans("default"))
    for label, sid in CALLS.items():
        r, o = raw.get(label, []), out.get(label, [])
        print(f"\n== {label}: HTTP {st[label]}, LLM spans raw={len(llm_spans(r))} transformed={len(llm_spans(o))}")
        print(" raw:")
        show(r)
        print(" transformed:")
        show(o)
        check(f"{label}: HTTP 200", st[label] == 200, st[label])
        ls = llm_spans(o)
        check(f"{label}: exactly one LLM span after transform", len(ls) == 1,
              [(h.get("operation_name"), h.get("span_kind")) for h in ls])
        s = ls[0] if ls else {}
        tokens = int(s.get("gen_ai_usage_total_tokens") or 0) or (
            int(s.get("gen_ai_usage_input_tokens") or 0) + int(s.get("gen_ai_usage_output_tokens") or 0))
        detail = {k: s.get(k) for k in ("operation_name", "span_kind", "traceloop_association_properties_session_id",
                                        "gen_ai_conversation_id", "gen_ai_agent_name", "gen_ai_usage_input_tokens",
                                        "gen_ai_usage_output_tokens", "gen_ai_usage_total_tokens")}
        check(f"{label}: LLM span carries dimension, conversation id, agent and tokens",
              s.get("traceloop_association_properties_session_id") == sid and s.get("gen_ai_conversation_id") == sid
              and s.get("gen_ai_agent_name") == "vk-coder" and tokens > 0, detail)
    rows = {r.get("session_id"): r for r in sessions("gen_ai_agent_name = 'vk-coder'").get("hits", [])}
    for label, sid in CALLS.items():
        row = rows.get(sid, {})
        check(f"{label}: Sessions filtered by vk-coder lists {sid} with tokens",
              int(row.get("gen_ai_usage_total_tokens") or 0) > 0, row)
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
