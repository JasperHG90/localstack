#!/bin/bash
# Today's history of Nomad's count of running Hermes groups, and what the alert's query returns now.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR raspberry@192.168.2.47 'bash -s' <<'S'
q() { curl -s -G "192.168.2.47:9090/api/v1/$1" "${@:2}"; }
now=$(date +%s)
echo "== groups with no running allocation, minutes in the last 12 hours"
q query_range --data-urlencode 'query=nomad_nomad_job_summary_running{exported_job=~"hermes|hermes-runtime"}' -d start=$((now-43200)) -d end=$now -d step=60 |
  python3 -c '
import json,sys,time
for r in json.load(sys.stdin)["data"]["result"]:
    m=r["metric"]; zero=[int(t) for t,v in r["values"] if v=="0"]
    runs=[]
    for t in zero:
        if runs and t-runs[-1][1]<=60: runs[-1][1]=t
        else: runs.append([t,t])
    print(m["exported_job"],m["task_group"],m.get("node"),":",len(r["values"]),"samples, zero:",[(time.strftime("%H:%M",time.gmtime(a)),(b-a)//60+1) for a,b in runs])'
echo "== the query of the alert, now"
q query --data-urlencode 'query=nomad_nomad_job_summary_running{exported_job=~"hermes|hermes-runtime",task_group=~"hermes|runtime"} == 0'
S
