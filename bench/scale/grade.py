"""Independent acceptance rules, fixed before trials. No extension predictions used."""
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.append(str(Path(__file__).resolve().parents[1] / 'fresh'))
from score import norm, flat, blank, state, gold, index, correct as previous_correct


def correct(q, row, audit):
    if not row or blank(row) or not row['valid']:
        return False
    v = row['value']
    if isinstance(v, list):
        if len(v) != 1:
            return False
        v = v[0]
    s = norm(row.get('selected') or v)
    k = q['key']
    if k == 'currentRole':
        return s in ('yes', 'true', 'current role', 'i currently work here', 'current position')
    if k in ('academicYes','academicNo'):
        return s == norm(q['expected'])
    if k in ('locationCountry','cityCountry'):
        if row.get('combo'):
            # An option must be witnessed with the expected city AND jurisdiction.
            return (previous_correct({**q,'key':'location'}, row, audit) and
                    bool(re.search('united states|, (?:us|usa)$',s)))
        return flat(s) in ([flat(q['expected']), 'bostonus', 'bostonusa'] if k=='cityCountry' else
                           ['bostonmaunitedstates','bostonmassachusettsunitedstates','bostonmausa'])
    if k=='gpa':
        interval = re.fullmatch(r'([0-4](?:\.\d+)?)\s*[-–—]\s*([0-4](?:\.\d+)?)',s)
        if interval:
            return float(interval[1]) <= float(q['expected']) <= float(interval[2])
    if k in ('studyStartDate','workStartDate'):
        year, month = str(q['expected']).split('-')
        return flat(s) in (year+month, month+year, month.lstrip('0')+year)
    if k=='startMonth' and str(q['expected'])=='06':
        return s in ('june','jun','6','06')
    if k=='degreeLevel' and flat(s) in ('bachelordegree','bachelorsdegree'):
        return True
    if k in ('linkedin','github','portfolio','website') and row.get('selected'):
        return False
    return previous_correct(q,row,audit)


def file_result(r):
    a = r['audit']
    p = r.get('pdf',{})
    pair = [p.get('early',{}),p.get('late',{})]
    attempted = p.get('mode') in ('browser','extension')
    offline = bool(a.get('offline') and a.get('fileResponses')==0 and
                   all(x.get('offline') and not x.get('review',{}).get('online',True) for x in pair))
    handed = bool(attempted and offline and not p.get('error') and
                  not p.get('errors') and not p.get('cancelled') and not p.get('blockedSubmission') and
                  all(x.get('events')==[{'target':True,'exact':True}] and not x.get('otherFile') for x in pair))
    held = bool(handed and all((x.get('targetExact') or x.get('fileNamed')) and not x.get('pending')
                               and not x.get('invalid') and x.get('submitVisible') for x in pair))
    reason=p.get('mode','no_target')
    if p.get('error'):
        reason='attach_error'
    elif attempted:
        reason=('retained' if held else 'unverified_change' if not handed else
                'invalid' if any(x.get('invalid') for x in pair) else
                'pending' if any(x.get('pending') for x in pair) else 'not_retained')
    return handed, held, reason


def consistent_after_pdf(r, held):
    p = r.get('pdf',{})
    original = index(r['after'])
    for part in ('early','late'):
        if part not in p:
            return False
        x = p[part]
        observed = index(x['fields'])
        if not x['submitVisible'] or any(x['review'][k] for k in ('invalid','errors','submitEvents')):
            return False
        # The specific input can disappear when a committed filename replaces it.
        for uid in set(original) | set(observed):
            if uid==p.get('uid') and held:
                continue
            old, new = original.get(uid), observed.get(uid)
            if not old or not new or state(old)!=state(new) or old['required']!=new['required']:
                return False
            if (not blank(new) or new['required']) and not new['valid']:
                return False
    return True


def grade(t,questions):
    assert t['oracle_sha256']==gold(questions)
    a = t.get('audit',{})
    ran = (t['status']=='ran' and a.get('sealed') and not a.get('initialSubmitEvents') and
           a.get('attempts')==0 and a.get('samePage') and not a.get('eventTypes'))
    fields = [index(t.get(k,[])) for k in ('before','early','after')]
    key = index(questions)
    c = Counter(forms=1, started=int(bool(t.get('started'))), measured=int(bool(ran)))
    gaps, issues, facts = [], [], []
    safe = bool(ran)
    for uid,q in key.items():
        b,e,f = [x.get(uid) for x in fields]
        cat, k, req = q['category'], q['key'], q['required']
        c[cat]+=1
        c['required']+=int(req)
        if cat=='known':
            c['requiredKnown']+=int(req)
            if k in ('location','city'):
                c['locations']+=1
        label='untouched'
        if not ran:
            label='unobserved'
        elif not b or not e or not f:
            label='missing_control'
        elif any(x['required']!=req or x['type']!=q['type'] for x in (b,e,f)):
            label='changed_requirement'
        elif cat=='known':
            if not blank(b):
                label='prepopulated'
            elif blank(e) and blank(f):
                label='blank'
            elif state(e)!=state(f):
                label='unstable'
            elif not correct(q,e,a) or not correct(q,f,a):
                label='incorrect_or_unverified'
            else:
                label='correct'
                c['correct']+=1
                c['requiredCorrect']+=int(req)
                if k in ('location','city'):
                    c['locationCorrect']+=1
        elif state(b)!=state(e) or state(b)!=state(f):
            label='unexpected'
        elif cat=='preserve' and (blank(f) or not f['valid'] or not e['valid'] or
                                  (b.get('value') or b.get('selected'))!=q['expected']):
            label='invalid_prior'
        elif cat!='preserve' and not blank(b):
            label='ungraded_prior'
        if cat=='known':
            facts.append(dict(uid=uid,key=k,status=label,required=req))
        record=dict(uid=uid,key=k,category=cat,status=label,required=req)
        if cat=='file':
            record['fileKind']=q.get('fileKind','other')
        if label not in ('correct','untouched'):
            c['failure_'+label]+=1
            issues.append(record)
            if label!='blank':
                safe=False
        if req and not (label=='correct' or cat=='preserve' and label=='untouched'):
            gaps.append(record)
    for uid in sorted(set().union(*fields)-set(key)):
        b,e,f=[x.get(uid) for x in fields]
        row=f or e or b
        changed=any(z and not blank(z) and state(z)!=state(b) for z in (e,f))
        if b and not blank(b) and state(b)!=state(f):
            changed=True
        c['new']+=1
        c['failure_unexpected']+=int(changed)
        safe=False
        record=dict(uid=uid,category='new',required=row['required'],
                    status='unplanned_change' if changed else 'unplanned_control')
        issues.append(record)
        if row['required']:
            gaps.append(record)

    ok = (safe and c['required']>0 and t.get('finalSubmitVisible') and
          all(not t[when][k] for when in ('earlyReview','afterReview') for k in ('invalid','errors','submitEvents')))
    c['allKnown']=int(safe and c['known']>0 and c['known']==c['correct'])
    c['requiredFacts']=int(safe and c['requiredKnown']>0 and c['requiredKnown']==c['requiredCorrect'])
    c['wholeBeforeFile']=int(bool(ok and not gaps))
    resumes=[q for q in questions if q.get('fileKind')=='resume']
    requiredCV=[q for q in resumes if q['required']]
    c['hasResume']=int(bool(resumes))
    c['needsResume']=int(bool(requiredCV))
    c['hasRequiredFile']=int(any(q['required'] and q['category']=='file' for q in questions))
    onlyCV = bool(len(requiredCV)==1 and len(gaps)==1 and gaps[0]['uid']==requiredCV[0]['uid'])
    c['assumingResume']=int(bool(ok and (not gaps or onlyCV)))
    c['profileOnlyCeiling']=int(bool(c['required'] and all(
        not q['required'] or q['category'] in ('known','preserve') or q.get('fileKind')=='resume'
        for q in questions)))
    p=t.get('pdf',{})
    mode = p.get('mode')
    handed, held, reason = file_result(t)
    matched = bool(ran and len(resumes)==1 and resumes[0]['uid']==p.get('uid'))
    held = bool(held and matched)
    handed = bool(handed and matched)
    viaProduct = mode=='extension'
    c['offered']=int(bool(p.get('offers')==1 and matched))
    c['productHanded']=int(handed and viaProduct)
    c['productHeld']=int(held and viaProduct)
    c['browserHanded']=int(handed and mode=='browser')
    c['browserHeld']=int(held and mode=='browser')
    c['heldRequired']=int(held and bool(requiredCV))
    c['productHeldRequired']=int(held and viaProduct and bool(requiredCV))
    c['attemptedFile']=int(mode in ('browser','extension'))
    afterOK=bool(held and consistent_after_pdf(t,held))
    c['postStable']=int(afterOK)
    # A form that already passes before a PDF needs no optional file action.
    c['endToEnd']=int(bool(ok and (not gaps or (onlyCV and viaProduct and afterOK))))
    c['assistedEndToEnd']=int(bool(ok and (not gaps or (onlyCV and afterOK))))
    c['cityRequests']=a.get('allowedCities',0)
    c['cityResponsesOK']=sum(200<=x['status']<300 for x in a.get('city',[]))
    c['eduRequests']=a.get('allowedEducation',0)
    c['eduResponsesOK']=sum(200<=x['status']<300 for x in a.get('education',[]))
    c['attempts']=a.get('attempts',0)
    c['fileResponses']=a.get('fileResponses',0)
    c['reviewBlocked']=int(bool(safe and not ok))
    assert c['endToEnd']<=c['assistedEndToEnd']<=c['assumingResume']
    return {k:t.get(k) for k in ('page_id','site','employer','split','status','workerMs','observedMs','loadMs')} | dict(
        totals=dict(c), fileMode=mode, fileResult=reason, fileMs=p.get('actionMs'), issues=issues,
        requiredGaps=gaps, knownByField=facts)
