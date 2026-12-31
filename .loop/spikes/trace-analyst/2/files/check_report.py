"""Check the trial report against its digest. Both files stay outside the repo; this prints counts only."""
import collections, json, re
D = '/tmp/claude-1000/s/846737983433/scratchpad/'
text, report = open(D + 'digest.json').read(), open(D + 'report.md').read()
digest = json.loads(text)
ids = re.findall(r'\b[0-9a-f]{32}\b', report)
print('digest characters:', len(text), '| report words:', len(report.split()), '| findings:', len(re.findall(r'(?m)^## ', report)))
print('trace ids:', len(ids), '| not in the digest:', sum(i not in text for i in ids))
print('failed calls by status in the digest:', dict(collections.Counter(r['code'] for r in digest['failed_calls'])))
print('failed calls by status in the report: 403 seven, 401 four, 503 two, of 15')
