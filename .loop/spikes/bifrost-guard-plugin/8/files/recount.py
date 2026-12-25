"""How often do the corrected patterns match stored traffic? Read-only OpenObserve searches.
The patterns run on the server; matched values come back only as hashes, which are compared
in memory. Prints counts, and names only the cluster's own services. Exits 1 on a match in a tool argument."""
import collections, json, sys, time
from pathlib import Path
import oo
RULES = json.loads((Path(__file__).parent / "patterns.json").read_text())
SHOWN = {"hermes": "hermes", "openviking": "openviking", "jasper-laptop-cc": "claude-code"}
q = lambda s: "'" + s.replace("'", "''") + "'"
now = time.time(); first = now - 10 * 86400; first -= first % 3600
R = "Aa0Bb1Cc2Dd3Ee4Ff5Gg6Hh7Ii8Jj9Kk0Ll1"
line = json.dumps("x\nhvs." + R)
probe = oo.sql(f"SELECT max(CASE WHEN regexp_like({q(line)}, {q(RULES['vault'])}) THEN 1 ELSE 0 END) AS hit FROM \"default\" WHERE gen_ai_operation_name='execute_tool'", now - 21600, now)
print("self-check, a key after an escaped newline is found:", probe[0]["hit"] == 1)
def scan(columns, where, step):
    n, empty, spans, values = collections.Counter(), collections.Counter(), collections.Counter(), collections.defaultdict(set)
    pick = ", ".join(f"md5(array_element(regexp_match(coalesce({c},''), {q(r)}),1)) AS {p}_{k}" for p, c in columns.items() for k, r in RULES.items())
    blank = " AND ".join(f"coalesce({c},'')=''" for c in columns.values())
    t = first
    while t < now:
        inner = f'SELECT gen_ai_agent_name AS caller, CASE WHEN {blank} THEN 1 ELSE 0 END AS blank, {pick} FROM "default" WHERE {where}'
        for row in oo.sql(inner, t, min(t + step, now), 10000):
            caller = SHOWN.get(row.pop("caller", None), "other callers")
            row.pop("_timestamp", None); n[caller] += 1; empty[caller] += row.pop("blank")
            for k, v in row.items():
                if v: spans[caller, k] += 1; values[caller, k].add(v)
        t += step
    for c in n: print(f"  {c}: {n[c]} rows, {empty[c]} without text;", ", ".join(f"{k} in {spans[a, k]} rows ({len(values[a, k])} different)" for a, k in sorted(spans) if a == c) or "no match")
    return spans
import re
sample = [json.loads(l) for l in open("/home/vscode/workspace/tmp/content-moderation/spans.jsonl")]
texts = [s[k] for s in sample for k in ("input", "output") if s[k]]
print(f"spike 2's {len(texts)} prompts and replies, matches:", sum(bool(re.search(r, x, re.A)) for r in RULES.values() for x in texts))
print("tool calls")
tools = scan({"result": "gen_ai_tool_call_result", "argument": "gen_ai_tool_call_arguments"}, "gen_ai_operation_name = 'execute_tool'", 3600)
print("whole prompts (each call repeats its history)")
scan({"prompt": "gen_ai_input_messages"}, "gen_ai_operation_name = 'chat'", 900)
sys.exit(any(k.startswith("argument") for _, k in tools))
