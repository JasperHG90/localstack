"""Spike R1: does an identical PUT bump versions of OpenObserve score configs,
scorers and eval jobs, and how does a real score config change propagate?
Uses only throwaway spike-r1-* objects and deletes them at the end."""
import json, subprocess, sys

BASE = "https://openobserve.lab.orangecluster.nl/api/default"
AUTH = "/tmp/claude-1000/s/490938932223/scratchpad/auth.cfg"
PROVIDER = "7537605513240903680"
problems = []


def call(method, path, body=None):
    cmd = ["curl", "-sS", "-K", AUTH, "-X", method, "--max-time", "30",
           "-w", "\n%{http_code}", BASE + path]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
    out = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                         capture_output=True, text=True).stdout
    text, _, code = out.rpartition("\n")
    try:
        data = json.loads(text) if text.strip() else None
    except json.JSONDecodeError:
        data = text[:300]
    print(f"{method} {path} -> {code}")
    return int(code), data


def rows(kind, name):
    code, data = call("GET", f"/{kind}")
    lst = data.get("list", data) if isinstance(data, dict) else data
    return [r for r in lst if r.get("name") == name]


def show(label, r, keys):
    if not isinstance(r, dict) or ("code" in r and "message" in r and "id" not in r):
        print(f"  {label}: NOT AN OBJECT: {str(r)[:300]}"); return
    print(f"  {label}: " + json.dumps({k: r.get(k) for k in keys}))


created = {}
try:
    # ---------- score config ----------
    sc_body = {"name": "spike-r1-sc", "dataType": "numeric",
               "description": "spike r1 throwaway", "numericRange": {"min": 0, "max": 1}}
    code, sc = call("POST", "/score_configs", sc_body)
    created["sc"] = sc
    show("sc created", sc, ["id", "entityId", "version", "updatedAt"])
    g = rows("score_configs", "spike-r1-sc")
    print(f"  GET rows for name: {len(g)}")
    diff = {k: (v, g[0].get(k)) for k, v in sc_body.items() if g[0].get(k) != v}
    print(f"  sc GET vs body diff: {diff}")
    if diff: problems.append("sc GET not comparable")

    # PUT refuses dataType: it takes only name, description, numericRange, categories, healthyThreshold
    sc_put = {k: v for k, v in sc_body.items() if k != "dataType"}
    code, r = call("PUT", f"/score_configs/{sc['entityId']}", sc_put)
    show("sc after identical PUT (answer)", r or {}, ["id", "entityId", "version", "updatedAt"])
    g = rows("score_configs", "spike-r1-sc")
    print(f"  GET rows: {len(g)}")
    for x in g: show("row", x, ["id", "entityId", "version", "isActive", "updatedAt"])
    if any(x.get("version") != sc["version"] for x in g) or len(g) != 1:
        problems.append("identical sc PUT bumped version or added a row")

    # ---------- scorer ----------
    def scorer_body(ver, desc="spike r1 throwaway scorer"):
        return {"name": "spike-r1-scorer", "description": desc,
                "scorer": {"type": "llm_judge",
                           "template": "Input {{input}} output {{output}}. Reply JSON score.",
                           "producesScoreConfigId": sc["entityId"],
                           "producesScoreConfigVersion": ver,
                           "params": {"provider_id": PROVIDER, "temperature": 0.0,
                                      "output_parsing": "structured",
                                      "include_reasoning": True}}}
    s_body = scorer_body(sc["version"])
    code, s = call("POST", "/scorers", s_body)
    if code >= 300:
        print("  scorer POST failed:", json.dumps(s)[:300]); raise SystemExit(2)
    created["scorer"] = s
    show("scorer created", s, ["id", "entityId", "version", "producesScoreConfigVersion"])
    g = rows("scorers", "spike-r1-scorer")
    print(f"  GET rows: {len(g)}")
    flat = {"name": g[0]["name"], "description": g[0]["description"],
            "scorer": {"type": g[0].get("scorerType"), "template": g[0].get("template"),
                       "producesScoreConfigId": g[0].get("producesScoreConfigId"),
                       "producesScoreConfigVersion": g[0].get("producesScoreConfigVersion"),
                       "params": g[0].get("params")}}
    print(f"  scorer GET (scorerType->type, flattened) == body: {flat == s_body}")
    if flat != s_body:
        print("  scorer flat:", json.dumps(flat)[:600]); problems.append("scorer GET not comparable")

    code, r = call("PUT", f"/scorers/{s['entityId']}", s_body)
    show("scorer after identical PUT (answer)", r or {}, ["id", "entityId", "version"])
    g = rows("scorers", "spike-r1-scorer")
    print(f"  GET rows: {len(g)}")
    for x in g: show("row", x, ["id", "entityId", "version", "producesScoreConfigVersion", "isActive"])
    if any(x.get("version") != s["version"] for x in g) or len(g) != 1:
        problems.append("identical scorer PUT bumped version or added a row")

    # ---------- eval job ----------
    j_body = {"name": "spike-r1-job", "description": "spike r1 throwaway, matches nothing",
              "stream": "default", "streamType": "traces", "targetScope": "span",
              "filterCondition": {"version": 2, "conditions": {
                  "filterType": "group", "logicalOperator": "AND", "conditions": [
                      {"filterType": "condition", "column": "gen_ai_tool_name",
                       "operator": "=", "value": "spike-none", "values": [],
                       "logicalOperator": "AND"}]}},
              "scorers": [s["entityId"]],
              "inputMapping": {s["entityId"]: {"input": "{{gen_ai_tool_call_arguments}}",
                                               "output": "{{gen_ai_tool_call_result}}"}},
              "spanSelectors": [], "spanSelectorBindings": {}, "traceConfig": None,
              "sessionConfig": None, "samplingMode": "rate", "samplingValue": 0.01}
    code, j = call("POST", "/eval_jobs", j_body)
    if code >= 300:
        print("  job POST failed:", json.dumps(j)[:300]); raise SystemExit(2)
    created["job"] = j
    show("job created", j, ["id", "version", "status", "scorers"])
    print("  job keys:", sorted(j.keys()))
    g = rows("eval_jobs", "spike-r1-job")
    diff = {k: (v, g[0].get(k)) for k, v in j_body.items() if g[0].get(k) != v}
    print(f"  job GET rows: {len(g)}, GET vs body diff: {json.dumps(diff)[:600]}")
    if diff: problems.append("job GET not comparable")
    code, r = call("PUT", f"/eval_jobs/{j['id']}", j_body)
    g = rows("eval_jobs", "spike-r1-job")
    for x in g: show("job row after identical PUT", x, ["id", "version", "status", "scorers", "updatedAt"])
    if any(x.get("version") != j["version"] for x in g):
        problems.append("identical job PUT bumped version")

    # ---------- real change: score config ----------
    print("--- real change to score config ---")
    sc2 = dict(sc_put, description="spike r1 throwaway CHANGED")
    code, r = call("PUT", f"/score_configs/{sc['entityId']}", sc2)
    show("sc after real PUT (answer)", r or {}, ["id", "entityId", "version"])
    g = rows("score_configs", "spike-r1-sc")
    print(f"  GET rows: {len(g)}")
    for x in g: show("row", x, ["id", "entityId", "version", "isActive", "description"])
    new_ver = max(x["version"] for x in g)
    code, r = call("GET", f"/score_configs/{sc['entityId']}")
    print("  GET by entityId:", code, json.dumps({k: (r or {}).get(k) for k in ["id", "version", "description"]}) if isinstance(r, dict) else str(r)[:200])
    g = rows("scorers", "spike-r1-scorer")
    for x in g: show("scorer row after sc change (untouched)", x, ["id", "entityId", "version", "producesScoreConfigVersion"])

    # scorer re-pointed to the new score config version
    s_body2 = scorer_body(new_ver)
    code, r = call("PUT", f"/scorers/{s['entityId']}", s_body2)
    if code >= 300: print("  answer:", json.dumps(r)[:300])
    show("scorer after re-point PUT (answer)", r or {}, ["id", "entityId", "version", "producesScoreConfigVersion"])
    g = rows("scorers", "spike-r1-scorer")
    print(f"  GET rows: {len(g)}")
    for x in g: show("row", x, ["id", "entityId", "version", "producesScoreConfigVersion", "isActive"])
    # a further real scorer change (description) to see versioning on scorers
    code, r = call("PUT", f"/scorers/{s['entityId']}", scorer_body(new_ver, "spike r1 CHANGED scorer"))
    g = rows("scorers", "spike-r1-scorer")
    for x in g: show("scorer row after description change", x, ["id", "entityId", "version", "isActive"])
    s_ids_now = {x["entityId"] for x in g}
    g = rows("eval_jobs", "spike-r1-job")
    for x in g: show("job row after scorer changes (not PUT)", x, ["id", "version", "status", "scorers", "updatedAt"])
    if not all(set(x["scorers"]) <= s_ids_now for x in g):
        problems.append("job scorer reference no longer matches scorer entityId")
    if "health" in g[0]: print("  job health:", json.dumps(g[0]["health"])[:300])
finally:
    print("--- cleanup ---")
    if "job" in created: call("DELETE", f"/eval_jobs/{created['job']['id']}")
    if "scorer" in created:
        call("DELETE", f"/scorers/{created['scorer']['entityId']}")
    if "sc" in created:
        c, _ = call("DELETE", f"/score_configs/{created['sc']['entityId']}")
        if c >= 300: call("DELETE", f"/score_configs/{created['sc']['id']}")
    left = {k: len(rows(k, n)) for k, n in [("eval_jobs", "spike-r1-job"),
            ("scorers", "spike-r1-scorer"), ("score_configs", "spike-r1-sc")]}
    print("  leftover rows:", left)

print("PROBLEMS:", problems)
sys.exit(1 if problems else 0)
