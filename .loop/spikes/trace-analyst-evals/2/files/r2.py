"""Can a role let a login make evals and change its own, with 403 on every change to the operator's? Exit 0 = yes."""
import sys, stack
from common_objs import *
try:
    stack.stop(); stack.start(); O = operator(); A = account("analyst", "analyst_role", grants(O))
    c = ok(A, "POST", "score_configs", config("analyst_config")); s = ok(A, "POST", "scorers", scorer("analyst_scorer", c, O["provider"]))
    ce, se = c["entityId"], s["entityId"]; edit = {"name": "analyst_config", "description": "changed"}; sbody = scorer("analyst_scorer", c, O["provider"])
    print("== making an object gives its maker no right to change it")
    check("PUT own score config, no grant on its id", call(A, "PUT", f"score_configs/{ce}", edit)[0], 403)
    check("PUT own scorer, no grant on its id", call(A, "PUT", f"scorers/{se}", sbody)[0], 403)
    check("login grants itself a permission", call(A, "PUT", "roles/analyst_role", {"add": [{"object": f"scorer:{se}", "permission": "AllowPut"}], "remove": [], "add_users": [], "remove_users": []})[0], 403)
    print("== root grants the ids")
    grant("analyst_role", [f"{k}={p}" for k in (f"score_config:{ce}", f"scorer:{se}") for p in ("AllowPut", "AllowDelete")])
    check("PUT own score config", call(A, "PUT", f"score_configs/{ce}", edit)[0], 200); check("PUT own scorer", call(A, "PUT", f"scorers/{se}", sbody)[0], 200)
    check("add item to the granted dataset", call(A, "POST", f"datasets/{O['agent_dataset']}/items", item("mine"))[0], 200)
    print("== the operator's objects, same login")
    before = [ok(ROOT, "GET", p) for p in (f"score_configs/{O['config']}", f"scorers/{O['scorer']}", f"datasets/{O['dataset']}")]
    d, e = f"datasets/{O['dataset']}", f"experiments/{O['experiment']}"; row = ok(ROOT, "GET", d + "/rows")["rows"][0]
    for m, p, b in (("PUT", f"score_configs/{O['config']}", {"name": "operator_config", "description": "hacked"}), ("DELETE", f"score_configs/{O['config']}", None),
        ("PUT", "score_configs", {**config("operator_config"), "numericRange": {"min": 0, "max": 5}}), ("PUT", f"scorers/{O['scorer']}", scorer("operator_scorer", c, O["provider"])),
        ("DELETE", f"scorers/{O['scorer']}", None), ("GET", d, None), ("GET", d + "/rows", None), ("PUT", d, {"name": "hacked", "description": "x", "tags": []}), ("DELETE", d, None),
        ("POST", d + "/items", item("hack")), ("PUT", d + "/items", {"items": [{"input": "hack"}]}), ("DELETE", f"{d}/items/{row['logicalId']}", None),
        ("PUT", e + "/baseline", {}), ("POST", e + "/cancel", {}), ("POST", e + "/retry", {}), ("DELETE", e, None),
        ("PUT", f"providers/{O['provider']}", {"name": "hacked"}), ("DELETE", f"providers/{O['provider']}", None), ("POST", "eval_jobs", {})):
        l = p
        for k, i in O.items(): l = l.replace(i, f"<operator {k}>")
        check(f"{m} {l}", call(A, m, p, b)[0], 403)
    check("operator's objects unchanged", [ok(ROOT, "GET", p) for p in (f"score_configs/{O['config']}", f"scorers/{O['scorer']}", d)] == before, True)
    print("== what it may still do with them")
    check("GET operator's scorer", call(A, "GET", f"scorers/{O['scorer']}")[0], 200); check("GET operator's experiment", call(A, "GET", e)[0], 200)
    check("make another dataset without AllowPost on datasets", call(A, "POST", "datasets", {"name": "analyst_two", "description": "d", "tags": []})[0], 403)
    grant("analyst_role", ["dataset:_all_default=AllowPost"]); two = call(A, "POST", "datasets", {"name": "analyst_two", "description": "d", "tags": []}); check("make another dataset with AllowPost", two[0], 200)
    check("add an item to it, no grant on its id", call(A, "POST", f"datasets/{two[1]['id']}/items", item("x"))[0], 403)
    r = call(A, "POST", "experiments", experiment("analyst_run", O["agent_dataset"], ok(A, "GET", f"datasets/{O['agent_dataset']}/rows")["snapshotVersion"], O["scorer"], O["provider"]))
    check("run its own experiment with the operator's scorer", r[0], 200)
    check("run an experiment on the operator's dataset", call(A, "POST", "experiments", experiment("x", O["dataset"], 1, O["scorer"], O["provider"]))[0], 403)
finally: stack.stop()
sys.exit(bool(FAILED))
