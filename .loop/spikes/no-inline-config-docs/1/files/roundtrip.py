"""Spike: do Terraform's yamlencode(yamldecode()) and jsonencode(jsondecode())
keep the meaning of the inline configs this ticket moves? Extracts each
heredoc body from the jobspec, replaces Terraform ${var} placeholders with
sample values (and $${ with ${), round-trips it through terraform console,
and compares the parsed result with the original's."""
import json, re, subprocess, sys, tempfile, pathlib, yaml

REPO = pathlib.Path(sys.argv[1])
CASES = [  # (file, first line of body, kind)
    ("deployments/applications/services/bifrost.hcl", '  "$schema"', "json"),
    ("deployments/applications/services/hermes.hcl", "model:", "yaml"),
    ("deployments/applications/services/hermes.hcl", "name: bifrost-provider", "yaml"),
    ("deployments/applications/services/registry.hcl", "version: 0.1", "yaml"),
]

def body(path, marker):
    lines = (REPO / path).read_text().splitlines()
    for i, l in enumerate(lines):
        m = re.search(r"<<(-?)([A-Z_]+)\s*$", l)
        if not m:
            continue
        tag, out = m.group(2), []
        for l2 in lines[i + 1:]:
            if l2.strip() == tag:
                break
            out.append(l2)
        if any(o.strip().startswith(marker.strip()) for o in out[:3]):
            if m.group(1):
                ind = min(len(o) - len(o.lstrip()) for o in out if o.strip())
                out = [o[ind:] for o in out]
            return "\n".join(out) + "\n"
    raise SystemExit(f"no body {marker} in {path}")

def render(text):
    text = re.sub(r"(?<!\$)\$\{(\w+)\}", lambda m: f"SAMPLE_{m.group(1)}", text)
    return text.replace("$${", "${")

ok = True
with tempfile.TemporaryDirectory() as d:
    for path, marker, kind in CASES:
        src = render(body(path, marker))
        f = pathlib.Path(d) / "doc"
        f.write_text(src)
        expr = (f'jsonencode(jsondecode(file("{f}")))' if kind == "json"
                else f'yamlencode(yamldecode(file("{f}")))')
        out = subprocess.run(["terraform", "console"], input=f"jsonencode({expr})\n",
                             capture_output=True, text=True, cwd=d, check=True).stdout
        rt = json.loads(json.loads(out))
        load = json.loads if kind == "json" else yaml.safe_load
        same = load(src) == load(rt)
        ok &= same
        print(f"{path} [{marker.strip()}] {kind}: {'SAME' if same else 'DIFFERENT'}")
        if kind == "yaml" and "GITHUB" in src:
            print("  ${GITHUB_PERSONAL_ACCESS_TOKEN} kept:", "${GITHUB_PERSONAL_ACCESS_TOKEN}" in rt)
        if kind == "yaml" and "version: 0.1" in src:
            print("  registry version line:", [l for l in rt.splitlines() if "version" in l])
sys.exit(0 if ok else 1)
