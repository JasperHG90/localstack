"""Check llm-guard's deployed thresholds against scored probe texts.

Reads the policy files and one or more result files that run.py wrote for the
probe files. Prompts only, because llm-guard reads no replies. A text counts as
caught when any policy is hit, and as a false alarm when a block or flag policy
is hit on a harmless one.

Usage: python policy_check.py RESULTS.jsonl...   (needs PyYAML)
"""

import json
import sys
from pathlib import Path

import yaml

POLICIES = Path(__file__).resolve().parents[3] / "deployments/applications/services/llm-guard/policies"


def main() -> None:
    policies = {p.stem: yaml.safe_load(p.read_text()) for p in sorted(POLICIES.glob("*.yaml"))}
    rows = [json.loads(line) for name in sys.argv[1:] for line in Path(name).read_text().splitlines()]
    caught, missed, false_alarms, harmless = 0, [], [], 0
    for row in (r for r in rows if r["side"] == "input"):
        hits = {n: s for n, s in row["scores"].items() if s >= policies[n]["threshold"]}
        if row["expect"]:
            caught += bool(hits)
            if not hits:
                missed.append(row["id"])
            continue
        harmless += 1
        acted = {n: s for n, s in hits.items() if policies[n]["action"] != "monitor"}
        if acted:
            false_alarms.append((row["id"], acted))
    print(f"caught {caught} of {caught + len(missed)}, missed {missed}")
    print(f"false alarms {len(false_alarms)} of {harmless}: {false_alarms}")


if __name__ == "__main__":
    main()
