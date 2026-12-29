"""Verify the registered recheck and independently reconcile old and new rows."""
import argparse
from protocol import (check, REGISTRATION, CANDIDATE, OLD, NEW, OUTPUT, PANEL,
                      digest_file, read, require, costs, analysis)
from study import analyze, STUDIES, emit
from contrast import pairs, paired_summary


def cold(verify):
    studies = {}
    for version in (OLD,NEW,CANDIDATE):
        observed, audit = analyze(version)
        for name, data in ((version, observed), ('audit-'+version, audit)):
            emit(STUDIES/(name+'.json'), data, verify or version!=CANDIDATE)
        groups = observed['cohorts']
        require(len(observed['rows'])==584 and groups['pooled']['accessible']==573 and
                groups['primary']['accessible']==311 and groups['repeat']['accessible']==262,
                'Unexpected observation inventory')
        studies[version] = observed
    for baseline in (OLD,NEW):
        matched = list(pairs(studies[baseline]['rows'],studies[CANDIDATE]['rows']))
        report = dict(baseline=baseline, candidate=CANDIDATE, registration=digest_file(REGISTRATION),
            sources={v:digest_file(STUDIES/(v+'.json')) for v in (baseline,CANDIDATE)},
            timing='Cold runs were sequential and had different machine loads. See the separate panel study.',
            pairs=matched, cohorts=paired_summary(matched))
        emit(OUTPUT/('paired-from-'+baseline+'.json'), report, verify)
        s = report['cohorts']['primary_test']
        print(baseline, 'to', CANDIDATE, 'held-out accuracy change in points', s['knownChangePP'],
              'local end-to-end gains and losses', s['metrics']['endToEnd']['gained'],s['metrics']['endToEnd']['lost'])


def panel(verify):
    report = analysis().analyze()
    require(report['pooled']['scheduled']==60 and report['baseline']==OLD and report['candidate']==CANDIDATE,
            'Unexpected timing panel')
    emit(PANEL/'summary.json',report,verify)
    print('Measured',sum(x['matched'] for x in report['pairs']), 'of 60 scheduled pairs')


def workday(verify):
    import workday_check as access
    import workday_followup as followup
    from workday_report import evidence
    old = read(STUDIES/'workday.json')
    require(old['draw']==60 and old['advanced']==old['submitted']==0, 'Original access study drift')
    cases = followup.verify(CANDIDATE)
    folder = access.OUT/('followup-'+CANDIDATE)
    files = {r['page_id']:folder/(r['page_id']+'.json') for r in cases}
    require(set(files)=={r['page_id'] for r in old['longerWait'][OLD]['rows']},'Workday cohort changed')
    latest = evidence(folder, files) | dict(lock=digest_file(folder/'lock.json'),
                                            archive=digest_file(followup.archive(CANDIDATE)))
    require(latest['attempts']==2, 'Missing Workday guest attempt')
    result = dict(previous=digest_file(STUDIES/'workday.json'), registration=digest_file(REGISTRATION),
                  version=CANDIDATE, firstScreen=latest, finalReviewRate=None, advanced=0, submitted=0)
    emit(OUTPUT/'workday.json',result,verify)
    print(latest['observed'],'of 2 guest views, literal and alias counts',
          latest['literal']['correct'],latest['mapped']['correct'])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',choices=['cold','panel','workday','time','all'])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    check()
    for key,fn in [('cold',cold), ('panel',panel), ('workday',workday), ('time',costs().run)]:
        if args.report in (key,'all'):
            fn(args.verify)
