"""Throwaway local OpenObserve Enterprise + OpenFGA (digests from the jobspecs) and a fake model server, in one network namespace."""
import os, subprocess, time, urllib.request
OO = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
FGA = "docker.io/openfga/openfga@sha256:2a1b4ef95f2f27e6d420f11cf14390b4f537e699de8d18b6a07d8b355e11cf02"
KEY = "spike-preshared-key-0123456789abcdef"
NAMES = ["tae-model", "tae-oo", "tae-fga"]
def docker(*a, check=True): subprocess.run(["docker", *a], check=check, stdout=subprocess.DEVNULL)
def env(**k): return [x for a, b in k.items() for x in ("-e", f"{a}={b}")]
def stop(): docker("rm", "-f", *NAMES, check=False)
def start():
    docker("run", "-d", "--name", "tae-fga", "-p", "127.0.0.1:15080:5080", *env(OPENFGA_HTTP_ADDR="127.0.0.1:8080",
        OPENFGA_GRPC_ADDR="127.0.0.1:8081", OPENFGA_PLAYGROUND_ENABLED="false", OPENFGA_AUTHN_METHOD="preshared",
        OPENFGA_AUTHN_PRESHARED_KEYS=KEY), FGA, "run")
    time.sleep(4)
    docker("run", "-d", "--name", "tae-oo", "--network", "container:tae-fga", "--memory", "1536m", *env(
        ZO_ROOT_USER_EMAIL="root@example.com", ZO_ROOT_USER_PASSWORD="Spike-Pass_w0rd1", ZO_DATA_DIR="/data/",
        ZO_LOCAL_MODE="true", ZO_TELEMETRY="false", O2_OPENFGA_ENABLED="true", O2_OPENFGA_BASE_URL="http://127.0.0.1:8080",
        O2_OPENFGA_AUTH_METHOD="api_token", O2_OPENFGA_API_TOKEN=KEY, ZO_SSRF_ALLOW_LOOPBACK="true"), OO)
    docker("create", "--name", "tae-model", "--network", "container:tae-fga", "python:3.13-alpine", "python", "-u", "/fake_model.py")
    docker("cp", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_model.py"), "tae-model:/fake_model.py")
    docker("start", "tae-model")
    for _ in range(30):
        try:
            urllib.request.urlopen("http://127.0.0.1:15080/healthz", timeout=3); time.sleep(2); return
        except OSError: time.sleep(1)
    raise SystemExit("openobserve did not start")
