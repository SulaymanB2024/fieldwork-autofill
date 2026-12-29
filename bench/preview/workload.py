"""Fixed offline panel workload. Independent expected values and native event checks."""
from html import escape
import hashlib
import math
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE='0.3.2'
ARMS=('base','startup','inventory','both')
# Williams design. Every arm appears once per period and every directional
# pair of different arms is consecutive once in each cycle.
ORDERS=((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))
REPEATS=8
PROFILE=dict(firstName='Robin',lastName='Sample',email='robin@example.invalid')
CONTACTS=(('First name','text','firstName'),('Last name','text','lastName'),('Email','email','email'))
SCENARIOS={
    # goal, existing contact count, manual required prompts, surrounding context
    'short':('fill',0,1,'single'),
    'familiar':('fill',2,5,'single'),
    'medium':('fill',0,15,'single'),
    'long':('fill',0,45,'single'),
    'headings':('fill',0,45,'headings'),
    'protected':('fill',0,5,'protected'),
    'answered':('review',3,8,'single'),
    'locked':('review',0,6,'password'),
}
CLOCK=('Panel navigation time origin to completed preview after busy. '
       'Click to panel result for fill tasks. Total is the sum of both, excluding the human decision.')
digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()


def require(value,message):
    if not value:
        raise ValueError(message)


def schedule(repeats):
    require(1<=repeats<=REPEATS,'Invalid repeat count')
    names=list(SCENARIOS)
    for i in range(repeats):
        for j in range(len(names)):
            name=names[(j+3*i)%len(names)]
            order=ORDERS[(i+names.index(name))%len(ORDERS)]
            yield i,name,[ARMS[k] for k in order]


def case(name):
    goal,existing,extra,layout=SCENARIOS[name]
    plan=[]
    chunks=['<!doctype html><meta charset=utf-8><title>Local application</title><form>']
    if layout=='password':
        chunks.append('<input type=password id=locked autocomplete=off>')
    def field(label,kind='text',value='',desired=''):
        key='f'+str(len(plan))
        chunks.append(f'<div><label for="{key}">{escape(label)}</label>'
                      f'<input type="{kind}" required id="{key}" value="{escape(value,quote=True)}"></div>')
        plan.append(dict(id=key,label=label,before=value,after=desired or value,
                         status='preserved' if value else 'ready' if desired else 'review'))
    for i,(label,kind,prop) in enumerate(CONTACTS):
        value=('Pat','Entered','kept@example.invalid')[i] if i<existing else ''
        field(label,kind,value,'' if value or layout=='password' else PROFILE[prop])
    if layout=='protected':
        chunks.append('<section><h3>Emergency contact</h3>')
        field('First name')
        field('Email','email')
        chunks.append('</section>')
    for i in range(extra):
        if layout=='headings' and i%5==0:
            chunks.append('<h3>'+('Reference' if i%10==0 else 'Additional questions')+'</h3>')
        if layout=='headings' and i%10==0:
            field('Email','email')
        else:
            field(f'Project detail {i}')
    chunks.append('</form>')
    return ''.join(chunks),plan


def expectation(name):
    _,fields=case(name)
    return dict(
        preview=sorted([[x['label'],x['status']] for x in fields]),
        before={x['id']:x['before'] for x in fields},
        after={x['id']:x['after'] for x in fields},
        filled=[x['id'] for x in fields if x['status']=='ready'],
    )


def accepted(name,r):
    if r.get('error'):
        return False
    goal=SCENARIOS[name][0]
    e=expectation(name)
    def duration(value):
        return type(value) in (int,float) and 0<=value<=45000
    def intact(snap,expected):
        return (snap['offline'] is True and snap['values']==expected and snap['submits']==0 and
                snap['otherActions']==0 and not snap['password'])
    a=r['initial']
    b=r['final']
    if (not intact(a,e['before']) or not intact(b,e['after']) or a['focus'] or a['inputs'] or a['changes'] or
            not r['samePage'] or not r['busy'] or not duration(r['previewMs']) or
            sorted(r['cards'])!=e['preview'] or sorted(r['engine'])!=e['preview'] or r['warning'] or
            type(r['premature']) is not bool):
        return False
    if goal=='review':
        return (r['button']=='scan' and r['firstFillMs'] is None and r['clicks']==0 and
                r['actionMs'] is None and b==a and not e['filled'])
    return (r['button']=='fill' and r['clicks']==1 and r['cleanReceipt'] is True and
            r['filledCount']==len(e['filled']) and duration(r['actionMs']) and
            duration(r['firstFillMs']) and r['firstFillMs']<=r['previewMs'] and
            sorted(b['inputs'])==sorted(e['filled']) and
            set(b['focus']+b['changes'])<=set(e['filled']))


def distribution(numbers):
    if not numbers:
        return None
    seq=sorted(numbers)
    return dict(n=len(seq),median=round(median(seq),3),p95=round(seq[math.ceil(.95*len(seq))-1],3),
                total=round(sum(seq),3))


def paired(rows):
    common=[group for group in rows if all(s['passed'] for s in group['attempts'])]
    result=dict(scheduled=len(rows),matched=len(common),byArm={},pairedChangeMs={})
    arm_rows={a:[next(s for s in g['attempts'] if s['arm']==a) for g in common] for a in ARMS}
    for a in ARMS:
        all_rows=[s for group in rows for s in group['attempts'] if s['arm']==a]
        result['byArm'][a]=dict(
            passed=sum(r['passed'] for r in all_rows),
            prematureScan=sum(bool(r.get('premature')) for r in all_rows),
            observed=sum('premature' in r for r in all_rows),
            previewMs=distribution([s['previewMs'] for s in arm_rows[a]]),
            firstFillMs=distribution([s['firstFillMs'] for s in arm_rows[a] if s['firstFillMs'] is not None]),
            actionMs=distribution([s['actionMs'] for s in arm_rows[a] if s['actionMs'] is not None]),
            combinedFillMs=distribution([s['previewMs']+s['actionMs'] for s in arm_rows[a] if s['actionMs'] is not None]))
    for a in ARMS[1:]:
        deltas={}
        for metric in ('previewMs','actionMs','combinedFillMs'):
            def duration(r):
                if metric=='combinedFillMs':
                    return r['previewMs']+r['actionMs'] if r['actionMs'] is not None else None
                return r[metric]
            d=[duration(y)-duration(x) for x,y in zip(arm_rows['base'],arm_rows[a],strict=True) if duration(x) is not None]
            deltas[metric]=dict(change=distribution(d),faster=sum(t<0 for t in d),
                                slower=sum(t>0 for t in d),tied=d.count(0))
        result['pairedChangeMs'][a]=deltas
    return result


def summarize(data):
    require(data['clock']==CLOCK and data['offline'] is True,'Clock or mode')
    schedule_items=list(schedule(data['repeats']))
    groups=data['groups']
    require(len(groups)==len(schedule_items),'Missing scheduled task')
    for (repeat,name,order),group in zip(schedule_items,groups,strict=True):
        require((group['repeat'],group['case'],group['order'])==(repeat,name,order),'Schedule changed')
        require([s['arm'] for s in group['attempts']]==order,'Arm identity')
        for attempt in group['attempts']:
            require(accepted(name,attempt) is attempt['passed'],'Incorrect grading')
    return dict(all=paired(groups),byTask={name:paired([g for g in groups if g['case']==name]) for name in SCENARIOS})
