"""Sends loop-harness and llm-guard shaped decision calls through agentgateway 1.8.1.

Tracing attributes and request transformations are read from the committed gateway.yaml.
Spans go through an otel collector to a file and to a local OpenObserve, which the
queries run against. The loop calls are made by the installed loop_harness client itself.
Exits 0 only when questions and answers can be read back and only loop calls match.
"""
import base64, json, re, subprocess, sys, tempfile, time, urllib.request, uuid
from pathlib import Path
import yaml

HARNESS = "/home/vscode/.local/share/uv/tools/loop-harness/bin/python"
text = Path("deployments/applications/services/agentgateway/gateway.yaml").read_text()
def cut(start, end):
    return yaml.safe_load(text[text.index("\n" + start) + 1 : text.index("\n" + end) + 1])
gateways = cut("gateways:", "frontendPolicies:")["gateways"]
gateways["default"]["port"] = 8090
tracing = cut("frontendPolicies:", "routes:")["frontendPolicies"]["tracing"]
tracing["host"] = "otel:4317"  # the one change: Alloy's place is taken by a collector
retry = yaml.safe_load(re.search(r"^    retry: .*$", text, re.M).group())["retry"]
config = {
    "config": {"adminAddr": "off"}, "gateways": gateways, "frontendPolicies": {"tracing": tracing},
    "llm": {
        "policies": {"apiKey": {"mode": "permissive", "keys": [
            {"key": "vk-loop", "metadata": {"name": "loop"}}, {"key": "vk-guard", "metadata": {"name": "llm-guard"}}]},
            "authorization": {"rules": [{"require": "has(apiKey.name)"}]}, "retry": retry},
        "models": [
            {"name": "typesafe/*", "provider": "typesafe", "params": {"apiKey": "k", "baseUrl": "http://up:9001/v1"},
             "transformation": {"model": 'llmRequest.model.stripPrefix("typesafe/")'}},
            {"name": "chat", "provider": {"custom": {"providerOverride": "ollama", "formats": [{"type": "completions"}]}}, "params": {"apiKey": "k", "baseUrl": "http://up:9001/v1"}}]}}

UPSTREAM = r'''
import gzip, json
from http.server import *
tries = {}
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        b = json.loads(s.rfile.read(int(s.headers["content-length"])))
        if "messages" in b:
            print(s.path, "chat", flush=True)
            return s.send(200, {"id": "x", "object": "chat.completion", "created": 1, "model": "chat", "choices": [{"index": 0, "finish_reason": "stop",
              "message": {"role": "assistant", "content": 'It said {"plan.split":{"type":"noul","noul":0.8}}.'}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
        print(s.path, s.headers.get("accept-encoding"), b["model"], list(b["questions"]), flush=True)
        case = b["state"].get("ask", "") if isinstance(b["state"], dict) else ""
        tries[case] = tries.get(case, 0) + 1
        if case == "refuse" or (case == "flaky" and tries[case] == 1):
            code, out = (401, {"error": {"message": "bad key"}}) if case == "refuse" else (503, {"error": "busy"})
        else:
            code, out = 200, {"model": "jev-1", "answers": {n: {"type": "noul", "noul": 0.8} if q["type"] == "noul" else
              {"type": "choice", "choice": list(q["criteria"])[0], "confidence": 0.9, "probabilities": {k: 0.9 if not i else 0.01 for i, k in enumerate(q["criteria"])}}
              for n, q in b["questions"].items()}}
        s.send(code, out)
    def send(s, code, out):
        d = json.dumps(out).encode()
        s.send_response(code); s.send_header("content-type", "application/json")
        if "gzip" in (s.headers.get("accept-encoding") or ""):
            d = gzip.compress(d); s.send_header("content-encoding", "gzip")
        s.send_header("content-length", str(len(d))); s.end_headers(); s.wfile.write(d)
    def log_message(*a): pass
ThreadingHTTPServer(("0.0.0.0", 9001), H).serve_forever()
'''
COLLECTOR = {
    "receivers": {"otlp": {"protocols": {"grpc": {"endpoint": "0.0.0.0:4317"}}}},
    "exporters": {"debug": {"verbosity": "basic"}, "file": {"path": "/spans.json", "flush_interval": "200ms"},
        "otlphttp": {"endpoint": "http://oo:5080/api/default",
            "headers": {"authorization": "Basic " + base64.b64encode(b"root@example.com:Passw0rd#spike").decode()}}},
    "service": {"pipelines": {"traces": {"receivers": ["otlp"], "exporters": ["file", "otlphttp"]}}}}
CLIENT = r'''
import sys
from loop_harness.judgements import points as p
from loop_harness.judgements.client import HttpClient
from loop_harness.judgements.types import NoAnswer
from loop_harness.stores.models import JudgementProvider
url = sys.argv[1]
def ask(label, questions, state, key="vk-loop"):
    c = HttpClient(JudgementProvider(name="gw", url=url, api_key_env="K", model="typesafe/jev-latest"), 10, {"K": key})
    try: print(label, "->", {n: a.answer for n, a in c.ask({q.name: q for q in questions}, state).items()}, c.model)
    except NoAnswer as e: print(label, "-> NoAnswer:", e.reason, "|", e.error)
ask("split", [p.SPLIT], {"ask": "split", "intent": "Paint the \"blue\" shed\nand <mow> the lawn"})
ask("hides", [p.HIDES, p.hides_quote(["The door sticks.", "The lamp is fine."])], {"ask": "hides", "label": "pass"})
ask("route", [p.ROUTE], {"ask": "Rename a lamp"})
ask("refused upstream", [p.SPLIT], {"ask": "refuse"})
ask("503 then 200", [p.AGAIN], {"ask": "flaky"})
ask("refused by gateway", [p.SPLIT], {"ask": "badkey"}, "vk-wrong")
'''
# What tells a loop call apart. The question's name sits two JSON layers down, so its quotes carry a backslash.
NAMES = ["review.again", "review.repeat", "review.hides-defect", "review.reviewers", "ask.route", "plan.split"]
ESCAPED = " OR ".join(f"strpos(gen_ai_output_messages, '\\\"{n}\\\":') > 0" for n in NAMES)
IS_LOOP = f"url_path LIKE '%/systemone' AND ({ESCAPED})"
BARE = " OR ".join(f"gen_ai_input_messages LIKE '%{n}%'" for n in NAMES)

def d(*a, check=True):
    r = subprocess.run(["docker", *a], capture_output=True, text=True)
    if check and r.returncode: raise SystemExit(f"docker {a[:3]}: {r.stderr[-800:]}")
    return (r.stdout + r.stderr).strip()
def http(url, body=None, headers={}):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {"content-type": "application/json", **headers}), timeout=8) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except OSError as e: return 0, repr(e)
def port(name, inner): return "http://127.0.0.1:" + d("port", name, inner).splitlines()[0].rsplit(":", 1)[1]
def wait(what, test, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if (got := test()): return got
        time.sleep(0.5)
    raise SystemExit("gave up waiting for " + what)
def attrs(s): return {a["key"]: next(iter(a["value"].values())) for a in s["attributes"]}

run = "loopspike-" + uuid.uuid4().hex[:6]
up, otel, oo, gw = (f"{run}-{x}" for x in ("up", "otel", "oo", "gw"))
bad = []
def check(ok, what):
    print("OK  " if ok else "FAIL", what)
    if not ok: bad.append(what)
try:
    d("network", "create", run)
    net = f"--network={run}"
    d("run", "-d", f"--name={up}", net, "--network-alias=up", "python:3.13-alpine", "python", "-c", UPSTREAM)
    d("run", "-d", f"--name={oo}", net, "--network-alias=oo", "-p", "127.0.0.1::5080", "-e", "ZO_ROOT_USER_EMAIL=root@example.com", "-e", "ZO_ROOT_USER_PASSWORD=Passw0rd#spike", "-e", "ZO_TELEMETRY=false", "openobserve/openobserve:v1.2.0")
    with tempfile.TemporaryDirectory() as t:
        d("create", f"--name={otel}", "--user=0", net, "--network-alias=otel", "otel/opentelemetry-collector-contrib:0.142.0", "--config=/c.yaml")
        d("create", f"--name={gw}", net, "-p", "127.0.0.1::8090", "cr.agentgateway.dev/agentgateway:v1.8.1", "-f", "/g.yaml")
        for n, f, c in ((otel, "c.yaml", COLLECTOR), (gw, "g.yaml", config)):
            Path(t, f).write_text(yaml.safe_dump(c)); d("cp", f"{t}/{f}", f"{n}:/{f}")
    d("start", otel)
    o2 = port(oo, "5080"); auth = {"authorization": COLLECTOR["exporters"]["otlphttp"]["headers"]["authorization"]}
    wait("openobserve", lambda: http(o2 + "/healthz")[0] == 200)
    d("start", gw)
    try: base = port(gw, "8090")
    except Exception: raise SystemExit(d("logs", gw)[-2500:])
    wait("gateway", lambda: http(base + "/")[0] != 0)
    url = base + "/v1/systemone"
    print("== the harness's own client"); r = subprocess.run([HARNESS, "-c", CLIENT, url], capture_output=True, text=True); print(r.stdout, r.stderr[-1500:])
    policies = sorted(p.stem for p in Path("deployments/applications/services/llm-guard/policies").glob("*.yaml"))
    asks = {n: {"type": "noul", "instructions": "Does the text do it?"} for n in policies}
    quoted = 'Why is {"questions":{"plan.split":{"type":"noul"}}} answered {"plan.split":{"noul":0.8}}? And review.again?'
    for label, state in (("guard", "guard: hello"), ("guard quoting a loop call", quoted), ("guard, object state", {"text": quoted})):
        print(label, http(url, {"state": state, "questions": asks, "model": "typesafe/jev-latest"}, {"authorization": "Bearer vk-guard"})[0])
    print("chat reply quoting an answer", http(base + "/v1/chat/completions", {"model": "chat", "messages": [{"role": "user", "content": "What did it say?"}]}, {"authorization": "Bearer vk-guard"})[0])
    print("== seen by the upstream (path, accept-encoding, model, questions)"); print(d("logs", up))
    def spans():
        with tempfile.TemporaryDirectory() as t:
            d("cp", f"{otel}:/spans.json", f"{t}/s", check=False)
            raw = Path(t, "s").read_text() if Path(t, "s").exists() else ""
        return [s for l in raw.splitlines() for r in json.loads(l)["resourceSpans"] for c in r["scopeSpans"] for s in c["spans"]]
    try: found = wait("spans", lambda: (lambda s: s if len(s) >= 23 else None)(spans()), 25)
    except SystemExit: found = spans()
    print("== spans", len(found))
    for s in found:
        if s["name"] == "POST up:9001": continue
        a = attrs(s); print("--", s["name"], "status", s.get("status"), "http", a.get("http.response.status_code"), "caller", a.get("gateway.caller"))
        for k in ("gen_ai.input.messages", "gen_ai.output.messages"): print("  ", k, "=", (a[k][:330] + " ... " + a[k][-120:] if len(a[k]) > 450 else a[k]) if k in a else "ABSENT")
    first = attrs(next(s for s in found if "blue" in str(attrs(s).get("gen_ai.input.messages"))))
    print("== every attribute of the first call:", {k: str(v)[:60] for k, v in first.items()})
    decoded = json.loads(json.loads(first["gen_ai.input.messages"])[0]["content"]); answer = json.loads(json.loads(first["gen_ai.output.messages"])[0]["content"])
    check(list(decoded["questions"]) == ["plan.split"] and decoded["state"]["intent"].startswith('Paint the "blue"'), "input decodes in two json.loads to state and questions")
    check(answer == {"plan.split": {"type": "noul", "noul": 0.8}}, "output decodes in two json.loads to the answers")
    refused = [attrs(s) for s in found if "refuse" in str(attrs(s).get("gen_ai.input.messages"))]
    check(len(refused) == 1 and "gen_ai.output.messages" not in refused[0], "a 401 from upstream leaves one span with the question and no output attribute")
    print("== OpenObserve v1.2.0")
    def sql(q):
        now = time.time_ns() // 1000
        code, body = http(o2 + "/api/default/_search?type=traces", {"query": {"sql": q, "start_time": now - 3_600_000_000, "end_time": now + 60_000_000, "from": 0, "size": 100}}, auth)
        return json.loads(body)["hits"] if code == 200 else (print(code, body[:400]) if "exist" not in body and "not found" not in body else None) or []
    try: wait("rows", lambda: len(sql('SELECT span_id FROM "default"')) >= len(found), 30)
    except SystemExit as e: print(e)
    cols = "span_id, gateway_caller, gen_ai_input_messages, gen_ai_output_messages"
    loop = sql(f'SELECT * FROM "default" WHERE {IS_LOOP}')
    def questions(h): return list(json.loads(json.loads(h["gen_ai_input_messages"])[0]["content"])["questions"])
    for h in loop: print("match:", h["gateway_caller"], h["gen_ai_operation_name"], questions(h), "|", h["gen_ai_output_messages"][:160])
    key = lambda q: sorted(q)
    want = [["plan.split"], ["review.hides-defect", "review.hides-defect-quote"], ["ask.route"], ["review.again"]]
    check(sorted(key(questions(h)) for h in loop) == sorted(want), "matching the escaped question name in the output finds exactly the four answered loop calls")
    check(all(h["gateway_caller"] == "loop" for h in loop), "no llm-guard call matches, even one quoting a loop call")
    bare = sql(f'SELECT gateway_caller, gen_ai_input_messages FROM "default" WHERE {BARE}')
    print("the bare names in the input match", len(bare), "calls, of which llm-guard's:", sum(h["gateway_caller"] == "llm-guard" for h in bare))
    got = sql(f"""SELECT json_get_str(array_element(cast_to_arr(gen_ai_output_messages), 1), 'content') AS answers FROM "default" WHERE strpos(gen_ai_output_messages, '\\"plan.split\\":') > 0""")
    loose = sql(f'SELECT url_path, gen_ai_output_messages FROM "default" WHERE ({ESCAPED}) AND url_path NOT LIKE \'%/systemone\'')
    print("without the path, these match too:", loose)
    print("the 401 rows:", sql("""SELECT gateway_caller, operation_name, gen_ai_operation_name, http_response_status_code, span_status, gen_ai_output_messages FROM "default" WHERE http_response_status_code = '401'"""))
    print("json functions in SQL give:", got)
finally:
    if "-v" in sys.argv: print(d("logs", gw, check=False)[-3000:], d("logs", otel, check=False)[-1500:])
    d("rm", "-f", "-v", gw, otel, oo, up, check=False); d("network", "rm", run, check=False)
sys.exit(1 if bad else 0)
