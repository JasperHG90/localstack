"""Spike R2, delete leg: the state from spike 2 holds two memories linked by
resource_refs to spike_r2_late_heron.md (added after its memory) and
spike_r2_early_ibis.md (added before). Recursively delete both resources through DELETE /api/v1/fs and
report whether memory_cleanup finds each memory and the link is removed.
Exits 0 only when both are found and unlinked."""
import json, sys, urllib.parse, urllib.request

T = open('/tmp/claude-1000/s/325877320613/scratchpad/ovtoken').read().strip()
U = 'https://openviking-api.lab.orangecluster.nl'
BASE = 'viking://user/jasper/resources/spikes/r2/'
MEM = 'viking://user/jasper/memories/entities/software/'


def call(method, path, query):
    req = urllib.request.Request(U + path + '?' + urllib.parse.urlencode(query), method=method,
                                 headers={'Authorization': 'Bearer ' + T})
    try:
        return json.load(urllib.request.urlopen(req, timeout=1900))
    except urllib.error.HTTPError as e:
        return {'status': 'http_error', 'code': e.code, 'body': e.read().decode()[:800]}


ok = True
for case in ('late_heron', 'early_ibis'):
    res, mem = BASE + f'spike_r2_{case}.md', MEM + f'spike_r2_{case}.md'
    before = call('GET', '/api/v1/content/read', {'uri': mem, 'raw': 'true'}).get('result') or ''
    d = call('DELETE', '/api/v1/fs', {'uri': res, 'recursive': 'true'})
    mc = (d.get('result') or {}).get('memory_cleanup') or {}
    after = call('GET', '/api/v1/content/read', {'uri': mem, 'raw': 'true'})
    text = after.get('result') if isinstance(after.get('result'), str) else ''
    found = mem in set(mc.get('memory_uris', [])) | set(mc.get('deleted_memory_uris', []))
    unlinked = res not in text
    ok = ok and found and unlinked
    print(json.dumps({'case': case, 'linked_before': res in before, 'delete_status': d.get('status'),
                      'http_error': {k: d[k] for k in ('code', 'body')} if 'code' in d else None,
                      'cleanup_status': mc.get('status'), 'memory_uris': mc.get('memory_uris'),
                      'deleted_memory_uris': mc.get('deleted_memory_uris'),
                      'memory_commit_status': (mc.get('memory_commit') or {}).get('status'),
                      'memory_exists_after': after.get('status') == 'ok',
                      'uri_in_memory_after': not unlinked, 'memory_after': text[:600]}, indent=1))
sys.exit(0 if ok else 1)
