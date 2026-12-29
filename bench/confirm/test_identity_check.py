"""Invented observer records only, no project imports or data files."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

if __package__:
    from .identity_check import assess, summarize
else:
    from identity_check import assess, summarize


def field(name='First name', kind='text', **over):
    return dict(uid=kind + '|' + name, label=name, type=kind, required=True, combo=False,
                selected='', value='', valid=True) | over


def case():
    f = field()
    q = dict(f, key='firstName', category='known', expected='Pat')
    result = dict(f, value='Pat')
    return dict(blank=dict(page_id='fiction', status='application', fields=[f]), questions=[q],
                raw=dict(page_id='fiction', status='ran', started=True, before=[deepcopy(f)],
                         early=[deepcopy(result)], after=[result]),
                graded=dict(page_id='fiction', totals=dict(measured=1, known=1, correct=1, endToEnd=1),
                            knownByField=[dict(uid=f['uid'], key=q['key'], status='correct')]))


def add(x, f, category):
    x['blank']['fields'].append(deepcopy(f))
    x['questions'].append(dict(f, key=category, category=category, expected=f['value'] or f['selected']))
    for stage in ('before', 'early', 'after'):
        x['raw'][stage].append(deepcopy(f))


def readsets(x):
    return [x['blank']['fields'][0], *(x['raw'][phase][0] for phase in ('before','early','after'))]


def chooser():
    x = case()
    for f in [x['questions'][0], *readsets(x)]:
        f.update(type='select-one', uid='select-one|Name')
    x['graded']['knownByField'][0]['uid'] = 'select-one|Name'
    x['blank']['fields'][0].update(choices=['Pat','Lee'], options=2)
    for f in readsets(x)[2:]:
        f.update(value='1', selected='Pat')
    return x


def cv():
    x = case()
    f = field('Résumé', 'file', fileKind='resume', manualAlternative=False)
    add(x, f, 'file')
    x['raw']['pdf'] = dict(uid=f['uid'], mode='extension')
    x['graded']['totals'].update(productHeldRequired=1, postStable=1)
    for when in ('early', 'late'):
        rows = deepcopy(x['raw']['after'])
        rows[1]['value'] = '<attached>'
        x['raw']['pdf'][when] = dict(fields=rows)
    return x


class Identity(unittest.TestCase):
    def test_both_phases_and_no_mutation(self):
        for phase in ('cold', 'panel'):
            x = case()
            x['raw']['phase'] = phase
            old = deepcopy(x)
            t = assess(**x)['totals']
            self.assertEqual(x, old)
            for k in ('correct', 'requiredCorrect', 'auditedEndToEnd', 'stableEndToEnd', 'comparableKnown'):
                self.assertEqual(t[k], 1)
            self.assertNotIn('Pat', str(assess(**x)))

    def test_drift_at_each_read(self):
        for index in range(4):
            for change in [dict(type='tel'), dict(required=False), dict(combo=True), dict(locked=True),
                           dict(label='Other'), dict(subLabel='Other'), dict(combo=1), dict(uid='unknown')]:
                with self.subTest(index=index, change=change):
                    x = case()
                    readsets(x)[index].update(change)
                    if index == 0 and 'uid' in change:
                        with self.assertRaises(ValueError):
                            assess(**x)
                        continue
                    t = assess(**x)['totals']
                    self.assertEqual((t['known'], t['baseCorrect'], t['correct'], t['stableEndToEnd']), (1,1,0,0))

    def test_ordinal_and_exact_duplicates(self):
        for duplicate in [field(), field(uid='text|First name#2'), field(uid='different',label='First name *')]:
            x = case()
            x['raw']['early'].append(duplicate)
            r = assess(**x)
            self.assertEqual(r['totals']['correct'], 0)
            self.assertEqual(r['exclusions']['ambiguousControl'], 1)

    def test_new_required_even_if_transient(self):
        x = case()
        add(x, field('Reference', required=False), 'review')
        x['raw']['early'][1]['required'] = True
        x['raw']['early'].append(field('New question'))
        r = assess(**x)
        self.assertEqual(r['exclusions']['newlyRequired'], 2)
        self.assertEqual((r['totals']['correct'], r['totals']['auditedEndToEnd']), (1,0))

    def test_missing_or_invalid_read(self):
        for stage in ('before','early','after'):
            x = case()
            x['raw'][stage] = []
            self.assertEqual(assess(**x)['exclusions'], {'missingControl':1})
            del x['raw'][stage]
            self.assertEqual(assess(**x)['exclusions'], {'missingRead':1})
        x = case()
        x['raw']['after'][0]['valid'] = 'false'
        self.assertEqual(assess(**x)['totals']['correct'], 0)

    def test_always_locked_or_changed_initial(self):
        x = case()
        for f in readsets(x):
            f['locked'] = True
        self.assertEqual(assess(**x)['totals']['correct'], 0)
        x = case()
        x['raw']['before'][0]['value'] = 'Pat'
        self.assertEqual(assess(**x)['totals']['correct'], 0)

    def test_option_evidence(self):
        self.assertEqual(assess(**chooser())['totals']['auditedEndToEnd'], 1)
        for change in [dict(choices=[]),dict(options=13),dict(choices=['Lee','Kim']),dict(choices=['Pat','Pat'])]:
            x = chooser()
            x['blank']['fields'][0].update(change)
            self.assertEqual(assess(**x)['totals']['correct'], 0)
        for label in ('', 'Lee'):
            x = chooser()
            x['raw']['after'][0]['selected'] = label
            self.assertEqual(assess(**x)['totals']['correct'], 0)
        x = case()
        for f in [x['questions'][0],*readsets(x)]:
            f['combo'] = True
        self.assertEqual(assess(**x)['exclusions'], {'unwitnessedSelection':1})

    def test_defaults_require_a_separate_approval_and_stability(self):
        x = case()
        default = field('Country', 'select-one', value='US',selected='United States',choices=['United States'],options=1)
        add(x, default, 'preserve')
        plain = assess(**x)['totals']
        self.assertEqual((plain['stableEndToEnd'],plain['auditedEndToEnd']), (1,0))
        for value, credit in [('Other',0),('United States',1)]:
            x['approvals'] = {default['uid']:value}
            self.assertEqual(assess(**x)['totals']['auditedEndToEnd'], credit)
        x['raw']['early'][1]['selected'] = 'Other'
        self.assertEqual(assess(**x)['totals']['stableEndToEnd'],0)

    def test_order_only_menu_changes_allowed_if_menu_retained(self):
        x = chooser()
        x['raw']['after'][0].update(options=2, choices=['Lee','Pat'])
        self.assertEqual(assess(**x)['totals']['correct'], 1)
        x['raw']['after'][0]['choices'] = ['Kim','Pat']
        self.assertEqual(assess(**x)['exclusions'], {'changedMenu':1})

    def test_approved_checked_group_uses_witnessed_label(self):
        x = case()
        group = field('Country', 'radio', value=['1'], choices=['US', 'Canada'], options=2)
        add(x, group, 'preserve')
        for phase in ('before','early','after'):
            x['raw'][phase][1]['selected'] = 'US'
        x['approvals'] = {group['uid']:'US'}
        self.assertEqual(assess(**x)['totals']['auditedEndToEnd'], 1)
        x['approvals'] = {group['uid']:['1']}
        self.assertEqual(assess(**x)['totals']['auditedEndToEnd'], 0)

    def test_no_upgrade_of_failed_base_or_unsupported_required(self):
        x = case()
        x['graded']['totals']['endToEnd'] = 0
        self.assertEqual(assess(**x)['totals']['auditedEndToEnd'], 0)
        x = case()
        add(x, field('Other'), 'review')
        self.assertEqual(assess(**x)['exclusions'], {'unresolvedRequired':1})
        self.assertEqual(summarize([])['totals']['forms'],0)

    def test_unverified_file_or_invalid_post(self):
        x = cv()
        x['graded']['totals']['productHeldRequired'] = 0
        self.assertEqual(assess(**x)['totals']['stableEndToEnd'], 0)
        x = cv()
        x['raw']['pdf']['early']['fields'][1]['valid'] = False
        self.assertEqual(assess(**x)['totals']['stableEndToEnd'], 0)
        x = cv()
        x['graded']['totals'].update(endToEnd=0,postStable=0)
        x['raw']['pdf']['early']['fields'].append(field('New question'))
        del x['raw']['pdf']['late']
        r = assess(**x)
        self.assertEqual(r['exclusions']['newlyRequired'], 1)
        self.assertEqual(r['exclusions']['missingAttachmentRead'], 1)
        self.assertEqual(r['totals']['correct'], 1)

    def test_attachment_disappearance_and_new_prompt(self):
        self.assertEqual(assess(**cv())['totals']['auditedEndToEnd'],1)
        for change in ['missing','extra','duplicate','changed','missingRead']:
            x = cv()
            post = x['raw']['pdf']['late']
            rows = post['fields']
            if change=='missing':
                rows.pop()
            elif change=='extra':
                rows.append(field('Other'))
            elif change=='duplicate':
                rows.append(rows[0])
            elif change=='missingRead':
                post.clear()
            else:
                rows[0]['label']='Other'
            r = assess(**x)
            self.assertEqual((r['totals']['correct'], r['totals']['auditedEndToEnd']), (1,0))

    def test_failed_attempt_retains_denominator_and_no_false_changes(self):
        x = case()
        x['raw'] = dict(page_id='fiction', status='error')
        x['graded']['totals'].update(measured=0,correct=0,endToEnd=0)
        x['graded']['knownByField'][0]['status'] = 'unobserved'
        row = assess(**x)
        self.assertEqual(row['exclusions'],{'unmeasured':1})
        t = summarize([row,assess(**case())])['totals']
        self.assertEqual((t['forms'],t['known'],t['correct'],t['auditedEndToEnd']),(2,2,1,1))

    def test_standalone_stdin(self):
        payload = json.dumps(case()) + '\n' + json.dumps(chooser()) + '\n'
        p = subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('identity_check.py'))],
                           input=payload,check=True,capture_output=True,text=True)
        self.assertEqual(json.loads(p.stdout)['totals']['correct'],2)
        self.assertNotIn('Pat', p.stdout)


if __name__ == '__main__':
    unittest.main()
