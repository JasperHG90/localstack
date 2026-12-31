import os, time
from o2 import *
def span(op="chat", text="synthetic question"):
    now = time.time_ns(); tid = os.urandom(16).hex()
    at = {"gen_ai.operation.name": op, "gen_ai.request.model": "fake-a", "gen_ai.provider.name": "openai",
          "gen_ai.input.messages": json.dumps([{"role": "user", "content": text}]), "gen_ai.output.messages": json.dumps([{"role": "assistant", "content": "synthetic answer"}])}
    ok(ROOT, "POST", "v1/traces", {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "synthetic"}}]},
        "scopeSpans": [{"scope": {"name": "s"}, "spans": [{"traceId": tid, "spanId": os.urandom(8).hex(), "name": op, "kind": 3, "startTimeUnixNano": str(now - 10**9), "endTimeUnixNano": str(now),
        "attributes": [{"key": k, "value": {"stringValue": v}} for k, v in at.items()], "status": {}}]}]}]})
    return tid
def job(name, sc, rate=0.25, op="chat"):
    return {"name": name, "description": "d", "stream": "default", "streamType": "traces", "targetScope": "span", "scorers": [sc], "samplingMode": "rate", "samplingValue": rate,
        "inputMapping": {sc: {"input": "{{gen_ai_input_messages}}", "output": "{{gen_ai_output_messages}}"}}, "spanSelectors": [], "spanSelectorBindings": {},
        "filterCondition": {"version": 2, "conditions": {"filterType": "group", "logicalOperator": "AND", "conditions": [
            {"filterType": "condition", "column": "gen_ai_operation_name", "operator": "=", "value": op, "values": [], "logicalOperator": "AND"}]}}}
