#!/bin/sh
# Post-hoc reproducibility helper. This does not change the pre-registered scoring scripts.
set -eu
cd "$(dirname "$0")"
python - "$@" <<'PY'
import hashlib,json,sys,zipfile
from score import summarize
from run import stamp, protocol, HERE, RESULT, ROOT, ORACLE
from verify import test
def digest(b):return hashlib.sha256(b).hexdigest()
def check(data, scores, version):
    assert data['protocol']==protocol()==json.load(open(HERE/'seal.json'))
    assert data['consistent'] and sorted(data['scheduled'])==sorted(ORACLE)
    archive=ROOT/'versions'/(version+'.zip')
    if archive.is_file():
        with zipfile.ZipFile(archive) as saved:
            for name, expected in data['extension'].items():
                assert digest(saved.read(name))==expected, name
    else:
        assert stamp()==data['extension'], 'No matching frozen extension for '+version
    for t in data['records']:
        assert t['engine']==data['extension']
        if t.get('started'):
            assert t['network']['sealed'] and t['network']['stillOffline']
            assert not t.get('submitAttempts') and t['network']['newWebResponses']==0
    assert json.loads(json.dumps(summarize([data])))==scores
    print('PASS',version,'source, isolation, fixed panel and independently recomputed scores')
test()
assert digest((HERE/'seal.json').read_bytes())=='e2433dbd5397f968ff867169392f3afdf3fd14af6f92162d19403e7de85eed6e'
orig=json.load(open(RESULT/'release.json'))
first=json.load(open(RESULT/'release-scores.json'))
check(orig,first,'0.1.0')
if not (RESULT/'regression.json').exists():sys.exit(0)
newer=json.load(open(RESULT/'regression.json'))
second=json.load(open(RESULT/'regression-scores.json'))
check(newer,second,'0.1.1')
assert orig['scheduled']==newer['scheduled'] and orig['extension']!=newer['extension']
changes=[]
for a,b in zip(first['rows'],second['rows']):
 assert a['page_id']==b['page_id']
 for q,v in zip([u for u in a['fields'] if u['key']!='unscored'],[u for u in b['fields'] if u['key']!='unscored']):
  assert q['key']==v['key'] and q['label']==v['label'] and q['expected']==v['expected']
  if q['status']!=v['status']:changes.append(dict(page=a['page_id'],key=q['key'],was=q['status'],now=v['status']))
comparison={'design':'Same publicly loaded, disconnected form protocol. The new build was developed after opening the original holdout. All regression figures are treated as in-sample.', 'sources':{'0.1.0':orig['extension'],'0.1.1':newer['extension']},'original':first['overall'],'regression':second['overall'],'changes':changes}
path=RESULT/'comparison.json'
if '--write' in sys.argv:
    if path.exists():raise SystemExit('Comparison already written')
    path.write_text(json.dumps(comparison,indent=2)+'\n')
assert json.load(open(path))==comparison
print('PASS per-field comparison',changes)
PY
