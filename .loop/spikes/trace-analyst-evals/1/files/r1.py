"""Can a service account with a custom role create, run and read an experiment over the API? Exit 0 = yes."""
import sys, stack
from common_objs import *
try:
    stack.stop(); stack.start(); O = operator()
    nobody = account("nobody", "empty_role", [])
    check("no grants: POST experiments", call(nobody, "POST", "experiments", experiment("x", O["dataset"], 1, O["scorer"], O["provider"]))[0], 403)
    G = grants(O); A = account("analyst", "analyst_role", G); print("grants:", *[g.replace(O["agent_dataset"], "<agent dataset id>").replace(O["provider"], "<provider id>") for g in G], sep="\n  ")
    r = call(A, "POST", "score_configs", config("analyst_config")); check("create score config", r[0], 200); c = r[1]
    r = call(A, "POST", "scorers", scorer("analyst_scorer", c, O["provider"])); check("create scorer", r[0], 200); s = r[1]["entityId"]
    for i in range(3): check(f"add item {i}", call(A, "POST", f"datasets/{O['agent_dataset']}/items", {**item(f"question {i}"), "tags": ["exp1"]})[0], 200)
    ok(A, "POST", f"datasets/{O['agent_dataset']}/items", {**item("other experiment"), "tags": ["exp2"]})
    v = ok(A, "GET", f"datasets/{O['agent_dataset']}/rows")["snapshotVersion"]; ids = []
    for model in ("fake-a", "fake-b"):
        body = {**experiment("analyst_" + model, O["agent_dataset"], v, s, O["provider"], model), "datasetFilter": {"tags": ["exp1"]}}
        r = call(A, "POST", "experiments/preview", body); check(f"{model} preview, planned calls (task, judge)", [d["callCount"] for d in r[1]["costEstimate"]["dimensions"]], [3, 3])
        r = call(A, "POST", "experiments", body); check(f"{model} POST experiments (creates and starts)", r[0], 200)
        ids.append(r[1]["experiment"]["id"]); code, b = wait(A, ids[-1]); x = b["experiment"]
        check(f"{model} GET experiment", (code, x["executionStatus"], x["scoringStatus"], x["scoreOutcomes"]["scored"]), (200, "completed", "completed", 3))
        check(f"{model} mean score", x["scoreSummaries"][0]["value"]["mean"], {"fake-a": 0.25, "fake-b": 0.75}[model])
        rows = ok(A, "GET", f"experiments/{ids[-1]}/rows")["rows"]; check(f"{model} per-row scores", [q["scoreSummaries"][0]["value"]["mean"] for q in rows], [x["scoreSummaries"][0]["value"]["mean"]] * 3)
    path = f"experiments/compare?baselineId={ids[0]}&candidateId={ids[1]}"
    check("compare without AllowList on experiments", call(A, "GET", path)[0], 403)
    grant("analyst_role", ["experiment:_all_default=AllowList"]); print("  + experiment:_all_default=AllowList")
    code, b = call(A, "GET", f"experiments/compare?baselineId={ids[0]}&candidateId={ids[1]}")
    if code != 200: raise SystemExit(f"compare: {code} {b}")
    dim = [d for d in b["dimensions"] if d["kind"] == "score"][0]; check("compare (baseline, candidate, rows in common)", (code, dim["baseline"], dim["candidate"], b["counts"]["commonRows"]), (200, 0.25, 0.75, 3))
finally: stack.stop()
sys.exit(bool(FAILED))
