#!/usr/bin/env bash
# Spike for mlflow-bifrost R1: in ghcr.io/jasperhg90/mlflow:v3.18.0-1, do the
# server-side judge and Detect Issues calls for an openai:/ model read
# OPENAI_BASE_URL / OPENAI_API_BASE and OPENAI_API_KEY from the environment,
# and does a Bifrost model name (ollama/<model>, with ':' too) reach the
# upstream unchanged? A fake OpenAI server logs each request.
# Exit 0 only when all three checks pass.
set -uo pipefail
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-1
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

cat > "$WORK/fake.py" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG = sys.argv[2]
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            model = json.loads(body).get("model")
        except Exception:
            model = None
        with open(LOG, "a") as f:
            f.write(json.dumps({"tag": open("/tmp/tag").read().strip(), "path": self.path,
                                "auth": bool(self.headers.get("Authorization")),
                                "auth_bearer_dummy": self.headers.get("Authorization") == "Bearer dummy",
                                "model": model}) + "\n")
        content = json.dumps({"result": True, "rationale": "ok"})
        resp = {"id": "x", "object": "chat.completion", "created": 0, "model": model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": content}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        out = json.dumps(resp).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY

cat > "$WORK/judge.py" <<'PY'
import sys
from mlflow.genai.judges import make_judge
j = make_judge(name="t", instructions="Is {{ outputs }} polite?", model=sys.argv[1],
               feedback_value_type=bool)
fb = j(outputs="hello")
print("judge feedback:", fb.value, fb.error)
PY

cat > "$WORK/detect.py" <<'PY'
import json, time, urllib.request, mlflow
mlflow.set_tracking_uri("http://127.0.0.1:5000")
exp = mlflow.set_experiment("spike")
with mlflow.start_span(name="agent") as s:
    s.set_inputs({"q": "what is 2+2"}); s.set_outputs({"a": "5"})
tid = s.trace_id
mlflow.flush_trace_async_logging() if hasattr(mlflow, "flush_trace_async_logging") else None
time.sleep(2)
req = {"experiment_id": exp.experiment_id, "trace_ids": [tid], "categories": ["correctness"],
       "provider": "openai", "model": "ollama/gemma4:31b"}
r = urllib.request.Request("http://127.0.0.1:5000/ajax-api/3.0/mlflow/issues/invoke",
                           data=json.dumps(req).encode(), headers={"Content-Type": "application/json"})
try:
    print("invoke:", urllib.request.urlopen(r).read().decode())
except urllib.error.HTTPError as e:
    print("invoke HTTP", e.code, e.read().decode())
PY

cat > "$WORK/inner.sh" <<'SH'
set -u
cd /tmp
LOG=/w/requests.jsonl; : > $LOG
echo boot > /tmp/tag
python -I /w/fake.py 9999 $LOG &
sleep 1
echo "== judge, OPENAI_BASE_URL, ollama/deepseek-v4.1-flash"
echo judge_base_url > /tmp/tag
env OPENAI_BASE_URL=http://127.0.0.1:9999/v1 OPENAI_API_KEY=dummy \
  python -I /w/judge.py openai:/ollama/deepseek-v4.1-flash 2>&1 | tail -3
echo "== judge, OPENAI_API_BASE, ollama/gemma4:31b"
echo judge_api_base > /tmp/tag
env OPENAI_API_BASE=http://127.0.0.1:9999/v1 OPENAI_API_KEY=dummy \
  python -I /w/judge.py openai:/ollama/gemma4:31b 2>&1 | tail -3
echo "== detect issues through the server, OPENAI_BASE_URL"
echo detect > /tmp/tag
env OPENAI_BASE_URL=http://127.0.0.1:9999/v1 OPENAI_API_KEY=dummy \
  mlflow server --backend-store-uri sqlite:////tmp/m.db --host 127.0.0.1 --port 5000 \
  > /tmp/server.log 2>&1 &
for i in $(seq 60); do python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5000/health')" 2>/dev/null && break; sleep 1; done
python -I /w/detect.py 2>&1 | tail -3
for i in $(seq 90); do grep -q '"tag": "detect"' $LOG && break; sleep 1; done
sleep 3
echo "== requests seen by the fake upstream"
cat $LOG
echo "== server log tail"
grep -i -E 'error|issue|openai|Traceback' /tmp/server.log | tail -15
SH

docker run --rm --platform linux/arm64 -v "$WORK:/w" --entrypoint bash "$IMAGE" /w/inner.sh
LOG="$WORK/requests.jsonl"
fail=0
check() { # tag model
  if grep -F "\"tag\": \"$1\"" "$LOG" | grep -F "\"auth_bearer_dummy\": true" | grep -qF "\"model\": \"$2\""; then
    echo "PASS $1 reached upstream with model $2 and the env key"
  else
    echo "FAIL $1 did not reach upstream with model $2 and the env key"; fail=1
  fi
}
check judge_base_url ollama/deepseek-v4.1-flash
check judge_api_base ollama/gemma4:31b
check detect ollama/gemma4:31b
exit $fail
