"""Spike llm-traces-sessions-agents R4: in nousresearch/hermes-agent:v0.23.4,
does a bifrost provider plugin whose build_api_kwargs_extras returns
extra_headers put x-bf-dim-gen_ai.conversation.id (= session id) on the wire
for gateway chat turns (api_server platform of `hermes gateway run`)?
Exit 0 only if the header is non-empty, stable per session, distinct across
sessions, and present on tool-loop calls."""
import pathlib, shutil, subprocess, sys, tempfile

IMAGE = "nousresearch/hermes-agent:v0.23.4"
HERE = pathlib.Path(__file__).resolve().parent

w = pathlib.Path(tempfile.mkdtemp())
try:
    plug = w / "plugins/model-providers/bifrost"
    plug.mkdir(parents=True)
    shutil.copy(HERE / "plugin_init.py", plug / "__init__.py")
    (plug / "plugin.yaml").write_text(
        "name: bifrost-provider\nkind: model-provider\nversion: 1.0.0\n"
        "description: Self-hosted Bifrost LLM gateway (Ollama Cloud + Gemini)\nauthor: spike\n")
    shutil.copy(HERE / "stub.py", w / "stub.py")
    shutil.copy(HERE / "client.py", w / "client.py")
    (w / "config.yaml").write_text(
        'model:\n  provider: "bifrost"\n  default: "ollama/deepseek-v4.1-flash"\n  context_length: 128000\n')
    subprocess.run(["chmod", "-R", "a+rX", str(w)], check=True)
    inner = r"""
set -e
mkdir -p /tmp/h/plugins
cp -r /src/plugins/model-providers /tmp/h/plugins/
cp /src/config.yaml /tmp/h/config.yaml
PY=/opt/hermes/.venv/bin/python3
$PY /src/stub.py 2>/tmp/stub.err &
cd /tmp
hermes gateway run >/tmp/gw.log 2>&1 &
for i in $(seq 1 90); do
  if $PY -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8642/health',timeout=2)" 2>/dev/null; then break; fi
  sleep 1
done
echo "gateway up after ${i}s"
rc=0
$PY /src/client.py || rc=$?
if [ $rc -ne 0 ]; then echo "--- gateway log tail"; tail -60 /tmp/gw.log; cat /tmp/stub.err; fi
exit $rc
"""
    r = subprocess.run(
        ["docker", "run", "--rm", "--user", "hermes",
         "-e", "HERMES_HOME=/tmp/h", "-e", "BIFROST_API_KEY=sk-test", "-e", "HERMES_YOLO_MODE=true",
         "-e", "API_SERVER_ENABLED=true", "-e", "API_SERVER_HOST=127.0.0.1",
         "-e", "API_SERVER_KEY=sk-spike-Qx7Lm2Vn9Rt4Wb8Kc3Pz",
         "-v", f"{w}:/src:ro", "-w", "/opt/hermes", "--entrypoint", "sh", IMAGE, "-c", inner])
    sys.exit(r.returncode)
finally:
    shutil.rmtree(w, ignore_errors=True)
