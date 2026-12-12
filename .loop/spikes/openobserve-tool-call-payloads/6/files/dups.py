"""Counts only: how often does the same tool-call tail (last assistant
message's calls and the results after it) reach OpenObserve in more than one
chat span? Reads the 7-day export in the scratchpad; prints no content."""
import collections, json, sys
spans = collections.Counter(); tails = collections.defaultdict(collections.Counter)
results = collections.defaultdict(collections.Counter); same_ts = collections.Counter()
for line in open(sys.argv[1]):
    r = json.loads(line); m = r.get("gen_ai_input_messages") or ""
    i = m.rfind('{"role":"assistant"')
    if i < 0: continue
    arr = json.loads("[" + m[i:])
    calls = [c.get("id") for c in arr[0].get("tool_calls") or []]
    res = [x.get("tool_call_id") for x in arr[1:] if x.get("role") == "tool"]
    if not calls or not res: continue
    agent = r.get("gen_ai_agent_name") or "(none)"; sess = r.get("gen_ai_conversation_id") or "(none)"
    spans[agent] += 1
    tails[agent][(sess, tuple(calls), tuple(res))] += 1
    for cid in res: results[agent][(sess, cid)] += 1
for agent in spans:
    rep = {k: v for k, v in tails[agent].items() if v > 1}
    rres = {k: v for k, v in results[agent].items() if v > 1}
    print(json.dumps({"agent": agent, "spans_with_paired_tail": spans[agent],
        "distinct_tails": len(tails[agent]), "tails_in_more_than_one_span": len(rep),
        "extra_spans_from_repeats": sum(v - 1 for v in rep.values()),
        "result_ids_total": sum(results[agent].values()), "result_ids_seen_twice_or_more": len(rres),
        "extra_rows_if_not_deduped": sum(v - 1 for v in rres.values())}))
