"""Independent, masked classifications of blank controls before either extension runs.

The first two passes see the same tasks in independently permuted packets. A
third pass resolves disagreements and checks every proposed credit plus a
fixed subsample of exact agreements. The third packet contains the same masked
prompt attributes and no other votes or predictions. Keep ballots for offline replay.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
PROOF=HERE/'ballots.json'
SLICES=3
POLICY='masked-blank-v1'
RUBRIC=HERE/'rubric.md'


def need(condition,detail):
    if not condition:
        raise ValueError(detail)


def rank(channel,code):
    return hashlib.sha256(f'{POLICY}/{channel}/{code}'.encode()).digest()


def split(items,channel):
    codes=sorted(items,key=lambda k:rank(channel,k))
    return [codes[i::SLICES] for i in range(SLICES)]


def valid(item,value,facts):
    if type(value) is not str:
        return False
    if item['preset']:
        return value=='preserve' or (item['required'] and value.startswith('preserve/') and
                   value[9:] in facts and value[9:] in item['matchingFacts'])
    if item['kind']=='file':
        return value=='file'
    return value in facts or value in {'review','essay'}


def narrow(items,a,b,facts):
    """Blind audit of proposed positive labels and a deterministic 5% of other agreements."""
    need(set(a)==set(b)==set(items),'Missing first pass')
    for c,item in items.items():
        need(valid(item,a[c],facts) and valid(item,b[c],facts),'Invalid prior vote')
    return sorted((c for c in items if a[c]!=b[c] or a[c] in facts or a[c].startswith('preserve/')
                   or int.from_bytes(rank('audit',c),'big')%20==0),key=lambda c:rank('third',c))


def decide(items,facts,a,b,third):
    need(items,'Nothing to review')
    audited=narrow(items,a,b,facts)
    need(set(third)==set(audited),'Incomplete independent audit')
    winners={}
    counts=Counter()
    for c,item in sorted(items.items()):
        x,y=a[c],b[c]
        if c in third:
            need(valid(item,third[c],facts),'Invalid independent vote')
        if x==y:
            winners[c]=x
            if c in third and third[c]!=x:
                counts['auditDisagreed']+=1
        else:
            counts['initialDisagreement']+=1
            winners[c]=third[c]
            if third[c] not in (x,y):
                counts['threeDistinct']+=1
    summary=dict(groups=len(items),audited=len(audited),totalVotes=2*len(items)+len(audited),
                 agreement=sum(a[c]==b[c] for c in items),initialDisagreement=counts['initialDisagreement'],
                 auditDisagreed=counts['auditDisagreed'],threeDistinct=counts['threeDistinct'],
                 groupsByAnswer=dict(sorted(Counter(winners.values()).items())))
    return winners,dict(method=POLICY,summary=summary,first=a,second=b,third=third)


def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'Duplicate decision key')
        out[k]=v
    return out


def votes(text,codes,items,facts):
    """An answer maps to explicit one-based row numbers or a space-separated list of ranges."""
    source=json.loads(text,object_pairs_hook=unique)
    need(type(source) is dict,'Expected answer to row mapping')
    result={}
    for answer,numbers in source.items():
        if isinstance(numbers,str):
            sequence=[]
            for token in numbers.split():
                pair=token.split('-')
                need(len(pair) in (1,2) and all(re.fullmatch(r'[1-9][0-9]*',n) for n in pair),
                     'Use positive integers or increasing ranges')
                lo,hi=int(pair[0]),int(pair[-1])
                need(lo<=hi<=len(codes),'Invalid range')
                sequence.extend(range(lo,hi+1))
        else:
            need(type(numbers) is list,'Supply rows as a list or ranges')
            sequence=numbers
        need(sequence,'Empty decision group')
        for i in sequence:
            need(type(i) is int and 1<=i<=len(codes),'Out of bounds row '+str(i))
            code=codes[i-1]
            need(code not in result,'Repeated row '+str(i))
            need(valid(items[code],answer,facts),'Invalid answer for row '+str(i))
            result[code]=answer
    missing=[i for i,c in enumerate(codes,1) if c not in result]
    need(not missing,'Missing rows '+str(missing[:25]))
    return result


def packet(codes,items):
    return ''.join(str(i)+'\t'+json.dumps({k:v for k,v in items[c].items()
                  if v not in ('',None,False,[])},ensure_ascii=False,separators=(',',':'))+'\n'
                   for i,c in enumerate(codes,1))


def provide(path,content):
    if path.exists():
        need(path.read_text()==content,'Packet already exists with different content')
    else:
        with path.open('x') as f:
            f.write(content)


def sheets(folder,codebook,items,facts,create=False):
    result={}
    for tag,codes in codebook:
        path=folder/(tag+'.tsv')
        content=packet(codes,items)
        if create:
            provide(path,content)
            print(tag,len(codes),'groups')
        elif codes:
            need(path.read_text()==content,'Masked packet changed')
            result.update(votes((folder/(tag+'-votes.json')).read_text(),codes,items,facts))
    return result


def verify(items,facts,proof,decisions):
    resolved,replay=decide(items,facts,proof['first'],proof['second'],proof['third'])
    need(replay==proof and resolved==decisions,'Frozen classifications do not replay')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['assign','audit','finalize','verify'])
    parser.add_argument('folder',type=Path,nargs='?')
    args=parser.parse_args()
    from precheck import ROOT,CLOSED,REVIEW,read,write,registered,resolved,answers
    from adjudicate import tasks,materialize
    registered()
    rows=resolved()
    items,_=tasks(rows)
    facts=set(answers.VALUES)
    if args.action=='verify':
        verify(items,facts,read(PROOF),read(REVIEW)['decisions'])
        print(read(PROOF)['summary'])
        return
    need(not CLOSED.exists(),'Already sealed')
    folder=args.folder
    need(folder and not folder.resolve().is_relative_to(ROOT),'Use a directory outside this checkout')
    folder.mkdir(parents=True,exist_ok=True)
    if args.action=='assign':
        provide(folder/'instructions.md',RUBRIC.read_text()+'\nAvailable facts\n\n'+' '.join(sorted(facts))+'\n')
    passes=[]
    for name in ('a','b'):
        groups=[(name+str(i),codes) for i,codes in enumerate(split(items,name),1)]
        passes.append(sheets(folder,groups,items,facts,args.action=='assign'))
    if args.action=='assign':
        return
    a,b=passes
    audit=narrow(items,a,b,facts)
    t=sheets(folder,[('c',audit)],items,facts,args.action=='audit')
    if args.action=='audit':
        return
    choices,proof=decide(items,facts,a,b,t)
    review=materialize(rows,choices)
    verify(items,facts,proof,choices)
    write(PROOF,proof)
    write(REVIEW,review)
    print(proof['summary'])


if __name__=='__main__':
    main()
