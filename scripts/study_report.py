"""Create a sealed, offline student workflow report from verified study outputs."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ASSETS=HERE/'study_assets'
DEST=ROOT/'results/overview'
OLD,FAST,FIX,NEW='0.2.4','0.3.0','0.3.1','0.3.3'
BOARDS=('Ashby','Greenhouse','Lever')
COUNTS=('known correct requiredKnown requiredCorrect locations locationCorrect forms measured started '
        'allKnown requiredFacts endToEnd assumingResume profileOnlyCeiling needsResume productHeldRequired '
        'offered productHanded productHeld fileResponses attempts wholeBeforeFile').split()
WAVE={
 'pooled':('All internship openings','Includes repeat openings. Use the one-per-employer view for a less repetitive sample.'),
 'primary':('One internship per employer','Each employer contributes one application. This includes development employers.'),
 'primary_test':('Original employer holdout','A subset of the first internship per employer. Kept apart in the original study. Later comparisons are revisits.'),
 'repeat':('Additional internships','Additional openings at employers already represented in the first sample.'),
 'internship':('Fresh internships','Only three previously unseen eligible employers remained on these public platforms. Treat this as a case series.'),
 'graduate':('Fresh graduate jobs','One new job per unseen employer in the new graduate index. Keep this market separate from internships.'),
 'returning':('New internships at known employers','Different internships at previously observed employers. Each trial starts with an empty learning history.')
}
WORKFLOWS=('ordinary','ordinaryBrowserChecks','ordinaryBrowser','fast','fastChecks','power','powerChecks')


def need(ok,why):
    if not ok:
        raise ValueError(why)


def signature(data):
    return sha256(data).hexdigest()


def dump(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))


def string_key(k):
    need(isinstance(k,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,64}',k),'Expected a short category')
    return k


class Evidence:
    def __init__(self,root):
        self.root=root
        self.digests={}

    def bytes(self,name):
        p=(self.root/name).resolve()
        need(p.is_relative_to(self.root.resolve()),'Unexpected input path')
        data=p.read_bytes()
        checksum=signature(data)
        need(self.digests.setdefault(name,checksum)==checksum,'Input changed while generating report')
        return data

    def read(self,name):
        return json.loads(self.bytes(name))


def remaining(r):
    """Count controls only when the existing screen is free of alerts."""
    t=Counter(r['totals'])
    if (not t['measured'] or not t['required'] or t['reviewBlocked'] or
            any(x['status']!='blank' for x in r['issues'])):
        need(not t['endToEnd'],'Completion with an unresolved alert')
        return None
    gaps=r['requiredGaps']
    need(len(gaps)==len({g['uid'] for g in gaps}) and all(g['required'] for g in gaps),
         'Duplicate or optional control counted as remaining')
    resumes=sum(g.get('fileKind')=='resume' for g in gaps)
    need(bool(resumes)==bool(t['needsResume']) and
         len(gaps)==t['requiredKnown']-t['requiredCorrect']+resumes+len(r['mandatoryBeyondProfile']),
         'Mandatory workload changed')
    count=len(gaps)-int(bool(resumes==1 and t['productHeldRequired'] and t['postStable']))
    need((count==0)==bool(t['endToEnd']),'Remaining work contradicts local completion')
    return count


def footprint(r,strict):
    """Retain categories, evidence and counts. Omit hostnames, employer names and response text."""
    need(r['site'] in BOARDS and re.fullmatch('[A-Z0-9_-]{3,28}',r['page_id']),'Unexpected opening identity')
    out=dict(id=r['page_id'],board=r['site'],access=string_key(r['preflight']),outcome=string_key(r['status']),
             obstacle=string_key(r['blocker']),reachable='totals' in r)
    if not out['reachable']:
        need(strict is None and r['status']=='inaccessible' and r['preflight']!='application','Lost reachable opening')
        return out
    t=r['totals']
    counts={k:t.get(k,0) for k in COUNTS}
    need(all(type(x) is int and x>=0 for x in counts.values()),'Invalid count')
    c=strict['totals']
    need(out['access']=='application' and t['forms']==1 and t['fileResponses']==0 and
         t['measured']==int(r['status']=='ran') and 0<=t['measured']<=t['started']<=1,
         'Inconsistent observations')
    need(c['baseCorrect']==t.get('correct',0) and c['baseEndToEnd']==t['endToEnd'] and
         c['known']==t.get('known',0) and c['requiredKnown']==t.get('requiredKnown',0) and
         0<=c['correct']<=c['baseCorrect']<=c['known'] and
         0<=c['requiredCorrect']<=t.get('requiredCorrect',0)<=c['requiredKnown'] and
         0<=c['auditedEndToEnd']<=c['stableEndToEnd']<=t['endToEnd']<=t['assumingResume']<=t['measured'],
         'Uncorroborated grade')
    if t['endToEnd']:
        need(t['profileOnlyCeiling'] and t.get('requiredKnown',0)==t.get('requiredCorrect',0) and
             (not t['needsResume'] or t['productHeldRequired'] and t['postStable']),'Incomplete required evidence')
    facts=[dict(key=string_key(f['key']),status=string_key(f['status']),required=bool(f['required']))
           for f in r['knownByField']]
    need(len(facts)==counts['known'] and sum(f['status']=='correct' for f in facts)==counts['correct'] and
         sum(f['required'] for f in facts)==counts['requiredKnown'] and
         sum(f['status']=='correct' and f['required'] for f in facts)==counts['requiredCorrect'],
         'Fact inventory disagrees with grade')
    if t['measured']:
        need(type(r.get('workerMs')) is int and r['workerMs']>=0,'Missing worker clock')
    left=remaining(r)
    checked=bool(c['matchedForm'] and not strict['exclusions'] and c['correct']==counts['correct'] and
                 c.get('requiredDefaults',0)==c.get('auditedDefaults',0))
    need((left==0 and checked)==bool(c['auditedEndToEnd']),'Audited handoff disagrees')
    out.update(counts=counts,facts=facts,openRequired=left,identityOpenRequired=left if checked else None,
        checks={k:c[k] for k in ('correct','requiredCorrect','matchedForm','stableEndToEnd','auditedEndToEnd')},
        reasons={string_key(k):n for k,n in strict['exclusions'].items()},
        topics=dict(Counter(string_key(x['topic']) for x in r['mandatoryBeyondProfile'])),
        issues=dict(Counter(string_key(x['status']) for x in r['issues'])),
        flags=sorted(string_key(k) for k,v in r['flags'].items() if v),
        workerMs=r['workerMs'] if t['measured'] else None,
        attachment=dict(mode=r.get('fileMode'),outcome=r.get('fileResult'),actionMs=r.get('fileMs')))
    return out


def validate_versions(versions):
    """A fixed application and grading population is essential for the comparison."""
    need(OLD in versions,'Baseline missing')
    reference=None
    for v,batch in versions.items():
        current={}
        for r in batch:
            key=r['id']
            need(key not in current,'Repeated opening')
            c=r.get('counts',{})
            current[key]=(r['board'],r['access'],r['reachable'],c.get('known'),c.get('requiredKnown'),
                          c.get('needsResume'),c.get('profileOnlyCeiling'),
                          sorted((f['key'],f['required']) for f in r.get('facts',[])))
        if reference is None:
            reference=current
        need(current==reference,'Population changed across builds')


def summarize(rows,ref):
    active=[r for r in rows if r['reachable']]
    tally=Counter()
    strict=Counter()
    reasons=Counter()
    by_key=Counter()
    obstacles=Counter(r['obstacle'] for r in rows)
    for r in active:
        tally.update(r['counts'])
        strict.update(r['checks'])
        reasons.update(r['reasons'])
        by_key.update(f['key'] for f in r['facts'])
    need(len(rows)==ref['draw'] and len(active)==ref['accessible']==tally['forms'] and
         dict(obstacles)==ref['firstBlocker'] and Counter(r['outcome'] for r in rows)==ref['status'] and
         Counter(r['access'] for r in rows)==ref['preflight'],'Incorrect denominator or obstacle')
    need(all(tally[k]==ref['totals'].get(k,0) for k in COUNTS) and
         by_key==Counter({k:v['n'] for k,v in ref['knownByKey'].items()}),'Summary disagrees with individual grades')
    need(ref['timing']['workerMs']['n']==tally['measured'] and ref['requiredResume']['required']==tally['needsResume'],
         'Inconsistent time or attachment inventory')
    need(set(ref['endToEndPages'])=={r['id'] for r in active if r['counts']['endToEnd']},'Completion mismatch')
    m=ref['mandatoryTopics']
    need(Counter(k for r in active for k in r['topics'])==Counter({k:v['forms'] for k,v in m.items()}),
         'Required topic overlap miscount')
    handoff={}
    for name,k in [('clear','openRequired'),('identityChecked','identityOpenRequired')]:
        values=Counter(str(r[k]) for r in active if r[k] is not None)
        handoff[name]=dict(included=sum(values.values()),exact=dict(values))
    return dict(draw=len(rows),accessible=len(active),employers=ref['employers'],handoff=handoff,
                totals={k:tally[k] for k in COUNTS},strict=dict(strict),withheld=dict(reasons),
                timings={k:ref['timing'][k] for k in ('workerMs','workerAtMostMs','completeRequiredActionsMs')},
                **{k:ref[k] for k in ('status','preflight','issues','flags','firstBlocker','mandatoryTopics',
                                      'knownByKey','requiredResume','rates')})


def model_view(source,site,n,candidate):
    if source is None:
        return None
    workflows=source['workflows'] if site=='all' else source['bySite'].get(site)
    if workflows is None:
        need(n==0,'Missing nonempty site model')
        return None
    adjusted=source['cleanupSensitivity'] if site=='all' else source['bySiteCleanup'][site]
    changes=source['transitions'] if site=='all' else source['bySiteTransitions'][site]
    for step in ('starts','measured'):
        flow=changes[step]
        need(set(flow)<={'00','01','10','11'} and sum(flow.values())==n and
             all(type(x) is int and x>0 for x in flow.values()),'Invalid paired transitions')
    for k in ('fewerCredited','moreCredited'):
        need(0<=changes[k]<=n,'Invalid change in credited facts')
    need(set(changes['cleanup'])=={OLD,candidate},'Wrong cleanup arms')
    def validate(obj):
        table=obj['allEligible']
        need(set(table)==set(WORKFLOWS),'Unexpected student workflow')
        for name in WORKFLOWS:
            need(set(table[name])=={OLD,candidate,'additional'},'Wrong effort arms')
            for row in table[name].values():
                need(row['n']==n==row['negative']+row['positive']+row['neutral'],'Incomplete effort estimate')
        return table
    return dict(base=validate(workflows),adjusted=validate(adjusted),transitions=changes)


def linked_costs(src,candidate):
    path='results/value/handoff-'+candidate+'.json'
    doc=src.read(path)
    need(doc['baseline']==OLD and doc['candidate']==candidate,'Cost report names another build')
    for filename,checksum in doc['inputs'].items():
        if filename not in src.digests:
            src.bytes(filename)
        need(src.digests[filename]==checksum,'Cost input drift')
    return doc['cohorts']


def builds(src,candidate,archives):
    need(set(archives)=={OLD,candidate},'Mislabeled archives')
    for v,digest in archives.items():
        need(signature(src.bytes('versions/'+v+'.zip'))==digest,'Wrong extension digest')


def effect(data):
    if not data or not data['n']:
        return dict(n=0)
    clock=data['machineMs']
    need(data['n']==clock['baselineMs']['n']==clock['candidateMs']['n']==
         sum(clock[k] for k in ('faster','tied','slower')),'Invalid paired timing')
    singleton=data['singletonStrata']
    need(0<=singleton<=data['n'],'Impossible number of singleton timing strata')
    def filtered(t):
        # Fixed singleton strata never vary in the historical bootstrap.
        # Preserve the original reports, suppress misleading intervals here.
        def bounds(values):
            if values and data['n']>=20 and values[0]<values[1]:
                return values
            return None
        return t|dict(ci95={k:bounds(x) for k,x in t.get('ci95',{}).items()})
    return dict(n=data['n'],singletonStrata=singleton,machineMs=filtered(clock),
                scanMs=filtered(data['scanMs']),panelActionMs=filtered(data['panelActionMs']))


def panel_stops(group,unmatched):
    """Only aggregate, registered reasons can reach this export."""
    statuses=group['unmatchedStatus']
    stops=group['preFillStops']
    need(set(statuses)==set(stops)=={OLD,NEW},'Missing stop counts for a build')
    allowed={'ran','error','rate_limit_deferred','http_error','redirect','expired','sign_in',
             'unconfirmed','changed_page','guard_failure','no_fill_action','invalid_run'}
    reason={'missing','unresolved'}
    for stage,labels in [
        ('identity','trusted matches_lock few_pages extra_pages'),
        ('pre_scan','at_seal after_settle same_site_url suffix_changed base_changed'),
        ('pre_fill','same_site_url suffix_changed base_changed few_pages extra_pages same_panel_url before_fill')]:
        reason.update('panel.'+stage+'/'+label for label in labels.split())
    for v in (OLD,NEW):
        a,b=statuses[v],stops[v]
        need(set(a)<=allowed and set(b)<=reason and all(type(n) is int and n>0 for n in (*a.values(),*b.values())),
             'Invalid panel reason or count')
        need(sum(a.values())==unmatched and sum(b.values())==a.get('guard_failure',0)+a.get('changed_page',0),
             'Pre-dispatch counts do not reconcile')
    return dict(unmatched=statuses,preFillStops=stops)


def panel_view(group,strict):
    match=effect(group['matched'])
    clean=effect(group['sameInputOutputNoNewErrors' if strict else 'sameOutputNoNewErrors'])
    need(group['scheduled']>=match['n']>=clean['n'],'Timing denominator changed')
    extra=effect(group.get('strictSameOutput'))
    need(extra['n']<=clean['n'],'Strict panel exceeds matched sample')
    return dict(scheduled=group['scheduled'],matched=match,comparable=clean,identity=extra if strict else None,
                tradeoffs=group['tradeoffs'],scheduledAccuracy=group['scheduledAccuracy'],
                diagnostics=panel_stops(group,group['scheduled']-match['n']) if strict else None,
                method='sameInputsOutputs' if strict else 'sameOutputs')


def strata(key,versions,references,models,panels):
    name,note=WAVE[key]
    validate_versions(versions)
    board={r['board'] for r in versions[OLD]}
    out={}
    for site in ('all',*sorted(board)):
        select=lambda batch:[r for r in batch if site=='all' or r['board']==site]
        grades={v:summarize(select(batch),references[v] if site=='all' else references[v]['bySite'][site])
                for v,batch in versions.items()}
        n=grades[OLD]['accessible']
        times={}
        for v,model in models.items():
            need(model['accessible']==grades[OLD]['accessible'] if site=='all' else True,'Effort population drift')
            t=model_view(model['cold'],site,n,v)
            if t:
                times[v]=t
        panel={}
        for v,doc in panels.items():
            which='scheduled' if v==NEW else 'pooled'
            raw=doc[which] if site=='all' else doc['bySite'].get(site)
            if raw:
                panel[v]=panel_view(raw,v==NEW)
        out[site]=dict(draw=grades[OLD]['draw'],accessible=n,grades=grades,effort=times,panel=panel)
    return dict(key=key,name=name,note=note,builds=list(versions),sites=out)


def by_assignment(versions,wave,source):
    validate_versions(versions)
    for v,records in versions.items():
        meta={r['page_id']:r for r in source[v]}
        for record in records:
            r=meta[record['id']]
            yield dict(wave=wave,build=v,group=r['cohort'],split=r['split'],**record)


def historical(src):
    audit=src.read('results/confirm/historical.json')['builds']
    raw={}
    refs={}
    data={}
    for v in (OLD,FAST,FIX):
        path='results/scale/analysis/'+v+'.json'
        study=src.read(path)
        need(study['version']==v and not study['developmentOnly'] and
             audit[v]['study']==src.digests[path],'Historical source drift')
        refs[v]=study['cohorts']
        raw[v]=study['rows']
        strict={r['page_id']:r.get('strict') for r in audit[v]['rows']}
        need(len(strict)==len(raw[v])==584,'Changed historical draw')
        data[v]=[footprint(r,strict[r['page_id']]) for r in raw[v]]
    costs={v:linked_costs(src,v) for v in (FAST,FIX)}
    panels={FAST:src.read('results/panel_time/summary.json'),FIX:src.read('results/recheck/panel/summary.json')}
    primary={r['page_id'] for r in raw[OLD] if r['cohort']=='primary' and 'totals' in r}
    for v,p in panels.items():
        need((p['baseline'],p['candidate'])==(OLD,v) and
             {r['page_id'] for r in p['pairs']}<=primary,'Historical panel mismatch')
        builds(src,v,p['provenance']['archives'])
    views=[]
    for k in ('pooled','primary','primary_test','repeat'):
        part,_,split=k.partition('_')
        def group(rows,v):
            return [r for r,m in zip(rows,raw[v],strict=True)
                    if part=='pooled' or m['cohort']==part and (not split or m['split']==split)]
        views.append(strata(k,{v:group(rows,v) for v,rows in data.items()},
                             {v:d[k] for v,d in refs.items()},{v:d[k] for v,d in costs.items()},
                             panels if k in ('pooled','primary') else {}))
    return views,list(by_assignment(data,'scale',raw)),max(r['finishedUTC'] for r in raw[FIX] if 'totals' in r)


def check_handoff(view,reference):
    """Reconcile independently counted open controls on every filtered view."""
    need(set(view['sites'])=={'all',*reference['bySite']},'Missing handoff platform')
    for platform,group in view['sites'].items():
        scoped=reference if platform=='all' else reference['bySite'][platform]
        need(set(group['grades'])==set(scoped['versions']),'Wrong handoff builds')
        for v,grade in group['grades'].items():
            independent=scoped['versions'][v]
            need(grade['draw']==independent['draw'] and grade['accessible']==independent['accessible'],
                 'Handoff denominators changed')
            for kind,summary in grade['handoff'].items():
                need(summary['included']==independent[kind]['included'] and
                     summary['exact']==independent[kind]['exact'],'Handoff distribution changed')


def confirmation(src):
    cold=src.read('results/confirm/cold.json')
    timing=src.read('results/confirm/timing.json')
    gap=src.read('results/value/remaining.json')
    need(gap['inputs']['results/confirm/cold.json']==src.digests['results/confirm/cold.json'] and
         gap['baseline']==OLD and gap['candidate']==NEW,'Unmatched workload sources')
    costs=linked_costs(src,NEW)
    need(cold['candidate']==timing['candidate']==NEW and cold['baseline']==timing['baseline']==OLD and
         src.digests['results/confirm/cold.json']==timing['cold'] and
         cold['inventory']==timing['lock'] and cold['archives']==timing['archives'],'Wrong fresh confirmation')
    builds(src,NEW,timing['archives'])
    views=[]
    rows=[]
    dates=[]
    for k in ('internship','graduate','returning'):
        result=cold['markets'][k]
        raw=result['rows']
        data={v:[footprint(r,r.get('strict')) for r in raw[v]] for v in (OLD,NEW)}
        views.append(strata(k,data,result['versions'],{NEW:costs[k]},{NEW:timing['markets'][k]}))
        check_handoff(views[-1],gap['markets'][k])
        rows.extend(by_assignment(data,k,raw))
        dates.extend(r['finishedUTC'] for r in raw[NEW] if 'totals' in r)
    return views,rows,max(dates)


def workday(src):
    earlier=src.read('results/scale/analysis/workday.json')
    followup=src.read('results/recheck/workday.json')
    latest=src.read('results/confirm/workday/summary.json')
    need(earlier['draw']==sum(earlier['access'].values())==60 and
         latest['drawn']==sum(latest['access'].values())==100 and
         latest['wholeApplicationCompletionRate'] is None and latest['finalReviewRate'] is None and
         followup['finalReviewRate'] is None and earlier['submitted']==earlier['advanced']==0 and
         followup['submitted']==followup['advanced']==0,'Workday observation boundary')
    def score(build):
        return {k:build[k] for k in ('observed','literal','mapped','strict','workerMs','controls','status') if k in build}
    for obj in latest['builds'].values():
        need(obj['strict']['expected']==8*latest['pairs'],'First screen inventory changed')
    for item in latest['prefillBlocks'].values():
        need(sum(item['byStatus'].values())==item['openings'] and
             all(0<=n<=latest['access'].get(k,0) for k,n in item['byStatus'].items()),
             'Mismatched Workday access refusals')
    return [dict(draw=60,access=earlier['access'],versions={OLD:score(earlier['longerWait'][OLD]),
                FIX:score(followup['firstScreen'])},name='Original access survey'),
            dict(draw=100,access=latest['access'],versions={v:score(obj) for v,obj in latest['builds'].items()},
                 name='Fresh access survey',unresolvedSafety=latest['unresolvedSafety'],
                 prefillBlocks=latest['prefillBlocks'])]


def public_data(src):
    older,old_rows,start=historical(src)
    latest,new_rows,end=confirmation(src)
    visits=old_rows+new_rows
    need(len(visits)==584*3+212*2==len({(r['wave'],r['id'],r['build']) for r in visits}),'Duplicate or missing assignment')
    date=max(datetime.fromisoformat(x) for x in (start,end)).date().isoformat()
    packages={}
    for v in (OLD,FAST,FIX,'0.3.2',NEW):
        p='versions/'+v+'.zip'
        packages[v]=signature(src.bytes(p))
    result=dict(schema='fieldwork-study-1',latestColdDateUTC=date,archives=packages,cohorts=older+latest,
                workday=workday(src),costModel=src.read('results/time_saved/scale.json')['method']['assumptions'],
                panelModel=src.read('results/confirm/student-time.json')['assumptions'])
    need(result['costModel']==result.pop('panelModel'),'Time assumptions changed')
    result['inputs']=dict(sorted(src.digests.items()))
    return result,visits


def render(doc,assets=ASSETS):
    import base64
    template=(assets/'page.html').read_text()
    js=(assets/'app.js').read_text()
    css=(assets/'style.css').read_text()
    data=dump(doc).replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    js_hash=base64.b64encode(sha256(js.encode()).digest()).decode()
    parts={'@@DATA@@':data,'@@SCRIPT@@':js,'@@STYLE@@':css,'@@SCRIPT_HASH@@':js_hash,
           '@@DATE@@':escape(doc['latestColdDateUTC'])}
    need(all(template.count(key)==1 for key in parts),'Missing or repeated UI slot')
    # Resolve placeholders once. No source strings are interpreted as markup.
    return re.sub(r'@@[A-Z_]+@@',lambda m:parts[m.group()],template).encode()


def package(data,rows,assets=ASSETS):
    files={'study.json':(dump(data)+'\n').encode(),
           'openings.ndjson':''.join(dump(r)+'\n' for r in rows).encode(),
           'index.html':render(data,assets)}
    manifest=dict(schema=data['schema'],assignments=len(rows),
                  outputs={k:dict(sha256=signature(v),bytes=len(v)) for k,v in files.items()},
                  builder={p.name:signature(p.read_bytes()) for p in (
                      Path(__file__),assets/'page.html',assets/'style.css',assets/'app.js')})
    files['manifest.json']=(dump(manifest)+'\n').encode()
    return files


def emit(files,out,verify):
    if verify:
        need(out.is_dir(),'Report missing')
    else:
        out.mkdir(exist_ok=True,parents=True)
    for name,data in files.items():
        path=out/name
        if not verify and not path.exists():
            with path.open('xb') as f:
                f.write(data)
        need(path.read_bytes()==data,'Changed or stale report file '+name)
    need(set(p.name for p in out.iterdir())==set(files),'Unexpected file in report folder')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=DEST)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--write',action='store_true')
    modes.add_argument('--verify',action='store_true')
    a=p.parse_args()
    need(__debug__,'Run with assertions enabled')
    report,rows=public_data(Evidence(ROOT))
    product=package(report,rows)
    emit(product,a.out,a.verify)
    print('Verified',len(rows),'cold assignments,',len(report['cohorts']),'views and',len(product),'files.')
