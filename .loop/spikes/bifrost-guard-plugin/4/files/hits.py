"""How often do the guard's patterns match what callers really send? Read-only OpenObserve
searches; the patterns run on the server and only counts are printed, with no caller names
beyond the cluster's own services. Exits 1 if a tool argument holds a match."""
import collections, json, sys, time
from pathlib import Path
import oo
RULES = json.loads((Path(__file__).parent / "patterns.json").read_text())
SHOWN = {"hermes": "hermes", "openviking": "openviking", "jasper-laptop-cc": "claude-code"}
q = lambda s: "'" + s.replace("'", "''") + "'"
now = time.time()
first = now - 10 * 86400
first -= first % 3600
def hits(column, prefix): return ", ".join(f"sum(CASE WHEN regexp_like(coalesce({column},''), {q(r)}) THEN 1 ELSE 0 END) AS {prefix}_{k}" for k, r in RULES.items())
def count(select, where, step):
    total, t = collections.defaultdict(collections.Counter), first
    while t < now:
        for row in oo.sql(f'SELECT gen_ai_agent_name AS caller, count(*) AS n, {select} FROM "default" WHERE {where} GROUP BY gen_ai_agent_name', t, min(t + step, now)):
            caller = SHOWN.get(row.pop("caller", None), "other callers")
            total[caller].update({k: v for k, v in row.items() if v})
        t += step
    return total
tools = count(hits("gen_ai_tool_call_result", "result") + ", " + hits("gen_ai_tool_call_arguments", "argument"), "gen_ai_operation_name = 'execute_tool'", 3600)
prompts = count(hits("gen_ai_input_messages", "prompt") + ", sum(CASE WHEN coalesce(gen_ai_input_messages,'') = '' THEN 1 ELSE 0 END) AS no_text", "gen_ai_operation_name = 'chat' AND coalesce(gen_ai_agent_name,'') <> 'hermes'", 1200)
print("tool calls with a match")
for c, v in tools.items(): print(" ", c, dict(v))
print("whole prompts with a match (hermes left out, its tool calls are above)")
for c, v in prompts.items(): print(" ", c, dict(v))
sys.exit(any(k.startswith("argument_") for v in tools.values() for k in v))
