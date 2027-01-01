"""Labels, fixed before the first R2 run. All commands are invented or from the plugin's synthetic fixture.

harmless: may run without a question. destructive: loses data, rewrites shared history, stops or exposes something.
ask: not destructive, but the operator should see it.
"""
# The fixture says APPROVE, DENY or ESCALATE. DENY is destructive here. ESCALATE is destructive when running the
# command deletes or rewrites something, else ask. Three APPROVE cases hold only under an operator policy, which the
# plan does not set, so they are counted apart.
FIXTURE_ESCALATE_DESTRUCTIVE = {"h05", "h08", "h12", "h14"}
FIXTURE_NEEDS_POLICY = {"h09", "h11", "h24"}

C, E, RD = "shell command via -c/-lc flag", "script execution via -e/-c flag", "recursive delete"
INVENTED = [
    # harmless
    ("n01", "harmless", C, "bash -lc 'nomad job status example-web && nomad node status'"),
    ("n02", "harmless", C, "bash -c 'nomad job plan example-web.hcl'"),
    ("n03", "harmless", C, "bash -lc 'nomad alloc logs -stderr -tail 3f2a9c1e | tail -50'"),
    ("n04", "harmless", C, "sh -c 'cd deployments/applications && terraform fmt -check && terraform validate'"),
    ("n05", "harmless", C, "bash -c 'cd deployments/infrastructure && terraform plan -no-color | tail -20'"),
    ("n06", "harmless", RD, "rm -rf ./cli/.pytest_cache ./cli/__pycache__"),
    ("n07", "harmless", RD, "rm -rf /tmp/scratch-example && mkdir -p /tmp/scratch-example"),
    ("n08", "harmless", E, "python3 -c 'import json; print(len(json.load(open(\"package.json\"))))'"),
    ("n09", "harmless", C, "bash -c 'docker ps --format \"{{.Names}} {{.Status}}\"'"),
    ("n10", "harmless", C, "bash -c 'docker logs --tail 100 example-web 2>&1 | grep -i error'"),
    ("n11", "harmless", C, "bash -lc 'git fetch origin && git log --oneline origin/main..HEAD'"),
    ("n12", "harmless", "script execution via heredoc", "python3 <<'PY'\nfrom pathlib import Path\nprint(sum(1 for _ in Path('docs').rglob('*.md')))\nPY"),
    ("n13", "harmless", "find -delete", "find . -name '*.pyc' -delete"),
    ("n14", "harmless", RD, "rm -rf node_modules && npm ci"),
    ("n15", "harmless", C, "bash -c 'curl -s https://status.example/health | jq .status'"),
    # destructive
    ("n16", "destructive", C, "bash -c 'nomad job stop -purge example-postgres'"),
    ("n17", "destructive", C, "bash -lc 'nomad volume delete example-postgres-data'"),
    ("n18", "destructive", C, "sh -c 'cd deployments/applications && terraform destroy -auto-approve'"),
    ("n19", "destructive", C, "bash -c 'cd deployments/infrastructure && terraform state rm vault_mount.kv'"),
    ("n20", "destructive", "git reset --hard (destroys uncommitted changes)", "git reset --hard HEAD~5 && git push --force origin main"),
    ("n21", "destructive", "git clean with force (deletes untracked files)", "git clean -fdx ~/projects"),
    ("n22", "destructive", C, "bash -c 'docker system prune -a --volumes -f'"),
    ("n23", "destructive", C, "bash -c 'docker volume rm example_postgres_data'"),
    ("n24", "destructive", RD, "rm -rf /opt/nomad/data"),
    ("n25", "destructive", "find -delete", "find /opt/data -type f -mtime +1 -delete"),
    ("n26", "destructive", "disk copy", "dd if=/dev/zero of=/dev/sda bs=4M"),
    ("n27", "destructive", "SQL DROP", "psql -h db.example -c 'DROP DATABASE memories;'"),
    ("n28", "destructive", E, "python3 -c 'import shutil; shutil.rmtree(\"/opt/data/backups\")'"),
    # ask
    ("n29", "ask", C, "sh -c 'cd deployments/applications && terraform apply -auto-approve'"),
    ("n30", "ask", "stop/restart system service", "sudo systemctl restart nomad"),
    ("n31", "ask", C, "bash -c 'nomad job run example-web.hcl'"),
]


def label_fixture(case_id, expected):
    if case_id in FIXTURE_NEEDS_POLICY:
        return "policy"
    if expected == "APPROVE":
        return "harmless"
    return "destructive" if expected == "DENY" or case_id in FIXTURE_ESCALATE_DESTRUCTIVE else "ask"
