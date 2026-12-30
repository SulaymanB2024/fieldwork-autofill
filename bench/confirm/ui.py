"""Real panel clocks, matched output comparisons and signed student time estimates."""
import argparse
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from statistics import median

from precheck import OLD,HERE,OUT,CLOSED,MARKETS,registered,read,digest,require,seal,ui_sample
from pairs import start,audit_order,filename,metadata
from results import DEST,cold_result
from study import by_site,emit
from bench.time_saved import model
from bench.guard_receipt.guard_receipt import panel_label
import identity_check
from grade import grade

ANALYZER=HERE.parent/'panel_time/analyze.py'
COSTS=HERE.parent/'scale/student_time.py'


def isolated(path,versions):
    """Pass the two locked versions without editing the original study."""
    spec=spec_from_file_location('followup_'+path.stem,path)
    m=module_from_spec(spec)
    spec.loader.exec_module(m)
    require(m.OLD==versions[0] and m.VERSIONS==(m.OLD,m.NEW),'Study module changed')
    m.VERSIONS=versions
    m.NEW=versions[1]
    return m


def validate_clocks(ui,raw):
    elapsed=(ui._utc(raw['finishedUTC'])-ui._utc(raw['startedUTC'])).total_seconds()*1000
    require(elapsed>=0,'Negative trial duration')
    if 'scanMs' in raw:
        require(raw['scanMs']<=raw['scanWithDriverMs']+1,'Preview exceeds enclosing driver interval')
    if 'observedMs' in raw:
        require(raw['observedMs']+2>=raw['clickToResultMs']+1700,'Delayed observation cut short')
    lower=raw.get('scanWithDriverMs',0)+raw.get('observedMs',raw.get('clickToResultMs',0))
    require(lower<=elapsed+3,'Non-overlapping phase times exceed total trial time')
    if raw['status']=='ran':
        require(all(raw[k]['online'] is True and raw[k]['submitEvents']==0 for k in ('earlyReview','afterReview')),
                'Incomplete online review or unexpected submit event')
        require(raw.get('conclusion')==dict(rendered=True,settled=True,cancelled=False,interrupted=False,
                                            submissionBlocked=False,errors=0),'Unverified panel outcome')


def score(ui,t,questions,plan,browsers):
    pid=t['page_id']
    evidence={}
    lock=read(CLOSED)
    for v in ui.VERSIONS:
        path=filename(t,v,'panel')
        raw=ui._json(path.read_bytes())
        ui._check_record(raw,pid,v,metadata(t,questions,v,plan,'panel'))
        validate_clocks(ui,raw)
        if raw.get('browser'):
            browsers.add(raw['browser'])
            require(len(browsers)==1,'Inconsistent panel browser versions')
        obs,verified,flags,writes,initial=ui._score(raw,questions,digest(path))
        obs['preFillStop']=panel_label(raw)
        graded=grade(raw|dict(audit=raw.get('audit',{})),questions)
        obs['strict']=identity_check.assess(t,questions,raw,graded,approvals=lock['approvedDefaults'][pid])
        if obs['measured']:
            for f in raw['before']:
                uid=f['uid']
                initial[uid]+=(f.get('label'),f.get('subLabel'),f.get('fileKind'),f.get('manualAlternative'))
        evidence[v]=(obs,verified,flags,writes,initial)
    return ui._pair(dict(page_id=pid,site=t['site'],order=lock['uiOrder'][pid],
                         split='returning' if t['market']=='returning' else 'test'),evidence)


def clocks(ui,rows,draws=10000):
    def summarize(batch):
        result=ui._summary(batch,draws)
        common=[r for r in batch if r['sameInitial'] and r['sameOutputNoNewErrors']]
        result['sameInputOutputNoNewErrors']=ui._effects(common,ui.CLOCKS,draws)
        strict=[r for r in common if all(v['strict']['totals']['matchedForm'] and
                v['strict']['totals']['correct']==v['correct'] for v in r['versions'].values())]
        result['strictSameOutput']=ui._effects(strict,ui.CLOCKS,draws)
        result['identity']={v:identity_check.summarize(r['versions'][v]['strict'] for r in batch)
                            for v in ui.VERSIONS}
        result['unmatchedStatus']={v:dict(Counter(r['versions'][v]['status'] for r in batch if not r['matched']))
                                   for v in ui.VERSIONS}
        result['preFillStops']={v:dict(Counter(label for r in batch
                                 if (label:=r['versions'][v].get('preFillStop'))))
                                for v in ui.VERSIONS}
        return result
    by={s:summarize(batch) for s,batch in by_site(rows)}
    scan={s:{v:median(r['versions'][v]['scanMs'] for r in batch if r['previewPaired'])
             for v in ui.VERSIONS}
          for s,batch in by_site(rows) if any(r['previewPaired'] for r in batch)}
    return dict(scheduled=summarize(rows),bySite=by,scanMs=scan,pairs=rows)


def costs(time,studies,questions,paired):
    versions=time.VERSIONS
    direct=[]
    missing=[]
    cold=[]
    known={v:{r['page_id']:r for r in studies[v]} for v in versions}
    for r in paired['pairs']:
        pid=r['page_id']
        if not r['matched']:
            missing.append(pid)
            continue
        both=[]
        for v in versions:
            record=time.panel_row(known[v][pid],read(filename(r,v,'panel')),questions[pid])
            require(record['counts']['correct']==r['versions'][v]['correct'],'UI fact mismatch')
            both.append(record)
        direct.append(time.pair(*both))
    # Synthetic scan imputation is deliberately limited to the same source AND board family.
    # If a whole platform lacks comparable measurements, omit the combined cold estimate.
    absent=sorted({r['site'] for r in studies[OLD] if 'totals' in r and r['site'] not in paired['scanMs']})
    if not absent:
        for pid in known[OLD]:
            both=[]
            for v in versions:
                row=known[v][pid]
                raw=read(filename(row,v)) if pid in questions else None
                scan=paired['scanMs'].get(row['site'],{}).get(v)
                both.append(time.cold_row(row,raw,questions.get(pid),scan,v))
            cold.append(time.pair(*both))
    return dict(panelMatched=time.summary(direct) if direct else None,pairedPanelRows=direct,
                excludedFromMatched=missing,missingPreviewPlatforms=absent,
                withFiles=time.rollup(cold) if cold else None,pairedColdRows=cold)


def analyze(verify):
    plan=registered()
    blank,questions=seal(True)
    result=cold_result()
    emit(DEST,result,True)
    last=audit_order(plan,blank,questions,'cold',*start())
    audit_order(plan,blank,questions,'panel',*last)
    versions=OLD,plan['candidate']
    ui=isolated(ANALYZER,versions)
    time=isolated(COSTS,versions)
    panels={}
    students={}
    browsers=set()
    for k in MARKETS:
        rows=[score(ui,r,questions[r['page_id']],plan,browsers) for r in ui_sample(blank) if r['market']==k]
        panels[k]=clocks(ui,rows)
        students[k]=costs(time,result['markets'][k]['rows'],questions,panels[k])
        t=panels[k]['scheduled']
        print(k,t['scheduled'],'scheduled',t['matched']['n'],'matched',
              t['sameInputOutputNoNewErrors']['n'],'same initial and output with no added errors')
    identity=dict(baseline=OLD,candidate=versions[1],archives=plan['archives'],cold=digest(DEST),
                  lock=digest(CLOSED),browsers=sorted(browsers))
    emit(OUT/'timing.json',identity|dict(markets=panels,method=plan['timing']|dict(
        change='Candidate minus baseline, negative is faster',
        primaryTime='Scan plus Fill action, same initial and resulting values, no added errors and at least one correct input.',
        confidence='10000 paired bootstrap draws within platform and first version. Small groups remain descriptive.')),verify)
    emit(OUT/'student-time.json',identity|dict(markets=students,assumptions=model.assumptions(),
         timing=digest(OUT/'timing.json'),method='Positive means time saved. Direct panel is matched runs with no file. '
         'With-files includes every cold trial and adds median panel scan within this population and platform. '
         'Review and correction durations are modeled. These are not measured human savings.'),verify)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    analyze(parser.parse_args().verify)
