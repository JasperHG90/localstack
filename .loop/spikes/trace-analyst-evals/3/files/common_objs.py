from o2 import *
FAILED = []
def check(label, got, want):
    print(f"{'ok  ' if got == want else 'FAIL'} {label}: {got}" + ("" if got == want else f", wanted {want}"), flush=True)
    if got != want: FAILED.append(label)
def operator():
    """What root (the operator) made: a provider, config, scorer, dataset with items, experiment."""
    p = ok(ROOT, "POST", "providers", {"name": "fake", "providerType": "openai", "endpoint": "http://127.0.0.1:18080/v1", "defaultModel": "fake-a",
        "availableModels": ["fake-a", "fake-b", "fake-judge"], "authConfig": {"api_key": "x"}, "isDefault": False})["id"]
    c = ok(ROOT, "POST", "score_configs", config("operator_config")); s = ok(ROOT, "POST", "scorers", scorer("operator_scorer", c, p))["entityId"]
    d = ok(ROOT, "POST", "datasets", {"name": "operator_cases", "description": "d", "tags": []})["id"]
    ok(ROOT, "POST", f"datasets/{d}/items", item("operator question"))
    v = ok(ROOT, "GET", f"datasets/{d}/rows")["snapshotVersion"]
    e = ok(ROOT, "POST", "experiments", experiment("operator_run", d, v, s, p))["experiment"]["id"]; wait(ROOT, e)
    a = ok(ROOT, "POST", "datasets", {"name": "analyst_cases", "description": "made for the agent", "tags": []})["id"]
    return {"provider": p, "config": c["entityId"], "scorer": s, "dataset": d, "experiment": e, "agent_dataset": a}
def grants(o): return [f"dataset:{o['agent_dataset']}=AllowGet", f"dataset:{o['agent_dataset']}=AllowPut", "score_config:_all_default=AllowPost",
    "scorer:_all_default=AllowPost", "scorer:_all_default=AllowGet", "experiment:_all_default=AllowPost", "experiment:_all_default=AllowGet", f"provider:{o['provider']}=AllowGet"]
