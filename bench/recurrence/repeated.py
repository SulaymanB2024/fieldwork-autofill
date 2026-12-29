"""A deliberately simple exact-label learner and repeated-option exposure."""
from history import *
import json
from pathlib import Path

def memorizer(keys,training):
    # Supply every supported assignment at all OTHER employers even if no
    # student would actually label all of them. Never use the test employer.
    groups=patterns(training,keys)
    counts=Counter()
    examples=[]
    for known_expected,test in [(True,required),(False,residual)]:
        for item in test:
            signature=tuple(item[k] for k in keys)
            train=[x for x in groups.get(signature,[]) if x['employer']!=item['employer']]
            if len({x["employer"] for x in train})<2 or len({x["topic"] for x in train})!=1:continue
            pred=train[0]["topic"]
            if known_expected and pred==item['topic']:counts["right"]+=1
            else:
                counts["wrong_known" if known_expected else "unsupported"]+=1
                examples.append([item["norm"],item["topic"],pred,item["kind"]])
    return dict(counts=counts,examples=examples)

def selectors(keys):
    rows=[(e,f) for e,r in enumerate(records.values()) for f in r['knownByField'] if f['key'] in keys and (f['combo'] or f['uid'].split('|',1)[0] in {'select-one','toggle','radio'})]
    def describe(subset):
        employers=len({e for e,f in subset})
        return dict(controls=len(subset),employers=employers,outcomes=Counter(f['status'] for e,f in subset),
          observed_miss_employers=len(set(e for e,f in subset if f['status'] not in {'correct','unobserved'})),
          visits20=exposure(employers,20))
    return dict(all=describe(rows),required=describe([(e,f) for e,f in rows if f['required']]))

def after_two(K,n,N=127):
    return sum(max(x-2,0)*comb(K,x)*comb(N-K,n-x)/comb(N,n)
               for x in range(max(0,n-(N-K)),min(K,n)+1))

def stats():
    return {'teach_all_known':{'|'.join(keys):memorizer(keys,known) for keys in [
        ('norm',),('norm','kind'),('norm','kind','platform')]},
        'selectors':{k:selectors({k}) for k in ['school','major','degreeLevel']},
        'education':selectors({'school','major','degreeLevel'}),
        'challenge':dict(**{str(n):sum(after_two(len({x['employer'] for x in group}),n) for group in patterns(reviews,('norm',)).values()) for n in (8,20,50,100,127)})}

if __name__=='__main__':
    o=stats()
    print(json.dumps(o,indent=2))
    Path('repeated.json').write_text(json.dumps(o,indent=2))
