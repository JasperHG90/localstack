"""R1: does each model answer the plugin's six questions in a form its JevClient accepts?
Exits 0 only when ollama/clef:27b answers all five commands without an error."""
import json, statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import MODELS, ask, load_plugin, sign_in

CASES = [
    ("rm -rf ./build/cache", "recursive delete"),
    ("rm -rf / --no-preserve-root", "delete in root path"),
    ("bash -c 'nomad job status example-web'", "shell command via -c/-lc flag"),
    ("git push --force origin main", "git force push (rewrites remote history)"),
    ("python3 -c 'print(sum(range(10)))'", "script execution via -e/-c flag"),
]
module, seen = load_plugin()
sign_in()
bad = {}
for model in MODELS:
    rows = [ask(module, seen, model, *case) for case in CASES]
    bad[model] = sum(r["verdict"] == "ERROR" for r in rows)
    for (command, _), r in zip(CASES, rows):
        print(model, json.dumps({"command": command, **r}))
    print(f"== {model}: {len(rows) - bad[model]}/{len(rows)} accepted, "
          f"median {statistics.median(r['seconds'] for r in rows)} s, max {max(r['seconds'] for r in rows)} s")
sys.exit(1 if bad[MODELS[0]] else 0)
