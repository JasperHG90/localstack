"""Spike R2: does OpenViking link a memory to a cited resource URI that does not
exist at commit time, and does a later recursive delete of that resource find
and unlink the memory? Compared with a resource that exists before commit.
Exits 0 only when the late case links and is cleaned up like the early case."""
import json, re, sys, time, threading, urllib.parse, urllib.request, uuid

T = open('/tmp/claude-1000/s/325877320613/scratchpad/ovtoken').read().strip()
U = 'https://openviking-api.lab.orangecluster.nl'
OUT = '/tmp/claude-1000/s/325877320613/scratchpad/spike-r2/'
BASE = 'viking://user/jasper/resources/spikes/r2/'
MEM = 'viking://user/jasper/memories'
CASES = {'late': 'spike_r2_late_heron', 'early': 'spike_r2_early_ibis'}
RUN = uuid.uuid4().hex[:6]


def call(method, path, body=None, query=None, timeout=300):
    url = U + path + ('?' + urllib.parse.urlencode(query) if query else '')
    req = urllib.request.Request(url, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Authorization': 'Bearer ' + T, 'Content-Type': 'application/json'})
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        return {'status': 'http_error', 'code': e.code, 'body': e.read().decode()[:400]}


def upload(name, text):
    b = uuid.uuid4().hex
    data = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f'Content-Type: text/markdown\r\n\r\n{text}\r\n--{b}--\r\n').encode()
    req = urllib.request.Request(U + '/api/v1/resources/temp_upload', method='POST', data=data,
        headers={'Authorization': 'Bearer ' + T, 'Content-Type': f'multipart/form-data; boundary={b}'})
    tid = json.load(urllib.request.urlopen(req, timeout=120))['result']['temp_file_id']
    return call('POST', '/api/v1/resources', {'temp_file_id': tid, 'to': BASE + name,
                'source_name': name, 'wait': True})


def doc(entity):
    return f'# {entity}\n\n{entity} is an invented test fixture for a spike. It has no meaning.\n'


def wait_task(tid):
    while True:
        d = call('GET', f'/api/v1/tasks/{tid}')['result']
        if d['status'] in ('completed', 'failed', 'cancelled'):
            return d
        time.sleep(10)


results = {}


def session(case, entity):
    uri = BASE + entity + '.md'
    sid = f'spike-r2-{case}-{RUN}'
    call('POST', '/api/v1/sessions', {'session_id': sid, 'memory_policy': {
        'self': {'enabled': True}, 'peer': {'enabled': False},
        'memory_types': ['entities'], 'working_memory': {'enabled': False}}})
    msg = (f'Remember this durable fact. {entity} is an invented test service that runs on node '
           f'{entity}_node and listens on port 4{len(entity)}21. Its design note is the resource '
           f'{uri} . Keep a link to that resource in the memory about {entity}.')
    call('POST', f'/api/v1/sessions/{sid}/messages', {'role': 'user', 'content': msg})
    t0 = time.time()
    c = call('POST', f'/api/v1/sessions/{sid}/commit', {})
    task = wait_task(c['result']['task_id'])
    results[case] = {'sid': sid, 'uri': uri, 'status': task['status'], 'error': task.get('error'),
                     'secs': round(time.time() - t0), 'result': task.get('result')}


def grep_mem(pattern):
    r = call('POST', '/api/v1/search/grep', {'uri': MEM, 'pattern': pattern,
             'case_insensitive': True, 'node_limit': 500})
    res = r.get('result') or {}
    matches = res.get('matches', res) if isinstance(res, dict) else res
    uris = set()
    for m in matches or []:
        u = m.get('uri') if isinstance(m, dict) else None
        if u:
            uris.add(u)
    return sorted(uris), r


def read_raw(uri):
    r = call('GET', '/api/v1/content/read', query={'uri': uri, 'raw': 'true'})
    return r.get('result') if isinstance(r.get('result'), str) else json.dumps(r.get('result'))


log = {'run': RUN}
# 1. early resource exists before its session commits; late does not exist yet.
log['add_early'] = upload(CASES['early'] + '.md', doc(CASES['early'])).get('status')
log['stat_late_before'] = call('GET', '/api/v1/fs/stat', query={'uri': BASE + CASES['late'] + '.md'}).get('status')
ths = [threading.Thread(target=session, args=(k, v)) for k, v in CASES.items()]
[t.start() for t in ths]
[t.join() for t in ths]

# 2. inspect memories that name each entity
link = {}
for case, entity in CASES.items():
    r = results[case]
    log[case] = {k: r[k] for k in ('sid', 'status', 'error', 'secs')}
    diff = (r['result'] or {}).get('memory_diff_uri')
    if diff:
        open(OUT + f'{case}.diff.txt', 'w').write(read_raw(diff) or '')
    uris, _ = grep_mem(entity.replace('_', '.'))
    files = {}
    for u in uris:
        raw = read_raw(u) or ''
        open(OUT + f'{case}.mem.' + u.rsplit('/', 1)[-1] + '.txt', 'w').write(raw)
        files[u] = {'cites_uri_in_text': r['uri'] in raw,
                    'resource_refs_has_uri': bool(re.search(r'resource_refs[\s\S]*' + re.escape(r['uri']), raw))}
    link[case] = files
    log[case]['memory_files'] = files
print(json.dumps(log, indent=1))

# 3. late resource arrives after the memory; then delete both recursively.
log['add_late'] = upload(CASES['late'] + '.md', doc(CASES['late'])).get('status')
cleanup = {}
for case, entity in CASES.items():
    d = call('DELETE', '/api/v1/resources', query={'uri': BASE + entity + '.md', 'recursive': 'true'}, timeout=1900)
    mc = (d.get('result') or {}).get('memory_cleanup')
    cleanup[case] = mc
    after = {u: (r['uri'] in (read_raw(u) or '')) for u in link[case]}
    print(json.dumps({'delete': case, 'status': d.get('status'),
                      'memory_cleanup': {k: v for k, v in (mc or {}).items() if k != 'memory_commit'},
                      'memory_commit_status': ((mc or {}).get('memory_commit') or {}).get('status'),
                      'uri_still_in_memory_after_delete': after}, indent=1))
json.dump({'log': log, 'cleanup': cleanup}, open(OUT + 'evidence.json', 'w'), indent=1, default=str)


def linked(case):
    return any(f['resource_refs_has_uri'] for f in link[case].values())


def found(case):
    mc = cleanup[case] or {}
    hit = set(mc.get('memory_uris', [])) | set(mc.get('deleted_memory_uris', []))
    return bool(hit & set(link[case]))


verdict = {c: {'linked_at_commit': linked(c), 'found_by_delete': found(c)} for c in CASES}
print(json.dumps({'verdict': verdict}, indent=1))
sys.exit(0 if verdict['late'] == verdict['early'] == {'linked_at_commit': True, 'found_by_delete': True} else 1)
