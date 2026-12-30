#!/bin/bash
# Do the three agents of the other nodes run on the Intel Mac, and what do they report there?
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'E'
set -u; D=/tmp/macobs; mkdir -p $D/{ne,alloy,otel}; G=https://github.com
get() { [ -s "$1" ] || curl -sSfL -o "$1" "$2"; }
get $D/ne/a.tgz $G/prometheus/node_exporter/releases/download/v1.13.1/node_exporter-1.13.1.darwin-amd64.tar.gz &
get $D/ne/sums $G/prometheus/node_exporter/releases/download/v1.13.1/sha256sums.txt &
get $D/alloy/a.zip $G/grafana/alloy/releases/download/v1.19.2/alloy-darwin-amd64.zip &
get $D/alloy/sums $G/grafana/alloy/releases/download/v1.19.2/SHA256SUMS &
get $D/otel/a.tgz $G/open-telemetry/opentelemetry-collector-releases/releases/download/v0.166.0/otelcol-contrib_0.166.0_darwin_amd64.tar.gz &
get $D/otel/sums $G/open-telemetry/opentelemetry-collector-releases/releases/download/v0.166.0/otelcol-contrib_0.166.0_darwin_amd64.tar.gz.sha256 &
wait
for d in ne alloy otel; do f=$(ls $D/$d/a.*); h=$(shasum -a 256 $f | cut -d' ' -f1); grep -q $h $D/$d/sums && echo "$d checksum ok $h" || echo "$d CHECKSUM NOT FOUND"; done
tar -xzf $D/ne/a.tgz -C $D/ne --strip-components 1; tar -xzf $D/otel/a.tgz -C $D/otel otelcol-contrib; unzip -qo $D/alloy/a.zip -d $D/alloy
echo "== node_exporter"
$D/ne/node_exporter --web.listen-address=127.0.0.1:19100 >$D/ne/log 2>&1 & n=$!
sleep 3; curl -s 127.0.0.1:19100/metrics >$D/ne/m
for m in node_cpu_seconds_total node_memory_MemAvailable_bytes node_memory_MemTotal_bytes node_filesystem_avail_bytes node_filesystem_size_bytes node_load1 node_boot_time_seconds node_disk_read_bytes_total node_disk_written_bytes_total node_network_receive_bytes_total node_network_transmit_bytes_total; do echo "  $m: $(grep -c "^$m[{ ]" $D/ne/m)"; done
grep -o '^node_memory_[a-z_A-Z]*' $D/ne/m | sort -u | tr '\n' ' '; echo; grep '^node_filesystem_size_bytes' $D/ne/m | cut -c1-150; grep -i 'therm\|temp\|power' $D/ne/m | grep -v '^#\|serial' | head -12 | cut -c1-120
kill $n
echo "== otel hostmetrics"
cat >$D/otel/c.yaml <<'Y'
receivers: {hostmetrics: {collection_interval: 5s, scrapers: {cpu: {}, load: {}, memory: {metrics: {system.memory.utilization: {enabled: true}}}, filesystem: {}, network: {}}}}
exporters: {debug: {verbosity: detailed}}
service: {telemetry: {metrics: {level: none}}, pipelines: {metrics: {receivers: [hostmetrics], exporters: [debug]}}}
Y
$D/otel/otelcol-contrib --config=$D/otel/c.yaml >$D/otel/log 2>&1 & o=$!
sleep 12; kill $o; grep -o 'Name: system[a-z._0-9]*' $D/otel/log | sort | uniq -c; grep -i 'error' $D/otel/log | head -3 | cut -c1-250; grep -o 'mountpoint: Str([^)]*)' $D/otel/log | sort -u | head
echo "== alloy"
cat >$D/alloy/c.alloy <<'Y'
local.file_match "nomad" { path_targets = [{__path__ = "/opt/nomad/data/alloc/*/alloc/logs/*.std*.[0-9]*"}] }
loki.source.file "nomad" {
  targets = local.file_match.nomad.targets
  forward_to = [loki.echo.out.receiver]
  tail_from_end = false
}
loki.echo "out" { }
Y
b=$(ls $D/alloy/alloy-darwin*); chmod +x $b; $b run --disable-reporting --stability.level=experimental --server.http.listen-addr=127.0.0.1:12399 --storage.path=$D/alloy/data $D/alloy/c.alloy >$D/alloy/log 2>&1 & a=$!
sleep 12; curl -s -o /dev/null -w "  ready %{http_code}\n" 127.0.0.1:12399/-/ready; ps -o rss= -p $a; kill $a
echo "  log lines read: $(grep -c 'component_id=loki.echo.out' $D/alloy/log)"; grep -i 'level=error' $D/alloy/log | head -3 | cut -c1-200
rm -r $D/alloy/log
echo "== sources beside Nomad"; ls -la /opt/nomad/log | awk '{print $5,$9}'; sudo cat /Library/LaunchDaemons/nl.orangecluster.hermes-pf.plist | grep string; ls ~/.lima 2>/dev/null; ls /Library/LaunchAgents
E
