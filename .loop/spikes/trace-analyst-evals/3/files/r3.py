"""Can a role let a login run its own eval jobs and saved prompts, with 403 on the operator's? Exit 0 = yes."""
import subprocess, sys, time, stack, o2
from common_objs import *
from jobs import span, job
LOGIN = {}
def acct(name, gs):
    a = account(name, name + "_role", gs)
    while call(a, "GET", "prompts")[0] == 401: time.sleep(0.5)   # a new token answers 401 for a moment
    return a
def folders(who, method, path, body):
    o2.BASE = o2.BASE.replace("/api/default/", "/api/v2/default/")
    try: return call(who, method, "folders/prompts" + path, body)
    finally: o2.BASE = o2.BASE.replace("/api/v2/default/", "/api/default/")
def st(*a): return call(*a)[0]
def prompt(name, folder): return {"name": name, "type": "chat", "folderId": folder, "commitMessage": "v1", "config": {"model": "fake-a"}, "payload": [{"role": "user", "content": "Answer: {{input}}"}]}
V2 = {"payload": [{"role": "user", "content": "Second: {{input}}"}], "commitMessage": "v2"}
def ref(name, o, ver, pid): return {**experiment(name, o["agent_dataset"], ver, o["scorer"], o["provider"]), "task": {"type": "prompt_ref", "id": pid, "version": 2, "providerId": o["provider"], "paramsOverrides": None}}
def search(who, sql):
    n = int(time.time() * 1e6); return call(who, "POST", "_search?type=logs", {"query": {"sql": sql, "start_time": n - 3600 * 10**6, "end_time": n + 10**6, "size": 20}})
def flow(a, o, j, f, n):
    """Everything the agent does daily with a job slot, a prompt folder and the playground; returns the failing steps."""
    bad = []; t = lambda l, *c: (lambda r: (r[0] == 200 or bad.append(f"{l} {r[0]}"), r[1])[1])(call(a, *c))
    t("PUT slot", "PUT", f"eval_jobs/{j}", job("slot", o["scorer"], 0.5, "text_completion"))
    t("activate", "POST", f"eval_jobs/{j}/activate", {}); t("read job", "GET", f"eval_jobs/{j}"); t("pause", "POST", f"eval_jobs/{j}/pause", {})
    p = t("new prompt", "POST", f"prompts?folder={f}", prompt(n, f)); pid = p["prompt"]["entityId"] if isinstance(p, dict) and "prompt" in p else ok(ROOT, "POST", f"prompts?folder={f}", prompt(n, f))["prompt"]["entityId"]
    t("read prompt", "GET", f"prompts/{pid}"); t("new version", "POST", f"prompts/{pid}/versions", V2); t("list prompts", "GET", f"prompts?folder={f}")
    t("playground run", "POST", "playground/run", {"column": {"providerId": o["provider"], "model": "fake-a", "messages": [{"role": "user", "content": "Hi {{input}}"}]}, "row": {"input": "x"}})
    t("playground score", "POST", "playground/score", {"scorerIds": [o["scorer"]], "input": "q", "output": "answer by fake-a"})
    t("read scores", "POST", "_search?type=logs", {"query": {"sql": "select value_numeric from _llm_scores", "start_time": 1, "end_time": int(time.time() * 1e6), "size": 1}})
    return bad
try:
    stack.stop(); stack.start(); O = operator(); span("other"); time.sleep(6)
    RJ = ok(ROOT, "POST", "eval_jobs", job("operator_job", O["scorer"], 1.0))["id"]; ok(ROOT, "POST", f"eval_jobs/{RJ}/activate", {})
    RP = ok(ROOT, "POST", "prompts", prompt("operator_prompt", "default"))["prompt"]["entityId"]
    F = folders(ROOT, "POST", "", {"name": "analyst", "description": "d"})[1]["folderId"]
    print("== 1. a job the login makes itself")
    A = acct("maker", ["traces:default=AllowGet", "scorer:_all_default=AllowGet", f"provider:{O['provider']}=AllowGet", "eval_job:_all_default=AllowPost", "eval_job:_all_default=AllowGet"])
    c, b = call(A, "POST", "eval_jobs", job("own_job", O["scorer"], 0.25)); print(b) if c != 200 else None; check("create", c, 200); OWN = b["id"]; print("     status after create:", b["status"])
    check("sampling and filter kept as sent", (b["samplingMode"], b["samplingValue"], b["filterCondition"]), ("rate", 0.25, job("x", "y")["filterCondition"]))
    acts = (("PUT", "", job("own_job", O["scorer"], 0.5)), ("POST", "/activate", {}), ("POST", "/pause", {}), ("POST", "/resume", {}), ("POST", "/archive", {}), ("DELETE", "", None))
    for m, s, x in acts: check(f"own job, no grant on its id: {m} {s}", st(A, m, f"eval_jobs/{OWN}{s}", x), 403)
    grant("maker_role", [f"eval_job:{OWN}=AllowPut"]); print("   root grants AllowPut on its id")
    for m, s, x in acts: check(f"own job, AllowPut on its id: {m} {s}", st(A, m, f"eval_jobs/{OWN}{s}", x), 403 if m == "DELETE" else 200)
    grant("maker_role", [f"eval_job:{OWN}=AllowDelete"]); check("own job, AllowDelete on its id: DELETE", st(A, "DELETE", f"eval_jobs/{OWN}"), 200)
    print("== 2. a job slot root makes once, a prompt folder, the playground")
    SLOT = ok(ROOT, "POST", "eval_jobs", job("slot", O["scorer"], 0.0))["id"]
    G = ["traces:default=AllowGet", "scorer:_all_default=AllowGet", f"eval_job:{SLOT}=AllowPut", f"eval_job:{SLOT}=AllowGet", *(f"pfolder:{F}={v}" for v in ("AllowPost", "AllowGet", "AllowPut", "AllowList")),
         "playground:_all_default=AllowPost", f"provider:{O['provider']}=AllowGet", "logs:_llm_scores=AllowGet"]
    B = acct("analyst", G); check("steps that fail with all grants", flow(B, O, SLOT, F, "p_all"), [])
    ok(B, "PUT", f"eval_jobs/{SLOT}", job("slot", O["scorer"], 1.0, "text_completion")); ok(B, "POST", f"eval_jobs/{SLOT}/activate", {}); time.sleep(5); span("text_completion"); hits = []
    for i in range(30):
        time.sleep(1); r = search(B, f"select name, status, value_numeric from _llm_scores where job_id = '{SLOT}'"); hits = r[1]["hits"] if r[0] == 200 else []
        if hits: break
    check("the slot scored an ingested span", [(h["status"], h["value_numeric"]) for h in hits], [("success", 0.75)]); print(f"     after about {i + 1} s"); ok(B, "POST", f"eval_jobs/{SLOT}/pause", {})
    span("text_completion"); time.sleep(8); check("scores after pause and another span", len(search(B, f"select value_numeric from _llm_scores where job_id = '{SLOT}'")[1]["hits"]), 1)
    P = ok(B, "POST", f"prompts?folder={F}", prompt("mine", F))["prompt"]["entityId"]; ok(B, "POST", f"prompts/{P}/versions", V2)
    check("versions of its prompt", ok(B, "GET", f"prompts/{P}")["latestVersion"], 2)
    check("label 'candidate' on its prompt", st(B, "PUT", f"prompts/{P}/labels/candidate", {"version": 1}), 200); check("protected label 'production' on its prompt", st(B, "PUT", f"prompts/{P}/labels/production", {"version": 1}), 403)
    ok(ROOT, "POST", f"datasets/{O['agent_dataset']}/items", item("q")); ver = ok(ROOT, "GET", f"datasets/{O['agent_dataset']}/rows")["snapshotVersion"]
    grant("analyst_role", [f"dataset:{O['agent_dataset']}=AllowGet", "experiment:_all_default=AllowPost", "experiment:_all_default=AllowGet"])
    c, b = call(B, "POST", "experiments", ref("saved", O, ver, P)); check("experiment with its saved prompt, version 2", c, 200)
    if c == 200: c, b = wait(B, b["experiment"]["id"]); e = b["experiment"]; print("     ", e["executionStatus"], json.dumps(e.get("task"))[:200])
    else: print("     ", b)
    print("      model saw version 2:", "Second: q" in subprocess.run(["docker", "logs", "tae-model"], capture_output=True, text=True).stdout)
    check("experiment with the operator's prompt", st(B, "POST", "experiments", {**ref("theirs", O, ver, RP), "task": {**ref("theirs", O, ver, RP)["task"], "version": 1}}), 403)
    check("archive its prompt", st(B, "POST", f"prompts/{P}/archive", {}), 200)
    print("== 3. the operator's job and prompt, same login")
    for m, s, x in (*acts, ("POST", "/manual_eval", {"targetId": "x", "startTime": 1, "endTime": 2}), ("GET", "", None)): check(f"operator's job: {m} {s}", st(B, m, f"eval_jobs/{RJ}{s}", x), 403)
    for m, s, x in (("GET", "", None), ("PATCH", "", {"description": "x"}), ("PATCH", "", {"folderId": F}), ("POST", "/versions", V2), ("PUT", "/labels/candidate", {"version": 1}), ("PUT", "/labels/production", {"version": 1}), ("DELETE", "/labels/latest", None), ("POST", "/archive", {})):
        check(f"operator's prompt: {m} {s} {x if m == 'PATCH' else ''}".strip().replace(F, "<analyst folder>"), st(B, m, f"prompts/{RP}{s}", x), 403)
    check("make a prompt in the default folder", st(B, "POST", "prompts?folder=default", prompt("sneak", "default")), 403); check("same, folder in the query only", st(B, "POST", f"prompts?folder={F}", prompt("sneak", "default")), 403)
    check("operator's job untouched", (lambda x: (x["status"], x["version"], x["samplingValue"]))(ok(ROOT, "GET", f"eval_jobs/{RJ}")), ("active", 1, 1.0)); check("operator's prompt untouched", ok(ROOT, "GET", f"prompts/{RP}")["latestVersion"], 1)
    print("== 4. which steps break without each grant")
    for i, g in enumerate(G): print("    ", g.replace(SLOT, "<slot id>").replace(F, "<folder id>").replace(O["provider"], "<provider id>"), "->", flow(acct(f"less{i}", [x for x in G if x != g]), O, SLOT, F, f"p{i}"), flush=True)
    print("== 5. what AllowPut on _all_default would open"); W = acct("wide", [f"provider:{O['provider']}=AllowGet", "scorer:_all_default=AllowGet", "traces:default=AllowGet", "eval_job:_all_default=AllowPut", "pfolder:_all_default=AllowPut"])
    print("     pause operator's job:", st(W, "POST", f"eval_jobs/{RJ}/pause", {}), " add version to operator's prompt:", st(W, "POST", f"prompts/{RP}/versions", V2))
    print("== 6. manual_eval on its own slot for a target that does not exist")
    retries = lambda: subprocess.run(["docker", "logs", "--since", "5s", "tae-oo"], capture_output=True, text=True).stdout.count("leaving message unacked")
    print("     retries in 5 s before:", retries(), " call:", st(B, "POST", f"eval_jobs/{SLOT}/manual_eval", {"targetId": "x", "startTime": 1, "endTime": 2})); time.sleep(6); print("     after:", retries())
    ok(ROOT, "DELETE", f"eval_jobs/{SLOT}"); time.sleep(6); print("     after root deletes the job:", retries())
    subprocess.run(["docker", "restart", "tae-oo"], stdout=subprocess.DEVNULL); time.sleep(20); print("     after a restart:", retries())
finally: stack.stop()
sys.exit(bool(FAILED))
