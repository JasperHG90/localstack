"""R2 spike: can a push script adopt live OpenObserve eval objects by name?

Checks, on throwaway spike-r2-* objects only:
  a. after a PUT that bumps a version, GET /score_configs and /scorers list one
     row per name (the latest), not one per version
  b. a second POST with an existing name: refused, or a duplicate?
  c. PUT /eval_jobs/{id} on an active job leaves it active
  d. POST activate on an already-active job (reported, not judged)
  e. a deleted (deactivated) name can be POSTed again (reported)
Exits 0 only when a and c hold. Deletes everything it made.
Auth comes from a curl config passed as argv[1]; it is never printed.
"""

import json
import subprocess
import sys

AUTH = sys.argv[1]
BASE = "https://openobserve.lab.orangecluster.nl/api/default"
PROVIDER = "7537605513240903680"
made = []  # (kind, id) to delete


def call(method, path, body=None):
    cmd = ["curl", "-sS", "-K", AUTH, "-X", method, "-w", "\n%{http_code}",
           "-H", "Content-Type: application/json", BASE + path]
    if body is not None:
        cmd += ["--data-binary", json.dumps(body)]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    text, _, code = out.rpartition("\n")
    try:
        data = json.loads(text) if text else None
    except json.JSONDecodeError:
        data = text[:300]
    return int(code), data


def rows(kind, name):
    _, d = call("GET", f"/{kind}")
    return [r for r in d["list"] if r["name"] == name]


def brief(r):
    return {k: r.get(k) for k in ("id", "entityId", "version", "status",
                                  "producesScoreConfigVersion", "description")}


ok = True
try:
    # a. score config: create, PUT changed description, list
    sc_body = {"name": "spike-r2-sc2", "dataType": "numeric",
               "description": "spike r2 v1", "numericRange": {"min": 0, "max": 1}}
    s, sc = call("POST", "/score_configs", sc_body)
    print("POST score_config", s, brief(sc))
    made.append(("score_configs", sc["entityId"]))
    put_sc = {k: v for k, v in sc_body.items() if k != "dataType"}
    s, sc2 = call("PUT", f"/score_configs/{sc['entityId']}",
                  {**put_sc, "description": "spike r2 v2"})
    print("PUT score_config", s, brief(sc2) if isinstance(sc2, dict) else sc2)
    r = rows("score_configs", "spike-r2-sc2")
    print("GET score_configs rows for name:", [brief(x) for x in r])
    _, v = call("GET", f"/score_configs/{sc['entityId']}/versions")
    print("versions endpoint:", [brief(x) for x in v.get("versions", [])])
    if len(r) != 1:
        ok = False
        print("FAIL a: score_configs lists", len(r), "rows for one name")
    latest_sc_ver = r[0]["version"]
    
    # b. second POST with the same name
    s, dup = call("POST", "/score_configs", sc_body)
    print("second POST same name", s, brief(dup) if isinstance(dup, dict) else dup)
    if s < 300 and isinstance(dup, dict) and dup.get("entityId"):
        made.append(("score_configs", dup["entityId"]))
    print("rows for name after second POST:", len(rows("score_configs", "spike-r2-sc2")))

    # a. scorer: create, PUT changed description, list
    scorer = {"type": "llm_judge", "template": "Is {{output}} relevant to {{input}}? "
              "Answer JSON with score and reasoning.",
              "producesScoreConfigId": sc["entityId"],
              "producesScoreConfigVersion": 1,
              "params": {"provider_id": PROVIDER, "temperature": 0.0,
                         "output_parsing": "structured", "include_reasoning": True}}
    sr_body = {"name": "spike-r2-scorer2", "description": "spike r2 v1", "scorer": scorer}
    s, sr = call("POST", "/scorers", sr_body)
    print("POST scorer", s, brief(sr))
    made.append(("scorers", sr["entityId"]))
    s, sr2 = call("PUT", f"/scorers/{sr['entityId']}", {**sr_body, "description": "spike r2 v2"})
    print("PUT scorer", s, brief(sr2) if isinstance(sr2, dict) else sr2)
    r = rows("scorers", "spike-r2-scorer2")
    print("GET scorers rows for name:", [brief(x) for x in r])
    if len(r) != 1:
        ok = False
        print("FAIL a: scorers lists", len(r), "rows for one name")
    s, dup = call("POST", "/scorers", sr_body)
    print("second POST scorer same name", s, brief(dup) if isinstance(dup, dict) else dup)
    if s < 300 and isinstance(dup, dict) and dup.get("id"):
        made.append(("scorers", dup["entityId"]))
    print("scorer rows for name after second POST:", len(rows("scorers", "spike-r2-scorer2")))
    sid = r[0]["entityId"]
    # a2. scorer re-pointed at the new score config version
    s, sr3 = call("PUT", f"/scorers/{sid}", {**sr_body, "description": "spike r2 v2",
                  "scorer": {**scorer, "producesScoreConfigVersion": latest_sc_ver}})
    print("PUT scorer re-pointed", s, [brief(x) for x in rows("scorers", "spike-r2-scorer2")])

    # c/d. eval job that can match nothing
    cond = lambda v: {"filterType": "condition", "column": "gen_ai_tool_name",
                      "operator": "=", "value": v, "values": [], "logicalOperator": "AND"}
    job = {"name": "spike-r2-job2", "description": "spike r2 v1", "stream": "default",
           "streamType": "traces", "targetScope": "span",
           "filterCondition": {"version": 2, "conditions": {
               "filterType": "group", "logicalOperator": "AND",
               "conditions": [cond("spike-none")]}},
           "scorers": [sid],
           "inputMapping": {sid: {"input": "{{gen_ai_tool_call_arguments}}",
                                  "output": "{{gen_ai_tool_call_result}}"}},
           "samplingMode": "rate", "samplingValue": 0.01}
    s, j = call("POST", "/eval_jobs", job)
    print("POST eval_job", s, brief(j) if isinstance(j, dict) else j)
    jid = j["id"]
    made.append(("eval_jobs", jid))
    get_job = lambda: next(x for x in call("GET", "/eval_jobs")[1]["list"] if x["id"] == jid)
    print("new job status:", get_job()["status"])
    s, a = call("POST", f"/eval_jobs/{jid}/activate")
    print("activate", s, get_job()["status"])
    s, p = call("PUT", f"/eval_jobs/{jid}", {**job, "description": "spike r2 v2"})
    after_put = get_job()
    print("PUT active job", s, brief(after_put))
    if after_put["status"] != "active":
        ok = False
        print("FAIL c: PUT moved active job to", after_put["status"])
    s, a2 = call("POST", f"/eval_jobs/{jid}/activate")
    after_reactivate = get_job()
    print("activate again", s, a2 if s >= 300 else "", brief(after_reactivate))
    print("d (informational): activate on active job ->", s,
          "status", after_reactivate["status"])
    # unchanged PUT on an active job: still active? version bump?
    s, _ = call("PUT", f"/eval_jobs/{jid}", {**job, "description": "spike r2 v2"})
    print("unchanged PUT", s, brief(get_job()))
    print("eval_jobs rows for name:", len(rows("eval_jobs", "spike-r2-job2")))
    s, dup = call("POST", "/eval_jobs", job)
    print("second POST eval_job same name", s, brief(dup) if isinstance(dup, dict) else dup)
    if s < 300 and isinstance(dup, dict) and dup.get("id"):
        made.append(("eval_jobs", dup["id"]))
    s, _ = call("POST", f"/eval_jobs/{jid}/pause")
    print("pause", s, get_job()["status"])
    # e. a name whose object was DELETEd (soft: "deactivated") can be POSTed again?
    s, re = call("POST", "/score_configs", {**sc_body, "name": "spike-r2-sc"})
    print("POST name of deactivated score config", s, re if s >= 300 else brief(re))
    if s < 300:
        made.append(("score_configs", re["entityId"]))
finally:
    for kind, oid in reversed(made):
        s, d = call("DELETE", f"/{kind}/{oid}")
        print("DELETE", kind, s, "" if s < 300 else d)
    for kind in ("score_configs", "scorers", "eval_jobs"):
        left = [x["name"] for x in call("GET", f"/{kind}")[1]["list"]
                if x["name"].startswith("spike-r2-")]
        print("left behind in", kind, left)

print("RESULT", "risk does not hold" if ok else "risk holds")
sys.exit(0 if ok else 1)
