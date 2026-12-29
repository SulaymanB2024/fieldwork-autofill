"""Frozen fresh mail check. The isolated command sees no keys, fixture paths or IDs."""
import hashlib, json, random, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'mail'))
import evaluate
def fingerprint(b):return hashlib.sha256(b).hexdigest()
code=(ROOT/'mail'/'classify.py').read_bytes()
cases=(HERE/'cases.json').read_bytes()
assert fingerprint(cases)=='72225063db177dae8b12bb0826b0cbe0a9634dfa5913d4822d41675b53d8d45b'
assert fingerprint(code)=='dfc055cc5fe06f6c18018ccf0e9b555c373ef6b06c7b818f928b4f86aec1f800'
rows=json.loads(cases)
assert len(rows)==len(set(x['id'] for x in rows))==40
assert set(x['expected'] for x in rows)==set(evaluate.CATEGORIES)
random.Random(170).shuffle(rows)
samples=[dict(format='text',body=r['body'],subject=r['subject']) for r in rows]
pred=evaluate.predict(samples,code)
assert pred==evaluate.predict(samples[::-1],code)[::-1]
report=evaluate.summarize([dict(id=r['id'],slice='independent_author',expected=r['expected'],predicted=v) for r,v in zip(rows,pred,strict=True)])
print(json.dumps(dict(classifier=fingerprint(code),benchmark=fingerprint(cases),summary=report),indent=2))
