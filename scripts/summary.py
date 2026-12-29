"""Produce a compact engineering summary. Raw fields and exceptions stay in study.json."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def get(k):return json.loads((ROOT/'results'/k).read_text())
s=get('fresh/study.json')
w=get('workday/integrated-summary.json')
t=get('speed/release.json')
links=s['linksFollowup']['paired']
a=s['original']['totals'];b=s['release']['totals']
r=s['sameProtocolReference']['paired']
def pct(d,n,k):
    x,y=d.get(n,0),d[k]
    return f'{x}/{y} ({x/y:.1%})' if y else 'n/a'
def tab(name,d):
    return '| '+' | '.join([name,pct(d,'correct','known'),pct(d,'requiredCorrect','requiredKnown'),pct(d,'pickerCorrect','pickers'),
        pct(d,'allKnown','forms'),pct(d,'wholeForm','forms'),str(d['workerMs']['median']),str(d['workerMs']['p95'])])+' |'
def comp(rec):
    return ' | '.join([pct(rec,'correct','known'),pct(rec,'allKnown','forms'),str(rec['failure_unexpected']),str(rec['failure_incorrect_or_unverified'])])
def detail(x):
    return ', '.join(f"{k} {v.get('missed',0)}/{v['total']}" for k,v in list(x.items())[:8])
platforms='\n'.join(tab(k,v) for k,v in s['release']['bySite'].items())
late=s['postStudyFix']['paired'];final=s['safetyFollowup']['paired']
lo,hi=s['bootstrap95']['correctRate']
allforms=s['expanded']['totals']
gated=w['gates']
p=t['bothStrict']
hits=', '.join(s['release']['strictPasses']) or 'None'
def names(rows):
    return ', '.join(x['page_id'] for x in rows if x['status']!='ran') or 'none'
def errors(rows):
    return ', '.join(sorted(set(x['page_id'] for x in rows if x['totals']['attempts']))) or 'none'
def unexpected(rows):
    return ', '.join(x['page_id'] for x in rows if x['totals'].get('failure_unexpected')) or 'none'
text=f"""# Public employer results for Fieldwork

29 December 2026 · [Fixed sample](../../bench/fresh/sample.json) · [Protocol](../../bench/fresh/README.md) · [Question-level failures](study.json) · [Workday](../workday/README.md)

The engineering build is **0.2.4**. The **127-form comparison** measured **0.2.0 and 0.2.1**. A separately keyed French form and a separate 40-employer Workday exercise bring the total to 168 employers. The three later patches were tested against known failure cases. There is no broad 0.2.4 rate.

## Fixed public cohort

| Build or platform | Facts | Required facts | Remote city pickers | Clean known forms | Visible mandatory items complete | Median ms | p95 ms |
|---|---|---|---|---|---|---:|---:|
{tab('0.2.0',a)}
{tab('0.2.1',b)}
{platforms}
{tab('0.2.1 including French case',allforms)}

* {pct(b,'requiredFacts','forms')} had all mandatory known facts correct with safeguard checks. {pct(b,'allKnown','forms')} had all known facts including optional ones. The employer-resampled 95% interval for individual known facts was {lo:.1%} to {hi:.1%}, conditional on this profile and platform mix.
* {pct(b,'wholeForm','forms')} satisfied all detected visible mandatory items. The list was {hits}. Only {b['requiredOnlyKnown']} of {b['forms']} forms started with all required questions directly answerable. A required file appeared on {b['needs_file']} forms, a review decision on {b['needs_review']} and writing on {b['needs_essay']}. These groups overlap.
* Including the already complete cases, {b['exceptResume']} could have met the mandatory rubric if only outstanding résumé uploads were successful. That is an upper bound under a single change. No real attachment or server validation was attempted. No actual application completion or submission rate is inferred.
* {pct(b,'locationCorrect','locations')} city and location controls retained the correct value, including ordinary text fields. Only an observed matching native option and a valid stable regional value can earn picker credit. The release allowed region-filter variants on Ashby and public US academic searches. Protocol and product changed together.
* Most frequent known misses by key, with missed / total counts, were {detail(s['release']['byKey'])}. The 0.2.1 engine also changed {b['failure_unexpected']} controls outside the expected set on these pages — {unexpected([x for x in s['rows'] if x['page_id']!='FG020'])}. {b['failure_incorrect_or_unverified']} observed known values were incorrect or unverified. This includes the grading discrepancy below.
* Original incomplete or invalid trials — {names(s['originalRows'])}. Follow-up incomplete or invalid trials — {names(s['rows'])}. They contribute zero facts and stay in the denominator. The guard blocked events on {errors(s['originalRows'])} for 0.2.0 and {errors(s['rows'])} for 0.2.1. A blocked event alone does not identify its origin. Before synthetic data entry, the original and follow-up public pages also triggered {a['initialGuardEvents']} and {b['initialGuardEvents']} guard events respectively. These pre-fill events are separate from the in-fill counts. No application was submitted. No missing trial receives a timing observation.

## Five missed city pickers

* FG004 (Found Energy), FA011 (Nubank) and FL024 (Cirrus Logic) had no city request admitted by the benchmark gate. The evidence cannot distinguish a widget that never initiated a request from a rejected variant. The observed Boston University selection on FG004 is a school choice and earns no geography credit.
* FL004 (Acceldata) and FL021 (Emerson Collective) received a successful HTTP response but had no confirmed matching city selection. Both are blanks. An API response is insufficient to prove that a selection persisted.
* The other three location misses were combined city and state text fields. They all received both components in the selected 0.2.2 regression. That outcome does not alter the original {b['locationCorrect']}/{b['locations']} figure.

## Comparison under identical network rules

The precommitted 24-employer subset includes eight per platform. Both products use the same release protocol, evaluator and profile. This is a comparison against our own previous version, with the same-site limitations described in the protocol.

| Version | Facts | Required facts | Remote city pickers | Clean known forms | Visible mandatory items complete | Median ms | p95 ms |
|---|---|---|---|---|---|---:|---:|
{tab('0.1.1',r['before'])}
{tab('0.2.1',r['after'])}

There were {r['transition'].get('missToCorrect',0)} recoveries and {r['transition'].get('correctToMiss',0)} losses. The comparison is observational. Browser startup, network and execution order can differ. Outcomes and latencies include the site's client-side behavior.

## Selected regression tests

| Set and version | Known facts | Clean known forms | Unexpected changes | Wrong or unverified |
|---|---|---|---:|---:|
| Six combined-location, link and student forms, 0.2.1 | {comp(late['before'])} |
| Same six, 0.2.2 | {comp(late['after'])} |
| Eight interpretation and safety forms, 0.2.1 | {comp(final['before'])} |
| Same eight, 0.2.3 | {comp(final['after'])} |
| Three multi-intent and portfolio forms, 0.2.1 | {comp(links['before'])} |
| Same three, 0.2.4 | {comp(links['after'])} |

The eight-case set includes the translated listing and a previous guard intervention. All follow-ups target previously observed failures. No improvement on these sets was substituted into the headline. Check the separate [power user evidence](../power/0.2.4.json) for PDF extraction, explicit attachment on a local fixture, two independent confirmations, automatic reuse, revocation and a deliberately triggered submit event.

## Speed and Workday

Two of the original [0.2.3 runs](../speed/paired.json) failed the portfolio-link case. The release narrowed the rule and reran the entire offline comparison. Across the 56 identical offline forms, 0.1.1 passed {t['summary']['0.1.1']['strict_passes']} and 0.2.4 passed {t['summary']['0.2.4']['strict_passes']}. On {p['n']} common passes, median worker time changed from {p['milliseconds']['0.1.1']['p50']} ms to {p['milliseconds']['0.2.4']['p50']} ms. The median of paired reductions was {p['medianRelativeReduction']:.1%}. The newer build was faster in {p['faster']} cases. These were alternating-order local trials under shared compute. Page load, independent rechecks and human review time were excluded. See [raw timings](../speed/release.json).

Workday required sign-in on {gated} of 40 employers. The integrated 0.2.1 build retained {w['correct']}/{w['eligible']} known personal facts on the three public first steps in a median of {w['medianWorkerMs']} ms. {w['verifiedVisibleSteps']} met all visible requirements. Later steps, employer-specific questions, file handling and account access remain outside this measurement.

## Known key limitations

* FL021 requested just a year. The grader compared the observed year 2028 with the full profile month 2028-05 and counted a miss. FG011 asks about a program specialization, which a general student flag alone does not establish. Both remain in the frozen denominator.
* Question labels and requiredness are inferred from observable controls. The inventory may miss a later condition, coalesce related fields or include a field an applicant cannot actually answer. Device performance, access controls, website changes and user characteristics affect transfer.
* Starting with a fully approved structured profile is stronger than starting with a PDF. The bundled PDF reader is limited to unambiguous contact information. Do not treat these numbers as résumé parsing results.
"""
(ROOT/'results/fresh/README.md').write_text(text)
