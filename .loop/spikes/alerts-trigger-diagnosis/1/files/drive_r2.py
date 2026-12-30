"""Renders the lab's Hermes config with a second route the way Terraform and Nomad do, then runs check.py on it.

Offline: no Terraform provider, `nomad job run -output` only parses, the container has no network.
"""
import json, os, pathlib, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path("deployments/applications/services/hermes/config.yaml").read_text()
FIRST = "            mirror_to_session: true\n"
NAME = "WEBHOOK_SECRET_DIAGNOSTICIAN"
ENV = {**os.environ, "NOMAD_ADDR": "http://127.0.0.1:1", "CHECKPOINT_DISABLE": "1"}
# The template block of services/hermes.hcl, in the smallest job that parses.
JOB = '''job "x" {
  group "g" {
    task "t" {
      driver = "raw_exec"
      template {
        data = <<EOF
${config_yaml}
EOF

        destination = "local/config.yaml"
      }
    }
  }
}
'''


def route(secret):
    return FIRST + f'''          cluster-diagnostician:
            signature: "generic"
            prompt: "{{text}}"
            deliver: "telegram"
            deliver_only: true
            secret: "{secret}"
'''


def render(secret, escape):
    """What Hermes would read, or the error, for this text in config.yaml."""
    assert SRC.count(FIRST) == 1
    d = pathlib.Path(tempfile.mkdtemp(dir=HERE))
    (d / "config.yaml").write_text(SRC.replace(FIRST, route(secret)))
    (d / "job.hcl").write_text(JOB)
    y = '''trimspace(yamlencode(yamldecode(templatefile("${path.module}/config.yaml", {
      hermes_dashboard_public_url = "https://x.example", runtime_host = "192.0.2.1", runtime_ssh_port = 2222 }))))'''
    if escape:
        y = 'replace(' + y + ', "$${", "$$${")'
    (d / "main.tf").write_text('output "job" {\n  value = templatefile("${path.module}/job.hcl", { config_yaml = ' + y + ' })\n}\n')
    for c in (["terraform", "init", "-input=false"], ["terraform", "apply", "-auto-approve", "-input=false", "-no-color"]):
        r = subprocess.run(c, cwd=d, env=ENV, capture_output=True, text=True)
        if r.returncode:
            return None, "terraform: " + " ".join(r.stderr.split())[:200]
    job = subprocess.run(["terraform", "output", "-raw", "job"], cwd=d, env=ENV, capture_output=True, text=True, check=True).stdout
    (d / "out.hcl").write_text(job)
    r = subprocess.run(["nomad", "job", "run", "-output", "out.hcl"], cwd=d, env=ENV, capture_output=True, text=True)
    if r.returncode:
        return None, "nomad: " + " ".join(r.stderr.split())[:200]
    return json.loads(r.stdout)["Job"]["TaskGroups"][0]["Tasks"][0]["Templates"][0]["EmbeddedTmpl"], ""


print("== what each text in config.yaml becomes")
good = None
for escape in (False, True):
    for body in (NAME, "env:" + NAME):
        for dollars in ("$", "$$", "$$$"):
            text = f"{dollars}{{{body}}}"
            out, err = render(text, escape)
            got = err or re.search(r"secret\W+?((?:\$|\w).*)", out).group(1).strip('"')
            print(f"{text:40} replace() in services.tf: {str(escape):5} gives {got}")
            if got == f"${{env:{NAME}}}" and not good:
                good = out
if not good:
    sys.exit("no text reaches Hermes as a reference")

home = pathlib.Path(tempfile.mkdtemp(dir=HERE))
(home / "config.yaml").write_text(good)
home.chmod(0o777)
print("== in the lab's image", flush=True)
sys.exit(subprocess.run([
    "docker", "run", "--rm", "--network", "none", "-v", f"{home}:/opt/data", "-v", f"{HERE}/check.py:/check.py:ro",
    "-e", "HERMES_HOME=/opt/data", "-e", "WEBHOOK_SECRET=invented-secret-of-the-maintainer-0001",
    "-e", f"{NAME}=invented-secret-of-the-diagnostician-2", "-e", "TELEGRAM_BOT_TOKEN=1:x", "-e", "TELEGRAM_HOME_CHANNEL=42",
    "--entrypoint", "sh", "ghcr.io/jasperhg90/hermes:0.23.4-3", "-c", "cd /opt/hermes && .venv/bin/python /check.py"]).returncode)
