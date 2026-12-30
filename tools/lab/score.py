"""Score a saved replay against the blind labels. python tools/lab/score.py TAG [TAG..]  Prints totals, never an unseen question."""
import collections, json, re, sys
from replay import LAB
norm = lambda s: re.sub(r'[^\w+]+', ' ', str(s).lower().replace("'", '').replace('’', '')).strip()
R = [json.loads(l) for l in (LAB / 'sample/questions.jsonl').read_text().splitlines()]
GOLD = {x['id']: x for n in (1, 2, 3) for x in json.loads((LAB / f'gold/label-{n}.json').read_text())}
WEIGHT = {int(k): v for k, v in json.loads((LAB / 'gold/weights.json').read_text()).items()}


def right(said, gold, r):
    """The same entry, allowing for the case, punctuation and extra detail of free text."""
    got = norm(said)
    # Since December 30, 2026 the source is always Internships.com, or "Other"/a job board when the menu lacks it.
    if re.search(r'\b(hear|heard|learn|find out|found out)\b.{0,30}\b(about|of)\b', r['label'].lower()) and re.match(r'internships com$|other\b|(online |external |third party )?job ?(board|site|portal)', got): return True
    for a in gold['accept']:
        parts = [norm(x) for x in str(a).split(' + ')]
        if got == norm(a) or sorted(norm(x) for x in str(said).split(' | ')) == sorted(parts): return True
        if not r['options'] and got and (got in norm(a) or norm(a) in got) and min(len(got), len(norm(a))) > 2: return True
        if re.sub(r'\D', '', str(said)) and len(re.sub(r'\D', '', str(said))) > 9 and re.sub(r'\D', '', str(said))[-10:] == re.sub(r'\D', '', str(a))[-10:]: return True
    return False


def score(decisions, only=None):
    t = collections.Counter(); wrong = []; by = collections.defaultdict(collections.Counter)
    for i, g in GOLD.items():
        r, d = R[i], decisions[i]
        if only and not only(r): continue
        said = d['v'] if d['s'] == 'ready' else ''
        if d['s'] == 'ready' and d['v'] == 'true': said = d['v']
        v = g['verdict']
        if v == 'answer': k = 'missed' if not said else 'right' if right(said, g, r) else 'wrong'
        elif v == 'blank': k = 'left' if not said else 'right' if right(said, g, r) else 'wrong'
        else: k = 'left' if not said else 'overreach'
        t[k] += 1; t['w_' + k] += WEIGHT[i]; by[r['system']][k] += 1
        if k in ('wrong', 'overreach'): wrong.append(i)
    n = t['right'] + t['wrong'] + t['missed']; w = t['w_right'] + t['w_wrong'] + t['w_missed']
    return {'questions': sum(t[k] for k in ('right', 'wrong', 'missed', 'left', 'overreach')), 'answerable': n, 'right': t['right'], 'missed': t['missed'], 'wrong': t['wrong'], 'overreach': t['overreach'],
            'coverage': round(100 * t['right'] / n, 1), 'coverage_weighted': round(100 * t['w_right'] / w, 1), 'precision': round(100 * t['right'] / max(1, t['right'] + t['wrong'] + t['overreach']), 1), 'by': {k: dict(v) for k, v in by.items()}, 'wrong_ids': wrong}


def load(tag): return {x['row']: x for x in map(json.loads, (LAB / f'replay/unseen-{tag}.jsonl').read_text().splitlines())}


if __name__ == '__main__':
    for tag in sys.argv[1:]:
        s = score(load(tag)); print(tag, json.dumps({k: v for k, v in s.items() if k not in ('by', 'wrong_ids')}))
