"""Negative and positive controls independent of the extension."""
from pathlib import Path
import unittest, copy, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bench/fresh'))
from score import grade,gold
def key(k,cat='known',expected='Morgan',label='First name'):
    return dict(uid=k,label=label,key=k,category=cat,required=True,expected=expected)
def field(uid,answer='',combo=False):
    return dict(uid=uid,label=uid,required=False,value=answer,valid=True,combo=combo)
def report(questions,observed,**change):
    t=dict(status='ran',audit=dict(attempts=0,sealed=True,samePage=True,cityEvents=[]),
           before=[field(q['uid']) for q in questions],early=observed,after=observed,
           oracle_sha256=gold(questions))
    return grade(t|change,questions)['totals']
class Checks(unittest.TestCase):
    def test_stable_read(self):
        q=key('firstName')
        r=field(q['uid'],'Morgan')
        self.assertEqual(report([q],[r])['wholeForm'],1)
        for obs in ([],[field('firstName','')],[field('firstName','Morgan ')],[r|{'valid':False}]):
            self.assertEqual(report([q],[r],early=obs)['wholeForm'],0)
        for props in ({'status':'invalid_run'},{'before':[r]},{'after':[r,field('extra')]},
                      {'diagnostic':{'claims':[['firstName','filled']]},'after':[]}):
            self.assertFalse(report([q],[r],**props)['allKnown'])
        with self.assertRaises(AssertionError):report([q],[r],oracle_sha256='wrong')
    def test_picker_needs_witness(self):
        q=key('city',expected='Boston')
        r=field('city','Boston, MA, USA',True)
        self.assertEqual(report([q],[r])['wholeForm'],0)
        event=dict(sealed=True,samePage=True,attempts=0,cityEvents=[['mousedown',r['value']]])
        self.assertEqual(report([q],[r],audit=event)['wholeForm'],1)
        for v in ['Boston','Boston, NY, USA','Boston, MA, UK']:
            self.assertEqual(report([q],[r|{'value':v}],audit=event)['wholeForm'],0)
    def test_readiness_is_separate(self):
        for category in ['essay','review','file']:
            q=[key('firstName'),key(category,category,None,'Résumé' if category=='file' else 'Required')]
            a=[field('firstName','Morgan'),field(category)]
            ok=report(q,a)
            self.assertEqual((ok['wholeForm'],ok['allKnown'],ok['exceptResume']),(0,1,int(category=='file')))
            self.assertEqual(report(q,[a[0],field(category,'x')])['allKnown'],0)
    def test_missing_run_never_improves_denominator(self):
        r=report([key('firstName')],[],status='error')
        self.assertEqual((r['forms'],r['known'],r['requiredKnown'],r['wholeForm'],r['measured']),(1,1,1,0,0))
if __name__=='__main__':unittest.main()
