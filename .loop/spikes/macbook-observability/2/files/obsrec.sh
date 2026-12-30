#!/bin/bash
# Live record of macbook-observability: what arrives, a second playbook run, a second plan of both roots.
S=/tmp/claude-1000/s/239563633393/scratchpad; T=$S/try3
(cd $T/bootstrap && ANSIBLE_CONFIG=$PWD/ansible.cfg ansible-playbook -i inventory/macbook.ini -i inventory/cluster.ini playbooks/configure_macbook.yml 2>&1 | grep -A4 RECAP | cut -c1-90 >$S/r1) &
bash $S/tf.sh $T infrastructure plan nomad_job.prometheus nomad_job.macbook_observability vault_kv_secret_v2.macbook_observability_openobserve nomad_acl_policy.macbook_nomad_allocs >$S/r2 2>&1 &
bash $S/tf.sh $T applications plan terraform_data.openobserve_macbook_token terraform_data.openobserve_alerts terraform_data.openobserve_dashboards 'null_resource.firewall["openobserve"]' >$S/r3 2>&1 &
set -a; . /home/vscode/workspace/.devcontainer/.env; set +a; eval "$(localstack env)"
(cd /home/vscode/workspace/cli && uv run python $S/obslive.py $T 2>&1 | grep -v VIRTUAL)
wait
echo "== second run of the playbook"; cat $S/r1
echo "== second plan, infrastructure"; cat $S/r2
echo "== second plan, applications (the terraform_data run on every apply)"; cat $S/r3
