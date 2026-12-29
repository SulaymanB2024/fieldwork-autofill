"""Study public pre-scale 0.2.1 question labels. No inferred personal answers."""
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
import json, re, unicodedata

R=Path(__file__).resolve().parents[2]
forms=json.loads((R/'results/coverage/forms.json').read_text())
prior=json.loads((R/'results/fresh/study.json').read_text())
pages={f['page_id'] for f in forms}
records={x['page_id']:x for x in prior['rows'] if x["page_id"] in pages}
assert len(forms)==len(records)==len({f['employer'].lower() for f in forms})==127
def canonical(label):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',label).lower().replace('*','').replace('✱','')).strip()
residual=[]
known=[]
for i,f in enumerate(forms):
    p=f["page_id"]
    for k in f['residual']:
        residual.append(dict(k,employer=i,platform=f['site'],norm=canonical(k['label'])))
    for k in records[p]['knownByField']:
        kind,label=k["uid"].split('|',1)
        label=re.sub(r'#\d+$','',label)
        if k['combo']: kind='combo'
        known.append(dict(label=label,employer=i,platform=f['site'],norm=canonical(label),
                          kind=kind,required=k['required'],topic=k['key'],correct=k['status']=='correct'))
assert len(residual)==605 and len(known)==1011
reviews=[x for x in residual if x['source']=='review']
required=[x for x in known if x['required']]
assert len(required)==697
def patterns(rows,keys):
    result=defaultdict(list)
    for x in rows: result[tuple(x[k] for k in keys)].append(x)
    return result
def recurrence(rows,keys,minimum=2):
    groups=patterns(rows,keys)
    frequent={k:group for k,group in groups.items() if len({x['employer'] for x in group})>=minimum}
    repeated=[x for g in frequent.values() for x in g]
    return dict(rows=len(rows), forms=len(set(x['employer'] for x in rows)),
        patterns=len(groups),recurring_patterns=len(frequent),
        recurring_rows=len(repeated),recurring_forms=len(set(x['employer'] for x in repeated)),
        recurring_topics=dict(Counter(x['topic'] for x in repeated)))
def exposure(K,n,N=127):
    # Random order of distinct historical employers. Count at most one
    # confirmation per employer in a topic. Repeated controls never double-vote.
    px={x:comb(K,x)*comb(N-K,n-x)/comb(N,n)
        for x in range(max(0,n-(N-K)),min(K,n)+1)}
    return dict(mean=round(n*K/N,3),
                p3=round(sum(p for x,p in px.items() if x>=3),4),
                after_two=round(sum(max(x-2,0)*p for x,p in px.items()),3))
def study():
    summary={}
    for name,rows in [('known',known),('required_known',required),('required_review',reviews),('residual',residual)]:
        summary[name]={' '.join(keys)+str(m):recurrence(rows,keys,m)
            for keys in [('norm',),('norm','kind'),('norm','kind','platform')] for m in (2,3)}
    summary['repeated']=sorted([
        dict(label=values[0]['label'],employers=len({x['employer'] for x in values}),rows=len(values),
             kinds=dict(Counter(x['kind'] for x in values)),topic=values[0]['topic'])
        for key,values in patterns(residual,('norm',)).items() if len({x['employer'] for x in values})>1],
        key=lambda x:-x['employers'])
    summary['by_topic']={}
    groupings={'work_permission':[x for x in reviews if x['panel']=='work_permission'],
        'location_or_timing':[x for x in reviews if x['panel']=='logistics'],
        'objective':[x for x in reviews if x['panel']=='objective'],
        'plain_start':[x for x in reviews if x['experiment']=='plain_start'],
        'plain_source':[x for x in reviews if x['experiment']=='plain_source'],
        'study_experiment':[x for x in reviews if (x['experiment'] or '').startswith('study')],
        'linkedin':[x for x in known if x['topic']=='linkedin'],
        'portfolio':[x for x in known if x['topic']=='portfolio']}
    for topic in ['authorization','sponsorship','discovery_source','work_location','start_date','family_employment','education_eligibility','skills']:
        groupings[topic]=[x for x in reviews if x['topic']==topic]
    for label,rows in groupings.items():
        count=len({x['employer'] for x in rows})
        summary['by_topic'][label]=dict(n=count,controls=len(rows),kinds=dict(Counter(x['kind'] for x in rows)),
            exact=recurrence(rows,('norm',),3), random_order={n:exposure(count,n) for n in (8,20,50,100)})
    return summary

if __name__=='__main__':
    d=study();Path("history.json").write_text(json.dumps(d,indent=2))
    for k,rows in list(d.items())[:4]:
        print(k)
        for pattern,counts in rows.items():
            print(pattern,{x:y for x,y in counts.items() if x!='recurring_topics'})
    print(d['repeated'])
    for name,group in d['by_topic'].items():
        print(name,group['controls'],group['n'],group['random_order'][8],group['random_order'][20])
