"""Spike R1b: does compare-before-PUT work on OpenObserve score configs,
scorers and eval jobs? Map each GET row back to its file shape, compare to
the file body, and PUT only on a difference. Uses throwaway spike-r1b-*
objects and deletes them at the end."""
import json, subprocess, sys

BASE = "https://openobserve.lab.orangecluster.nl/api/default"
AUTH = "/tmp/claude-1000/s/490938932223/scratchpad/auth.cfg"
PROVIDER = "7537605513240903680"
SERVER = {"id", "entityId", "version", "createdAt", "updatedAt", "status",
          "health", "pipelineId", "orgId", "isActive", "createdBy", "updatedBy",
          "deletedAt", "lastRunAt", "lastError"}
# Fields the server derives from the scorer template; a file never sets them.
SCORER_DERIVED = {"referenceBased", "variables"}
SCORER_LIFT = ["template", "producesScoreConfigId", "producesScoreConfigVersion", "params"]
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


def row(kind, name):
    _, data = call("GET", f"/{kind}")
    lst = data.get("list", data) if isinstance(data, dict) else data
    hits = [r for r in lst if r.get("name") == name]
    if len(hits) != 1:
        problems.append(f"{kind} {name}: {len(hits)} rows")
    return hits[0] if hits else {}


def to_file(kind, r):
    f = {k: v for k, v in r.items() if k not in SERVER}
    nulls = sorted(k for k, v in f.items() if v is None)
    if nulls: print(f"  {kind}: dropping null fields {nulls}")
    f = {k: v for k, v in f.items() if v is not None}
    if kind == "scorers":
        for k in SCORER_DERIVED: f.pop(k, None)
        sc = {"type": f.pop("scorerType", None)}
        for k in SCORER_LIFT:
            sc[k] = f.pop(k, None)
        f["scorer"] = sc
    return f


def compare(kind, name, body):
    r = row(kind, name)
    f = to_file(kind, r)
    body = {k: v for k, v in body.items() if v is not None}  # null == absent
    if f == body:
        print(f"  {kind}: unchanged, no PUT (version {r.get('version')})")
        return r, True
    extra = {k: f.get(k, "<absent>") for k in set(f) | set(body)
             if f.get(k, "<absent>") != body.get(k, "<absent>")}
    print(f"  {kind}: DIFFERS: {json.dumps(extra)[:800]}")
    return r, False


created = {}
try:
    sc_file = {"name": "spike-r1b-sc", "dataType": "numeric",
               "description": "spike r1b throwaway", "numericRange": {"min": 0, "max": 1}}
    code, sc = call("POST", "/score_configs", sc_file)
    if code >= 300: print(sc); raise SystemExit(2)
    created["sc"] = sc

    def scorer_file(ver):
        return {"name": "spike-r1b-scorer", "description": "spike r1b throwaway scorer",
                "scorer": {"type": "llm_judge",
                           "template": "Input {{input}} output {{output}}. Reply JSON score.",
                           "producesScoreConfigId": sc["entityId"],
                           "producesScoreConfigVersion": ver,
                           "params": {"provider_id": PROVIDER, "temperature": 0.0,
                                      "output_parsing": "structured",
                                      "include_reasoning": True}}}
    s_file = scorer_file(sc["version"])
    code, s = call("POST", "/scorers", s_file)
    if code >= 300: print(s); raise SystemExit(2)
    created["scorer"] = s

    j_file = {"name": "spike-r1b-job", "description": "spike r1b throwaway, matches nothing",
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
    code, j = call("POST", "/eval_jobs", j_file)
    if code >= 300: print(j); raise SystemExit(2)
    created["job"] = j

    print("--- (a) second run: compare each file to GET ---")
    before = {}
    for kind, name, body in [("score_configs", "spike-r1b-sc", sc_file),
                             ("scorers", "spike-r1b-scorer", s_file),
                             ("eval_jobs", "spike-r1b-job", j_file)]:
        r, same = compare(kind, name, body)
        before[kind] = r
        if not same:
            problems.append(f"(a) {kind} compare says changed")
    for kind, name in [("score_configs", "spike-r1b-sc"), ("scorers", "spike-r1b-scorer"),
                       ("eval_jobs", "spike-r1b-job")]:
        v0, v1 = before[kind].get("version"), row(kind, name).get("version")
        print(f"  {kind} version {v0} -> {v1}")
        if v0 != v1: problems.append(f"(a) {kind} version moved")

    print("--- (b) real score config change, then scorer re-point ---")
    sc_file2 = dict(sc_file, description="spike r1b throwaway CHANGED")
    r, same = compare("score_configs", "spike-r1b-sc", sc_file2)
    if same: problems.append("(b) compare missed real sc change")
    code, scr = call("PUT", f"/score_configs/{sc['entityId']}",
                     {k: v for k, v in sc_file2.items() if k != "dataType"})
    new_ver = row("score_configs", "spike-r1b-sc").get("version")
    print(f"  sc version now {new_ver}")
    s_file2 = scorer_file(new_ver)
    r, same = compare("scorers", "spike-r1b-scorer", s_file2)
    if same: problems.append("(b) compare missed scorer version change")
    code, _ = call("PUT", f"/scorers/{s['entityId']}", s_file2)
    srow = row("scorers", "spike-r1b-scorer")
    print(f"  scorer producesScoreConfigVersion {srow.get('producesScoreConfigVersion')}")
    if srow.get("producesScoreConfigVersion") != new_ver:
        problems.append("(b) scorer not re-pointed")
    jrow = row("eval_jobs", "spike-r1b-job")
    if jrow != before["eval_jobs"]:
        problems.append("(b) job GET changed")
        print("  job before:", json.dumps(before["eval_jobs"])[:600])
        print("  job after: ", json.dumps(jrow)[:600])
    else:
        print("  job GET unchanged")
    print("--- third run: all compare unchanged ---")
    for kind, name, body in [("score_configs", "spike-r1b-sc", sc_file2),
                             ("scorers", "spike-r1b-scorer", s_file2),
                             ("eval_jobs", "spike-r1b-job", j_file)]:
        if not compare(kind, name, body)[1]:
            problems.append(f"third run {kind} compare says changed")
finally:
    print("--- cleanup ---")
    if "job" in created: call("DELETE", f"/eval_jobs/{created['job']['id']}")
    if "scorer" in created: call("DELETE", f"/scorers/{created['scorer']['entityId']}")
    if "sc" in created: call("DELETE", f"/score_configs/{created['sc']['entityId']}")
    for kind in ["eval_jobs", "scorers", "score_configs"]:
        _, data = call("GET", f"/{kind}")
        lst = data.get("list", data) if isinstance(data, dict) else data
        left = [r for r in lst if str(r.get("name", "")).startswith("spike-r1b-")]
        print(f"  leftover {kind}: {len(left)}")
        if left: problems.append(f"leftover {kind}")

print("PROBLEMS:", problems)
sys.exit(1 if problems else 0)
