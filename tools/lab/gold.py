"""Freeze a sample of unseen questions for blind labelling: gold.py  -> .runtime/lab/gold/part-{1,2,3}.json. Prints counts only."""
import collections, hashlib, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from replay import LAB, places
rows = [json.loads(l) for l in (LAB / 'sample/questions.jsonl').read_text().splitlines()]
where, seen, prev, pool = places(), {}, {}, collections.defaultdict(list)
norm = lambda s: re.sub(r'\W+', ' ', s.lower()).strip()
for i, r in enumerate(rows):
    before = prev.get(r['job'], ''); prev[r['job']] = r['label']
    if r['split'] != 'unseen' or r['type'] in ('file', 'video'):
        continue
    k = (norm(r['label'].lower().replace(r['employer'], 'co')), tuple(map(str, r['options']))[:80])
    seen[k] = seen.get(k, 0) + 1
    if seen[k] == 1:
        pool[r['system'], r['employer']].append((i, k, before))
rng = random.Random(1230)
[rng.shuffle(v) for v in pool.values()]
picked = []
while len(picked) < 420 and any(pool.values()):   # one question per employer per turn, so no employer dominates
    for v in pool.values():
        if v and len(picked) < 420: picked.append(v.pop())
rng.shuffle(picked)
out = [{'id': i, 'employer': rows[i]['employer'], 'job': rows[i]['title'], 'job_location': where.get((rows[i]['system'], rows[i]['job']), ''), 'section': rows[i]['section'][:200],
        'question_before': b[:200], 'question': rows[i]['label'], 'help': (rows[i].get('help') or '')[:700], 'type': rows[i]['type'], 'required': rows[i]['required'], 'options': rows[i]['options'][:70]} for i, k, b in picked]
d = LAB / 'gold'; d.mkdir(exist_ok=True)
for n in range(3): (d / f'part-{n+1}.json').write_text(json.dumps(out[n::3], ensure_ascii=False, indent=0))
(d / 'weights.json').write_text(json.dumps({i: seen[k] for i, k, b in picked}))
print(len(out), 'questions', len({(rows[x['id']]['system'], x['employer']) for x in out}), 'employers', collections.Counter(rows[x['id']]['system'] for x in out))
