"""Spike openobserve-tool-calls-reviewer-f1: what do to_string(null) and the fixed fallbacks give in
OpenObserve v1.2.0's VRL (functions/test API, local docker, invented data)?"""
import json, sys
import spike_pipeline as s
probe = 'a = to_string(.missing) ?? "fallback"\n.to_string_of_null = a\n.'
st, b = s.call("POST", "/api/default/functions/test", {"function": probe, "events": [{"x": 1}], "trans_type": 0})
print("to_string(null) ->", json.loads(b)["results"][0]["event"].get("to_string_of_null"))
sys.exit(0)
