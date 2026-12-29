"""Fresh public application estimates with a separate known-employer check.

Grade each trial twice. Inaccessible jobs stay in the draw. The trial protocol
has no learned memory from prior jobs and never sends the synthetic attachment.
"""
import argparse
from collections import Counter
from precheck import MARKETS,OLD,CLOSED,OUT,REGISTRATION,registered,read,require,seal,digest
from pairs import audit_order,start,filename
import contrast
import crosscheck
import study
from grade import grade
import identity_check

DEST=OUT/'cold.json'


def identity(row):
    return study.exposure(row,row)|dict(
        split='returning' if row['market']=='returning' else 'test',market=row['market'])


def scored(blank,questions,version,approved):
    result=identity(blank)
    if questions is None:
        require(blank['status']!='application','Lost an eligible opening')
        return result|dict(status='inaccessible',blocker='inaccessible')
    path=filename(blank,version)
    raw=read(path)
    require('audit' in raw or not raw.get('started'),'Missing audit on start')
    raw.setdefault('audit',{})
    score=grade(raw,questions)
    full=result|score|study.further_work(questions,score,raw)
    totals,errors,notes=crosscheck.inspect_trial(raw,questions,full)
    require(not errors,'Disagreement with independent rubric '+str(errors[:4]))
    check=identity_check.assess(blank,questions,raw,score,approvals=approved)
    return full|dict(sha256=digest(path),crosscheck=dict(counts=dict(totals),notes=notes),strict=check)


def summarize(rows):
    by_site={site:study.aggregate(group) for site,group in study.by_site(rows)}
    totals=Counter()
    notes=Counter()
    for r in rows:
        if 'crosscheck' in r:
            totals.update(r['crosscheck']['counts'])
            notes.update(e['check'] for e in r['crosscheck']['notes'])
    output=study.aggregate(rows)
    for key,n in output['totals'].items():
        require(sum(g['totals'].get(key,0) for g in by_site.values())==n,'Site mismatch '+key)
        require(totals[key]==n,'Second grader disagreement '+key)
    strict=identity_check.summarize(r['strict'] for r in rows if 'strict' in r)
    require(strict['totals']['baseCorrect']==totals['correct'] and
            strict['totals']['baseEndToEnd']==totals['endToEnd'],'Identity audit changed a denominator')
    return output|dict(bySite=by_site,independentTotals=dict(totals),warnings=dict(notes),strict=strict)


def compare(pairs,with_intervals=True):
    out=contrast.summarize(pairs)
    by_site={site:contrast.summarize(batch) for site,batch in study.by_site(pairs)}
    # Do not suggest precision for an empty/singleton experiment. Publish exact counts throughout.
    bounds=contrast.intervals(pairs) if with_intervals and out['accessible']>=20 else None
    return out|dict(bySite=by_site,changeCi95PP={k:v if v[0]!=v[1] else None for k,v in bounds.items()}
                    if bounds else None)


def market(rows,questions,versions,lock=None):
    approvals=(lock or {}).get('approvedDefaults',{})
    data={v:[scored(r,questions.get(r['page_id']),v,approvals.get(r['page_id'])) for r in rows] for v in versions}
    summaries={k:summarize(batch) for k,batch in data.items()}
    pairs=list(contrast.pairs(*(data[v] for v in versions)))
    joined=compare(pairs)
    require(joined['draw']==len(rows)==len({r['employer_id'] for r in rows}),'Employer count')
    a,b=(summaries[v] for v in versions)
    for k,s in joined['metrics'].items():
        require(s['both']+s['lost']==a['totals'][k] and s['both']+s['gained']==b['totals'][k],
                'Outcome mismatch '+k)
    require(joined['gained']-joined['lost']==b['totals']['correct']-a['totals']['correct'],'Field delta')
    first={site:dict(Counter(lock['coldOrder'][r['page_id']][0] for r in batch if r['page_id'] in questions))
           for site,batch in study.by_site(rows)} if lock else {}
    return dict(versions=summaries,comparison=joined,firstBySite=first,rows=data,pairs=pairs)


def cold_result():
    plan=registered()
    blank,questions=seal(True)
    audit_order(plan,blank,questions,'cold',*start())
    versions=OLD,plan['candidate']
    lock=read(CLOSED)
    markets={k:market([r for r in blank if r['market']==k],questions,versions,lock) for k in MARKETS}
    require(sum(v['comparison']['accessible'] for v in markets.values())==len(questions),'Population drift')
    return dict(baseline=OLD,candidate=versions[1],archives=plan['archives'],
                plan=digest(REGISTRATION),inventory=digest(CLOSED),markets=markets,
                method=dict(selection=plan['method'],outcome='All known facts correct at both reads. '
                    'Locally complete requires all mandatory controls, no unresolved errors, no unexpected changes, '
                    'and verified extension retention of any required résumé while offline. '
                    'A browser chooser fallback is counted separately. No server acceptance was tested.',
                    strict='Require a stable control inventory and matching prompt metadata. The audited count '
                    'also requires profile verification of every required prefilled answer.',
                    uncertainty='95% paired percentile intervals by employer within platform for 20 or more accessible employers. '
                    'Omit collapsed intervals, including entirely concordant pairs. '
                    'No adjustment for different job requirements, changes over time, or grading errors.',
                    speed='Worker time excludes preview, review and file. Use same-output panel comparisons for UI speed.'))


def run(verify):
    output=cold_result()
    study.emit(DEST,output,verify)
    for market,r in output['markets'].items():
        print(market,r['comparison']['accessible'],'accessible out of',r['comparison']['draw'])
        for v,d in r['versions'].items():
            t=d['totals']
            print(v,t['correct'],'of',t['known'],'facts;',t['endToEnd'],'locally complete')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    run(parser.parse_args().verify)
