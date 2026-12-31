"""Time a day of trace queries in OpenObserve. Prints counts, sizes and seconds, never text."""
import collections, json, os, subprocess, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, '/home/vscode/workspace/deployments/applications/services/openobserve-dataset-feeder')
import feed
s = json.loads(subprocess.check_output(['vault', 'kv', 'get', '-format=json', '-mount=' + os.environ['KVM'], 'default/openobserve-dataset-feeder/openobserve']))['data']['data']
os.environ.update(OPENOBSERVE_USER=s['user'], OPENOBSERVE_TOKEN=s['token'], OPENOBSERVE_URL='https://openobserve.lab.orangecluster.nl')
H = feed.HOUR_MICROSECONDS; end = time.time_ns() // 1000
def timed(name, sql, size=100):
    t = time.time()
    try:
        r = feed.call('_search?type=traces', {'query': {'sql': sql, 'start_time': end - 24 * H, 'end_time': end, 'from': 0, 'size': size}})
        print(f"{name}: {time.time()-t:.1f}s rows={len(r['hits'])} scan_mb={r.get('scan_size')}")
        return r['hits']
    except Exception as e:
        print(f"{name}: {time.time()-t:.1f}s {e!r}"); return []
for h in timed('calls per caller', 'SELECT gateway_caller, count(*) AS n, sum(length(gen_ai_input_messages)) AS chars FROM "default" WHERE gen_ai_input_messages IS NOT NULL GROUP BY gateway_caller'): print('  ', h)
for h in timed('status codes', 'SELECT http_response_status_code AS code, count(*) AS n FROM "default" WHERE gen_ai_operation_name IS NOT NULL GROUP BY http_response_status_code'): print('  ', h)
timed('50 newest full calls', 'SELECT trace_id, gen_ai_input_messages, gen_ai_output_messages FROM "default" WHERE gen_ai_input_messages IS NOT NULL ORDER BY _timestamp DESC', 50)
c = collections.Counter()
for p in feed.rows(feed.PROMPTS, end - 24 * H, end):
    c['masked' if p.get('masked') != 'false' else 'secrets' if 'secrets=' in (p.get('hits') or '') else 'transcript' if feed.TRANSCRIPT in p['prompt'] else 'openviking, no hit' if not p.get('hits') and p.get('caller') == 'openviking' else 'kept or repeated text'] += 1
print('guard prompts, 24h:', dict(c))
