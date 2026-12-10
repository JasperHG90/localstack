"""p2: does a wrapped Claude Code call (x-claude-code-session-id plus the traceloop session dimension) make
one Sessions row, not two, once the copy statement skips spans that carry the dimension?

Runs the stack twice, same calls each time, through Anthropic /anthropic/v1/messages (non-streaming):
- wrapA, wrapB: x-claude-code-session-id: cc-1 and x-bf-dim-traceloop...session_id: w-1 (the wrapper)
- cconly: x-claude-code-session-id: cc-2 only (Claude Code without the wrapper)
Pass 1, the spike-3 transform: records whether Sessions shows the ghost row cc-1 (information only).
Pass 2, the fixed transform: Sessions must show w-1 (2 traces, tokens), no cc-1, and still cc-2.
Exits 0 only when every pass-2 check passes.
"""

import sys

from harness import (LABEL, SESSION_DIM, TRANSFORM_KEEP_POLICY_REFUSALS, by_label, check, cleanup, create_vk,
                     messages, put_agent_mapping, results, sessions, show, spans, start_stack, wait_ingest)

GUARD = ' and attributes["gen_ai.conversation.id"] == nil`'
FIXED = TRANSFORM_KEEP_POLICY_REFUSALS.replace(
    GUARD, ' and attributes["gen_ai.conversation.id"] == nil'
           ' and attributes["traceloop.association.properties.session_id"] == nil`')
assert FIXED != TRANSFORM_KEEP_POLICY_REFUSALS


def run(transform):
    start_stack(transform)
    put_agent_mapping()
    vk = create_vk("vk-coder")
    M = "ollama/inkling-2-small"
    wrap = {"x-claude-code-session-id": "cc-1", SESSION_DIM: "w-1"}
    messages(vk, M, {LABEL: "wrapA", **wrap})
    messages(vk, M, {LABEL: "wrapB", **wrap})
    messages(vk, M, {LABEL: "cconly", "x-claude-code-session-id": "cc-2"})
    wait_ingest(25)
    out = by_label(spans("default"))
    for label in ("wrapA", "cconly"):
        print(f" {label} transformed:")
        show(out.get(label, []))
    rows = {r.get("session_id"): r for r in sessions().get("hits", [])}
    cleanup()
    return rows


try:
    print("=== pass 1: spike-3 transform", flush=True)
    before = run(TRANSFORM_KEEP_POLICY_REFUSALS)
    print("pass 1 Sessions rows:", {k: (v.get("trace_count"), v.get("gen_ai_usage_total_tokens")) for k, v in before.items()})
    print("pass 1 ghost cc-1 row present:", "cc-1" in before, flush=True)
    print("\n=== pass 2: fixed transform", flush=True)
    after = run(FIXED)
    summary = {k: (v.get("trace_count"), v.get("gen_ai_usage_total_tokens")) for k, v in after.items()}
    print("pass 2 Sessions rows (trace_count, total tokens):", summary)
    w = after.get("w-1", {})
    check("fixed: w-1 row with 2 traces and tokens",
          w.get("trace_count") == 2 and int(w.get("gen_ai_usage_total_tokens") or 0) > 0, w)
    check("fixed: no ghost cc-1 row", "cc-1" not in after, after.get("cc-1"))
    check("fixed: unwrapped Claude Code call still groups under cc-2", "cc-2" in after, after.get("cc-2"))
    check("fixed: exactly the rows w-1 and cc-2", set(after) == {"w-1", "cc-2"}, sorted(after))
finally:
    cleanup()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
