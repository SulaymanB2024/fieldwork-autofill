"""Retrospective routing exercise only. Labels are frozen earlier coverage tags.
The reviewed forms determined those tags. This cannot estimate answer accuracy.
"""
import json,re,math
from collections import Counter
from pathlib import Path
from history import residual,known,forms,patterns

slots={'plain_start','plain_source'}
fields=residual+known
protected=re.compile(r'\b(?:referr\w*|reference\w*|consent|salary|sponsor\w*|visa\w*|agreement|eligib\w*|birth|veteran|legal|certify|if|or|and|not|relative|family|background|permission|ideal|target|employer|company|during|after|month|commit|registration|declaration|date of|physical|location|when would|conditional|authori\w*|earlier|previous|full time|offer\w*|assum\w*)\b')
allow=set('how where did you find us from when can could your the be to would for it this a an what is provide please are on date earliest available availability practical potential internship internship start role work new hear learn about opportunity job position'.split())
def prep(x):
    s=re.sub(r'[^a-z0-9]+',' ',x['norm']).strip()
    words=s.split(' ')
    meaningful=[w for w in words if w not in 'is the a an your you please for what be would can could are to'.split()]
    tri={s[i:i+3] for i in range(max(0,len(s)-2))}
    gate=(x["kind"] in {"text","textarea"} and not x.get('flags') and len(words)<=15 and
          not protected.search(s) and all(w in allow for w in words))
    gold=x.get('experiment') if x.get('experiment') in slots else None
    return dict(x,s=s,tri=tri,words=set(meaningful),gate=gate,gold=gold)
def sim(x,y):
    def cos(a,b):return len(a&b)/math.sqrt(len(a)*len(b)) if a and b else 0
    return .6*cos(x['words'],y['words'])+.4*cos(x['tri'],y['tri'])

def fixed(x):
    s=x["s"]
    if re.fullmatch(r'(?:how|where) did you (?:find|(?:hear|learn) about) (?:us|this .+)',s):return 'plain_source'
    if re.fullmatch(r'when .* start(?: .*?)?|.*earliest .*start date|.*earliest date .*start',s):return 'plain_start'
def retrieval(x,train):
    support=[]
    for key in sorted(slots):
        votes={}
        for y in train:
            if y['gold']!=key:continue
            person=y['employer']
            votes[person]=max(votes.get(person,0),sim(x,y))
        highest=sorted(votes.values(),reverse=True)
        if len(highest)>=2:support.append((sum(highest[:2])/2,highest[1],highest[0],key))
    if not support:return (0,0,0,0,None)
    support.sort(reverse=True)
    avg,min_score,top,key=support[0]
    margin=avg-max([r[2] for r in support[1:]]+[0])
    return avg,min_score,margin,top,key
def compare():
    rows=[prep(x) for x in fields]
    teach=[x for x in rows if x['gold']]
    assert len(teach)==16
    for x in rows:
        peers=[y for y in teach if y["employer"]!=x["employer"]]
        assert all(y["employer"]!=x["employer"] for y in peers)
        s,lo,m,top,key=retrieval(x,peers)
        x['votes']=(s,lo,m,top,key)
        exact=[y for y in peers if y['norm']==x['norm']]
        x["exact"]=exact[0]['gold'] if len({y['employer'] for y in exact})>=2 else None
    def report(fn):
        outcomes=[]
        for x in rows:
            p=fn(x)
            if p:outcomes.append((x["label"],bool(x['gold'] and p==x['gold']),p,x["employer"]))
        return dict(prompts=len(outcomes),matched=sum(r[1] for r in outcomes),
            employers=len({r[3] for r in outcomes if r[1]}),extra=[r[:3] for r in outcomes if not r[1]])
    result={"n":len(rows),"positive":len(teach),"positiveEmployers":len({x['employer'] for x in teach}),
        "gate":report(lambda x:x['gate'] and x['gold'] or ('candidate' if x['gate'] else None)),
        "exact":report(lambda x:x['exact']),"fixed":report(lambda x:fixed(x) if x['gate'] else None)}
    for gate in [True,False]:
        for min_avg in (.25,.4,.5,.57,.65,.8):
            def predict(x):
                if x['kind'] not in {'textarea','text'}:return
                if gate and not x['gate']:return
                s,lo,m,top,key=x['votes']
                return key if s>=min_avg and m>=.15 and lo>=max(0,min_avg-.14) else None
            result[f"{'guarded' if gate else 'loose'}_{min_avg}"]=report(predict)
    return result

if __name__=='__main__':
    data=compare()
    print(json.dumps(data,indent=2)[:5500])
    Path("leaveout.json").write_text(json.dumps(data,indent=2))
