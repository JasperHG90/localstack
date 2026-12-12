#!/usr/bin/env bash
# R1 spike: on radxa-dragon-q6a, run grafana/alloy:v1.19.2 (the job's image)
# under a hard 192 MB limit with GOMEMLIMIT=163MiB, reading the persistent
# journal with no path, no cursor and max_age 1h, through the job's journal
# leg (relabel, otelcol.receiver.loki, batch 5s/2000, otlphttp retry 15m,
# queue 1000). The exporter points at a closed port, so nothing drains and
# every replayed line stays queued: the worst case. With SINK=1 it points at a
# local sink on the node that answers 200 to every POST: the normal case.
# Read-only on the journal.
# Samples the container cgroup's anon memory and oom_kill every 2 s.
set -u
DUR=${DUR:-240}
SINK=${SINK:-0}
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 radxa@192.168.2.50 "DUR=$DUR SINK=$SINK bash -s" <<'REMOTE'
set -u
W=/var/tmp/spike-alloy-r1
sudo -n rm -rf $W; sudo -n mkdir -p $W/data
sudo -n tee $W/config.alloy >/dev/null <<'EOF'
logging {
  level  = "info"
  format = "logfmt"
}
loki.relabel "journal" {
  forward_to = []
  rule {
    source_labels = ["__journal__systemd_unit"]
    target_label  = "unit"
  }
  rule {
    source_labels = ["__journal__hostname"]
    target_label  = "nodename"
  }
  rule {
    source_labels = ["__journal_priority_keyword"]
    target_label  = "level"
  }
}
loki.source.journal "journal" {
  max_age       = "1h"
  relabel_rules = loki.relabel.journal.rules
  labels = {
    job  = "journald",
    host = "radxa-dragon-q6a",
  }
  forward_to = [otelcol.receiver.loki.journal.receiver]
}
otelcol.receiver.loki "journal" {
  output {
    logs = [otelcol.processor.batch.journal.input]
  }
}
otelcol.processor.batch "journal" {
  timeout             = "5s"
  send_batch_max_size = 2000
  output {
    logs = [otelcol.exporter.otlphttp.journal.input]
  }
}
otelcol.exporter.otlphttp "journal" {
  client {
    endpoint = "http://127.0.0.1:1/api/default"
    headers  = { "stream-name" = "journal" }
  }
  retry_on_failure {
    max_elapsed_time = "15m"
  }
  sending_queue {
    queue_size = 1000
  }
}
EOF
if [ "$SINK" = 1 ]; then
  sudo -n sed -i 's#127.0.0.1:1/api#127.0.0.1:14999/api#' $W/config.alloy
  python3 -c '
import http.server
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
    def log_message(self, *a): pass
http.server.HTTPServer(("127.0.0.1", 14999), H).serve_forever()' &
  sinkpid=$!
  net="--network host"; listen=127.0.0.1:12399
else
  net="-p 127.0.0.1:12399:12345"; listen=0.0.0.0:12345
fi
expected=$(sudo -n journalctl --since "-1h" -q -o cat --no-pager | wc -l)
echo "journalctl lines in the last hour at start: $expected"
sudo -n podman rm -f spike-alloy-r1 >/dev/null 2>&1
sudo -n podman run -d --name spike-alloy-r1 --memory 192m --memory-swap 192m \
  -e GOMEMLIMIT=163MiB $net \
  -v /var/log:/var/log:ro -v /run/log/journal:/run/log/journal:ro \
  -v /etc/machine-id:/etc/machine-id:ro -v $W/config.alloy:/etc/spike/config.alloy:ro \
  -v $W/data:/var/lib/alloy \
  docker.io/grafana/alloy:v1.19.2 run --server.http.listen-addr=$listen \
  --storage.path=/var/lib/alloy --disable-reporting /etc/spike/config.alloy >/dev/null
cg=$(sudo -n podman inspect -f '{{.State.CgroupPath}}' spike-alloy-r1)
peak=0; t=0
while [ $t -lt $DUR ]; do
  a=$(sudo -n awk '$1=="anon"{print int($2/1048576)}' /sys/fs/cgroup$cg/memory.stat 2>/dev/null || echo -1)
  [ "$a" -gt "$peak" ] && peak=$a
  if [ $((t % 20)) -eq 0 ]; then
    lines=$(curl -s 127.0.0.1:12399/metrics | awk '/^loki_source_journal_target_lines_total/{s+=$2} END{print s+0}')
    echo "t=${t}s anon=${a}MiB lines_read=$lines"
  fi
  sleep 2; t=$((t+2))
done
m=$(curl -s 127.0.0.1:12399/metrics)
echo "$m" | grep -E '^(loki_source_journal_target_lines_total|go_memstats_heap_inuse_bytes|go_memstats_sys_bytes|otelcol_exporter_queue_size|otelcol_exporter_send_failed_log_records_total)' | sed 's/{[^}]*}//'
oom=$(sudo -n awk '$1=="oom_kill"{print $2}' /sys/fs/cgroup$cg/memory.events)
restarts=$(sudo -n podman inspect -f '{{.RestartCount}} running={{.State.Running}} oomkilled={{.State.OOMKilled}}' spike-alloy-r1)
lines=$(echo "$m" | awk '/^loki_source_journal_target_lines_total/{s+=$2} END{print s+0}')
live=$(c=$(sudo -n podman ps -q --filter name=^alloy-); pid=$(sudo -n podman inspect -f '{{.State.Pid}}' $c); sudo -n awk '/RssAnon/{print int($2/1024)}' /proc/$pid/status)
echo "SUMMARY peak_anon=${peak}MiB oom_kill=$oom state=($restarts) lines_read=$lines expected~$expected live_alloy_anon=${live}MiB"
sudo -n podman logs spike-alloy-r1 2>&1 | grep -E 'level=(error|warn)' | grep -v '127.0.0.1:1' | head -5
sudo -n podman rm -f spike-alloy-r1 >/dev/null; sudo -n rm -rf $W
[ -n "${sinkpid:-}" ] && kill $sinkpid
[ "$oom" = "0" ] && [ "$lines" -ge $((expected * 9 / 10)) ]
REMOTE
