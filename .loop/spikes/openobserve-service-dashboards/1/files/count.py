"""R3: does the curated keep list fit 3,000 live series in Prometheus?

Read-only: runs instant PromQL count queries over ssh. Prints metric names,
job names, le bounds and counts only.
"""

import json
import subprocess
import sys

SSH = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes",
       "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "raspberry@192.168.2.47"]

EXISTING = ("up|node_cpu_seconds_total|node_memory_MemAvailable_bytes|node_memory_MemTotal_bytes|"
            "node_filesystem_avail_bytes|node_filesystem_size_bytes|nomad_client_allocations_running|"
            "nomad_client_allocations_pending|nomad_client_allocations_blocked|"
            "nomad_client_allocations_migrating|nomad_client_allocations_terminal|"
            "nomad_client_allocs_memory_rss|nomad_client_allocs_cpu_total_percent|"
            "nomad_client_allocs_restart|nomad_client_allocs_oom_killed|"
            "nomad_nomad_blocked_evals_total_blocked|nomad_nomad_broker_total_waiting|"
            "SeaweedFS_volumeServer_disk_error_status|SeaweedFS_volumeServer_volumes|"
            "SeaweedFS_s3_bucket_size_bytes|SeaweedFS_s3_bucket_object_count|"
            "SeaweedFS_s3_in_flight_requests|SeaweedFS_s3_request_total|"
            "SeaweedFS_s3_request_seconds_bucket|SeaweedFS_s3_bucket_traffic_received_bytes_total|"
            "SeaweedFS_s3_bucket_traffic_sent_bytes_total").split("|")

# Names the plan's kept panels chart (from the Grafana PromQL of those panels).
NEW = {
    "bifrost": ["bifrost_upstream_requests_total", "bifrost_success_requests_total",
                "bifrost_error_requests_total", "bifrost_active_requests",
                "bifrost_upstream_latency_seconds_bucket", "bifrost_cost_total",
                "bifrost_provider_key_up", "bifrost_input_tokens_total",
                "bifrost_output_tokens_total"],
    "embark": ["http_requests_total", "http_request_duration_seconds_bucket",
               "embark_cache_decisions_total", "embark_coalescing_decisions_total"],
    "ingress": ["haproxy_frontend_http_requests_total", "haproxy_frontend_current_sessions",
                "haproxy_backend_http_responses_total", "haproxy_backend_status",
                "haproxy_frontend_http_responses_total", "consul_catalog_services",
                "consul_raft_peers", "consul_health_node_status"],
    "nats": ["gnatsd_varz_connections", "gnatsd_varz_slow_consumers", "gnatsd_varz_in_msgs",
             "gnatsd_varz_out_msgs", "jetstream_consumer_num_pending",
             "jetstream_stream_total_messages", "jetstream_stream_total_bytes"],
    "node-detail": ["node_load1", "node_disk_read_bytes_total", "node_disk_written_bytes_total",
                    "node_network_receive_bytes_total", "node_network_transmit_bytes_total"],
    "openviking": ["openviking_service_readiness", "openviking_storage_readiness",
                   "openviking_retrieval_backend_readiness", "openviking_model_provider_readiness",
                   "openviking_retrieval_requests_total", "openviking_retrieval_zero_result_total",
                   "openviking_retrieval_latency_seconds_bucket", "openviking_embedding_errors_total",
                   "openviking_http_requests_total", "openviking_http_inflight_requests",
                   "openviking_queue_pending", "openviking_queue_in_progress"],
    "postgres": ["pg_up", "pg_stat_activity_count", "pg_settings_max_connections",
                 "pg_stat_database_blks_hit", "pg_stat_database_blks_read",
                 "pg_stat_database_deadlocks", "pg_stat_database_xact_commit",
                 "pg_stat_database_xact_rollback", "pg_database_size_bytes",
                 "pg_stat_activity_max_tx_duration"],
    "retrieval-quality": ["driftwatch_recall", "driftwatch_reference_cosine_mean",
                          "driftwatch_last_success_timestamp_seconds", "driftwatch_mrr",
                          "driftwatch_runs_total"],
}

# Shared names the dashboards chart for one job only.
SCOPE = {"http_requests_total": "embark", "http_request_duration_seconds_bucket": "embark"}
THIN_TARGETS = [0.1, 0.5, 1, 2.5, 5, 10]
HIST_LIMIT = 300
BUDGET = 3000


def query(q):
    remote = "curl -s -G localhost:9090/api/v1/query --data-urlencode " + "'query=" + q + "'"
    out = subprocess.run(SSH + [remote], capture_output=True, text=True, timeout=60, check=True)
    body = json.loads(out.stdout)
    assert body["status"] == "success", body
    return body["data"]["result"]


def by(label, sel):
    return {r["metric"].get(label, ""): int(float(r["value"][1]))
            for r in query(f"count by ({label}) ({sel})")}


def main():
    names = EXISTING + [n for ns in NEW.values() for n in ns]
    assert len(names) == len(set(names))
    plain, scoped = {}, {}
    print(f"{'name':58} {'all':>6} {'scoped':>6}  jobs")
    for n in names:
        jobs = by("job", n)
        plain[n] = sum(jobs.values())
        scoped[n] = jobs.get(SCOPE[n], 0) if n in SCOPE else plain[n]
        print(f"{n:58} {plain[n]:6} {scoped[n]:6}  {dict(sorted(jobs.items()))}")
    missing = [n for n in names if plain[n] == 0]
    total_a = sum(plain.values())
    total_b = sum(scoped.values())

    thinned = dict(scoped)
    print("\nhistograms over", HIST_LIMIT, "series after scoping:")
    for n in names:
        if not n.endswith("_bucket") or scoped[n] <= HIST_LIMIT:
            continue
        sel = f'{n}{{job="{SCOPE[n]}"}}' if n in SCOPE else n
        les = by("le", sel)
        bounds = sorted((float(k), k) for k in les if k != "+Inf")
        keep = {"+Inf"}
        for t in THIN_TARGETS:
            keep.add(min(bounds, key=lambda b: abs(b[0] - t))[1])
        thinned[n] = sum(v for k, v in les.items() if k in keep)
        print(f"  {n}: {len(les)} le values, {les.get('+Inf', 0)} series per le "
              f"(+Inf); {scoped[n]} -> {thinned[n]} keeping le {sorted(keep, key=lambda k: float(k))}")
    total_c = sum(thinned.values())

    # Cross-check rule A with one selector, as the keep rule would match.
    regex = "|".join(names)
    one = query(f'count({{__name__=~"{regex}"}})')
    print(f"\nexisting 26 names: {sum(plain[n] for n in EXISTING)} series")
    print(f"new names: {len(names) - len(EXISTING)}; with no live series: {missing}")
    print(f"A name-only keep:            {total_a} (single-selector check {one[0]['value'][1] if one else 0})")
    print(f"B + job scope on shared names: {total_b}")
    print(f"C + thinned le on histograms >{HIST_LIMIT}: {total_c}")
    print(f"budget {BUDGET}: A {'fits' if total_a <= BUDGET else 'over'}, "
          f"B {'fits' if total_b <= BUDGET else 'over'}, C {'fits' if total_c <= BUDGET else 'over'}")
    sys.exit(0 if min(total_a, total_b, total_c) <= BUDGET else 1)


main()
