"""Reduce identical blank controls to anonymous review tasks before either trial."""
import argparse
from collections import defaultdict
from pathlib import Path
import re

from precheck import (REVIEW, CLOSED, ROOT, registered, resolved, require, answers, read, write,
                      adjudicated, correct, cold)

OUTCOMES=['review','essay','file']
SAFE_OPTION=re.compile(
    r'(?:yes|no|true|false|other|select(?: an option| one)?|[0-9 ./\-]+|'
    r'(?:undergraduate|graduate|masters?|bachelors?|doctoral|associate|student|phd|degree|science|arts?|college|'
    r'diploma|high school|university|enrolled|current|completed|in progress|or|of|in|and|not|none|to|above|gpa|'
    r'[. /\-0-9])+)',re.I)
LINKS=re.compile(r'(?i)(?:https?://|www\.)\S+|\S+@\S+|\b\S+\.(?:com|org|io|co|edu|ai|net)\b')


def matches(f):
    valid=[]
    if f['value'] or f.get('selected'):
        for name,value in answers.VALUES.items():
            if name in ('academicYes','academicNo'):
                continue
            if correct(dict(f,key=name,expected=value),f,dict(cityEvents=[],education=[])):
                valid.append(name)
    return sorted(valid)


def tasks(rows):
    # Outside reviewers need prompt text, never posting IDs, destinations, candidate
    # answers, or employee menus. Use only the identity of a standard ATS field.
    employers={r['employer'].strip() for r in rows if r.get('employer','').strip()}
    names=re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,sorted(employers,key=lambda s:(-len(s),s))))+r')(?!\w)',re.I)
    def scrub(label):
        plain=LINKS.sub('[link]',label)
        return names.sub('[employer]',plain) if employers else plain
    items={}
    groups=defaultdict(list)
    for r in rows:
        if r['status']!='application':
            continue
        for f in r['fields']:
            saved=bool(f['value'] or f.get('selected'))
            candidates=matches(f) if saved and f['required'] else []
            standard=answers.GH if r['site']=='Greenhouse' else answers.STRUCTURED if r['site']=='Ashby' else {}
            item=dict(label=scrub(f['label']),qualifier=scrub(f.get('subLabel','')),
                      kind=f['type'],required=f['required'],menu=f['combo'],options=f.get('options'),
                      preset=saved,matchingFacts=candidates,fileKind=f.get('fileKind'),
                      standard=f['id'] if f['id'] in standard else None,
                      sample=[x for x in f.get('choices',[]) if SAFE_OPTION.fullmatch(x)])
            key=cold.gold(item)[:16]
            require(items.setdefault(key,item)==item,'Prompt identity collision')
            groups[key].append((r['page_id'],f['uid']))
    return dict(sorted(items.items())),groups


def materialize(rows,decisions):
    items,groups=tasks(rows)
    require(items and set(decisions)==set(items),'Every unique prompt needs an explicit decision')
    reviewed={r['page_id']:{} for r in rows if r['status']=='application'}
    defaults={p:{} for p in reviewed}
    for code,item in items.items():
        choice=decisions[code]
        require(isinstance(choice,str),'Expected a field key')
        if item['preset']:
            valid=['preserve']+['preserve/'+fact for fact in item['matchingFacts']]
            require(choice in valid,'Prefill must be preserved, and matching facts must be verified')
            fact=choice.partition('/')[2] or 'review'
            choice='preserve'
        else:
            require(choice in OUTCOMES or choice in answers.VALUES,'Unknown rubric decision')
            require((choice=='file')==(item['kind']=='file'),'Unexpected file classification')
        for pid,uid in groups[code]:
            reviewed[pid][uid]=choice
            if item['required'] and item['preset']:
                defaults[pid][uid]=fact
    review=dict(answers=reviewed,requiredDefaults=defaults,decisions=decisions)
    adjudicated(rows,review)
    return review


def run(args):
    registered()
    require(not CLOSED.exists(),'Sealed observations are immutable')
    require(not args.path.resolve().is_relative_to(ROOT),'Use an independent review folder')
    rows=resolved()
    if args.action=='export':
        items,_=tasks(rows)
        write(args.path,dict(facts=sorted(answers.VALUES),outcomes=OUTCOMES,items=items))
        print(len(items),'distinct prompts')
    else:
        data=materialize(rows,read(args.path))
        write(REVIEW,data)
        print(len(data['answers']),'reviewed blank applications')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['export','import'])
    p.add_argument('path',type=Path)
    run(p.parse_args())
