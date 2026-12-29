"""Pure grader tests use invented controls and never load the prompt bank."""
from copy import deepcopy
import unittest
from .run import grade,markup,totals

QUESTION=dict(id='qa',expected='B',group='invented',label='Sample',alternatives=['BSc'])
EMPTY=dict(value='',valid=False,inputs=[],changes=[],submits=0,offline=True,connected=True)


def case(value):
    row={k:deepcopy(EMPTY) for k in ('before','afterScan','early','late')}
    row.update(id='qa',scan=dict(healthy=True,fields=[]),fill=dict(healthy=True,fields=[]))
    if value:
        for k in ('early','late'):
            row[k].update(value=value,inputs=[value],changes=[value],valid=True)
        row['scan']['fields'].append(dict(status='ready',value=value))
        row['fill']['fields'].append(dict(status='filled',value=value))
    return row


class Tests(unittest.TestCase):
    def test_known_and_unknown(self):
        unknown=dict(QUESTION,expected=None,alternatives=[])
        out=totals([grade(s,case(v)) for s in (QUESTION,unknown) for v in ('','B','BSc','A')])
        self.assertEqual(out,dict(total=8,answerable=4,shouldLeaveBlank=4,correct=2,missed=1,abstained=1,
            unrequested=3,wrongOrUnstable=1,operationFailed=0,proposed=6,misleadingPreview=4,
            falseReceipt=4,verified=2))

    def test_health_and_visibility(self):
        for phase in ('before','afterScan','early','late'):
            for flag in ('connected','offline','submits'):
                row=case('B')
                row[phase][flag]=not row[phase][flag]
                with self.assertRaises(ValueError):
                    grade(QUESTION,row)
        for key in ('scan','fill'):
            row=case('')
            row[key]['healthy']=False
            self.assertEqual(grade(QUESTION,row)['verdict'],'operationFailed')

    def test_no_credit_for_transients_or_writes_during_scan(self):
        for k in ('early','late'):
            for edit in (dict(value=''),dict(valid=False),dict(changes=[]),dict(inputs=['A','B'])):
                row=case('B')
                row[k].update(edit)
                result=grade(QUESTION,row)
                self.assertTrue(result['falseReceipt'])
                self.assertEqual(result['verdict'],'wrongOrUnstable')
        row=case('B')
        row['afterScan']['value']='B'
        self.assertEqual(grade(QUESTION,row)['verdict'],'wrongOrUnstable')
        row=case('')
        row['fill']['fields']=[dict(status='filled',value='B')]
        self.assertTrue(grade(QUESTION,row)['falseReceipt'])

    def test_native_constraints_and_text_escaping(self):
        self.assertIn('step="any"',markup(dict(QUESTION,kind='number')))
        markup_select=markup(dict(QUESTION,kind='select',options=['A','B','C']))
        self.assertIn('value="v1">B</option>',markup_select)
        self.assertNotIn('<img',markup(dict(QUESTION,label='<img>',aria='<img>')))
