"""Check R3's changed claim (gradual coverage) against the recorded live and local runs.

Claim: an agent restart with extra_labels keeps running tasks, except tasks whose
template uses change_mode = restart (dash backend); containers recreated after the
change carry com.hashicorp.nomad.job_name; Redis is not restarted; and lines from
containers without the label still ship, undelayed (loki.enrich passes unmatched).
"""
import re
import sys

live = open(sys.argv[1]).read()
local = open(sys.argv[2]).read()
checks = []

m = re.search(r"\[labels on\] before (\d+), after (\d+); gone \[(.*?)\]; new id \[(.*?)\]", live)
before, after, gone, new = int(m[1]), int(m[2]), m[3], m[4]
new_ids = [x.strip(" '") for x in new.split(",") if x.strip()]
checks.append(("no task lost on agent restart", before == after and gone == ""))
checks.append(("only dash backend (change_mode restart) recreated",
               all(n.startswith("backend-") for n in new_ids) and len(new_ids) <= 1))
checks.append(("recreated container carries job_name",
               "recreated_has_job_name=True" in live and "'com.hashicorp.nomad.job_name': 'ov-sync-consumer'" in live))
checks.append(("redis not restarted",
               re.search(r"redis id now (\w+) \(baseline (\w+)\)", live) is not None
               and len(set(re.search(r"redis id now (\w+) \(baseline (\w+)\)", live).groups())) == 1))
checks.append(("node restored", "matches original: True" in live and "baseline names missing: []" in live))
checks.append(("unlabelled lines still ship", "PASS: unmatched lines pass, no nomad_job" in local))
checks.append(("unlabelled lines not delayed", "PASS: unmatched not delayed vs matched" in local))

for name, ok in checks:
    print(("PASS" if ok else "FAIL") + ": " + name)
sys.exit(0 if all(ok for _, ok in checks) else 1)
