"""R1: does the consumer's identity token open, fill and commit a session on
OpenViking 0.5.6, with the entity memories landing under jasper's tree?
Exit 0 only when every call succeeds, the marker memory lands under
viking://user/jasper/memories/entities/, no write lands outside it, and the
cleanup leaves search with no marker hit. Prints counts and invented names only.
"""
import json, sys, time, urllib.error, urllib.parse, urllib.request

SCRATCH = '/tmp/claude-1000/s/325877320613/scratchpad/spike-r1'
T = open(SCRATCH + '/consumer_token').read().strip()
U = 'https://openviking-api.lab.orangecluster.nl'
MARK = 'spike_r1_marker_otter'
ENT = 'viking://user/jasper/memories/entities/'
RES = 'viking://user/jasper/resources/spikes/r1/otter-notes.md'


def call(method, path, body=None):
    r = urllib.request.Request(U + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={'Authorization': 'Bearer ' + T, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(r, timeout=180) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def q(**kw):
    return urllib.parse.urlencode(kw)


def search_hits():
    st, d = call('POST', '/api/v1/search/find', {'query': MARK + ' otter relay tool', 'limit': 50})
    res = d.get('result') or {} if isinstance(d, dict) else {}
    hits = [x.get('uri', '') for k in ('memories', 'resources', 'skills') for x in res.get(k) or []]
    return st, [h for h in hits if 'otter' in h.lower() or MARK in h]


ok = True
sid = f'spike-r1-{int(time.time())}'
st, d = call('POST', '/api/v1/sessions', {'session_id': sid, 'memory_policy': {
    'self': {'enabled': True}, 'peer': {'enabled': False},
    'memory_types': ['entities'], 'working_memory': {'enabled': False}}})
print('create session', st, (d.get('result') or {}).get('session_id') if isinstance(d, dict) else d)
if st != 200:
    sys.exit(1)

msg = (f'Push 0000000 changed these files: add notes for {MARK}\n\n'
       f'Added file {RES} (full text):\n\n'
       f'# {MARK}\n\n{MARK} is a fictional command-line tool in the homelab that relays '
       'otter sensor readings from a test bench to a log file every 90 seconds. '
       'It is written in Go, listens on port 47011, and is owned by the operator.')
st, d = call('POST', f'/api/v1/sessions/{sid}/messages', {'role': 'user', 'content': msg})
print('add message', st)
ok &= st == 200

st, d = call('POST', f'/api/v1/sessions/{sid}/commit', {})
print('commit', st)
if st != 200:
    sys.exit(1)
tid = d['result']['task_id']
t0 = time.time()
while True:
    st, t = call('GET', f'/api/v1/tasks/{tid}')
    if st != 200:
        print('task poll', st); sys.exit(1)
    t = t['result']
    if t['status'] in ('completed', 'failed', 'cancelled') or time.time() - t0 > 400:
        break
    time.sleep(5)
r = t.get('result') or {}
print('task', t['status'], 'secs', round(time.time() - t0), 'error', t.get('error'),
      'extracted', r.get('memories_extracted'))
ok &= t['status'] == 'completed'
diff_uri = r.get('memory_diff_uri')
print('diff uri under jasper sessions:', bool(diff_uri and diff_uri.startswith(f'viking://user/jasper/sessions/{sid}/')))

st, d = call('GET', '/api/v1/content/read?' + q(uri=diff_uri)) if diff_uri else (0, None)
diff = json.loads(d['result']) if st == 200 and isinstance(d['result'], str) else (d or {}).get('result') if st == 200 else {}
ops = (diff or {}).get('operations') or {}
writes = [(k, o['uri']) for k in ('adds', 'updates', 'deletes') for o in ops.get(k) or []]
marker = [u for k, u in writes if MARK in u or MARK in json.dumps([o for o in ops.get(k) or [] if o['uri'] == u])]
other = [(k, u) for k, u in writes if u not in marker]
outside = [u for _, u in writes if not u.startswith(ENT)]
print('writes', len(writes), 'marker', len(marker), 'unrelated', len(other), 'outside jasper entities', len(outside))
for u in marker:
    print('  marker', u)
open(SCRATCH + '/unrelated.txt', 'w').write('\n'.join(f'{k} {u}' for k, u in other))
for k, u in other:
    print('  unrelated', k, 'under jasper entities' if u.startswith(ENT) else 'ELSEWHERE')
ok &= bool(marker) and not outside

for u in marker:
    st, d = call('GET', '/api/v1/content/read?' + q(uri=u))
    body = d.get('result', '') if isinstance(d, dict) else ''
    print('  marker cites resource uri:', RES in str(body))

for u in marker:
    st, _ = call('DELETE', '/api/v1/fs?' + q(uri=u))
    print('delete marker', st)
    ok &= st == 200
time.sleep(5)
st, hits = search_hits()
print('search after delete', st, 'marker hits', len(hits), hits)
ok &= st == 200 and not hits
print('RESULT', 'ok' if ok else 'FAIL')
sys.exit(0 if ok else 1)
