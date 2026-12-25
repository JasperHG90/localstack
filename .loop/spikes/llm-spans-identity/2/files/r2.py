"""R2: does the planned Alloy transform (strip is_llm_trace keys from Bifrost SERVER spans, after copying
session.id to gen_ai.conversation.id) hide anything OpenObserve v1.2.0 needs?

Each call goes through Bifrost 2.7.0 once; Alloy sends the same batch untransformed to stream "raw" (the
control, like Tempo) and transformed to stream "default". Per call it compares the spans the health panel
counts as LLM spans (gen_ai_operation_name set) in both streams:
- plain chat: raw 2, default 1 (the double count goes)
- Claude Code style sessions (x-claude-code-session-id, x-bf-session-id): Sessions lists them
- embeddings: the CLIENT span carries the virtual key and stays the LLM span
- upstream 500, governance 403, unknown key 401: default keeps as many LLM spans as raw
With --keep-policy-refusals it runs the variant transform that leaves policy_* refusals unstripped.
Exits 0 only when every check passes.
"""

import sys

from harness import (TRANSFORM, TRANSFORM_KEEP_POLICY_REFUSALS, LABEL, by_label, chat, check, cleanup, create_vk, embed, llm_spans, put_agent_mapping,
                     results, sessions, show, spans, start_stack, wait_ingest)

try:
    start_stack(TRANSFORM_KEEP_POLICY_REFUSALS if "--keep-policy-refusals" in sys.argv else TRANSFORM)
    put_agent_mapping()
    vk = create_vk("vk-coder")
    idx = create_vk("vk-indexer")
    narrow = create_vk("vk-narrow", models=("only-this",))
    M = "ollama/inkling-2-small"
    chat(vk, M, {LABEL: "plain"})
    chat(vk, M, {LABEL: "cc1", "x-claude-code-session-id": "sess-cc1"})
    chat(vk, M, {LABEL: "cc2", "x-claude-code-session-id": "sess-cc1"})
    chat(vk, M, {LABEL: "bf1", "x-bf-session-id": "sess-bf1"})
    embed(idx, headers={LABEL: "embed"})
    chat(vk, "ollama/fail-model", {LABEL: "fail500"})
    chat(narrow, M, {LABEL: "refused403"})
    chat("sk-bf-invented-unknown", M, {LABEL: "unknown401"})
    wait_ingest(25)
    raw, out = by_label(spans("raw")), by_label(spans("default"))
    counts = {}
    for label in ("plain", "cc1", "cc2", "bf1", "embed", "fail500", "refused403", "unknown401"):
        r, o = raw.get(label, []), out.get(label, [])
        counts[label] = (len(llm_spans(r)), len(llm_spans(o)))
        print(f"\n== {label}: LLM spans raw={counts[label][0]} transformed={counts[label][1]}")
        print(" raw:")
        show(r)
        print(" transformed:")
        show(o)
    print("\nLLM span counts (raw, transformed):", counts)
    check("plain chat: raw 2 LLM spans, transformed 1", counts["plain"] == (2, 1), counts["plain"])
    for label in ("cc1", "cc2", "bf1", "embed", "fail500"):
        check(f"{label}: exactly one LLM span after transform", counts[label][1] == 1, counts[label])
    for label in ("refused403", "unknown401"):
        check(f"{label}: transform loses no LLM span (transformed >= raw)", counts[label][1] >= counts[label][0],
              counts[label])

    roots = {lab: next((h for h in out.get(lab, []) if h.get("span_kind") in (2, "2", "Server")), {})
             for lab in ("cc1", "bf1")}
    check("cc1 root carries gen_ai_conversation_id=sess-cc1 after transform",
          roots["cc1"].get("gen_ai_conversation_id") == "sess-cc1", roots["cc1"].get("gen_ai_conversation_id"))
    check("bf1 root carries gen_ai_conversation_id=sess-bf1 after transform",
          roots["bf1"].get("gen_ai_conversation_id") == "sess-bf1", roots["bf1"].get("gen_ai_conversation_id"))
    rows = {r.get("session_id"): r for r in sessions().get("hits", [])}
    check("Sessions lists sess-cc1 with 2 traces", rows.get("sess-cc1", {}).get("trace_count") == 2,
          rows.get("sess-cc1"))
    check("Sessions lists sess-bf1", "sess-bf1" in rows, rows.get("sess-bf1"))
    f = sessions("gen_ai_agent_name = 'vk-coder'")
    print("Sessions filtered by vk-coder (agent on chat span, session on root):",
          [r.get("session_id") for r in f.get("hits", [])])

    e = next((h for h in out.get("embed", []) if h.get("gen_ai_operation_name")), {})
    check("embedding LLM span carries the virtual key and agent",
          e.get("bifrost_virtual_key_name") == "vk-indexer" and e.get("gen_ai_agent_name") == "vk-indexer",
          {k: e.get(k) for k in ("operation_name", "span_kind", "bifrost_virtual_key_name", "gen_ai_agent_name")})
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
