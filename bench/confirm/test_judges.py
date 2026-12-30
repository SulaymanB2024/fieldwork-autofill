"""Only fabricated decision groups. A missing group cannot receive an implicit label."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from . import judges as j


class MaskedReview(unittest.TestCase):
    def setUp(self):
        self.facts={'firstName','preferredName','email','phone'}
        self.items={str(i):dict(kind='text',required=True,preset=False,matchingFacts=[],label=f'Q{i}')
                    for i in range(9)}
        self.items['1'].update(preset=True,matchingFacts=['phone'])
        self.items['2'].update(kind='file')
        self.items['4'].update(preset=True,required=False,matchingFacts=['email'])
        self.codes=list(self.items)
        self.a=dict(zip(self.codes,['email','preserve/phone','file','review','preserve',
                                     'firstName','review','review','review'],strict=True))
        self.b=self.a|{'5':'preferredName','6':'essay'}

    def test_order_and_packet_integrity(self):
        a,b=(j.split(self.items,k) for k in 'ab')
        self.assertNotEqual(a,b)
        for parts in (a,b):
            self.assertEqual(sorted(sum(parts,[])),sorted(self.items))
            self.assertEqual(list(map(len,parts)),[3,3,3])
        self.assertEqual(a,j.split(dict(reversed(list(self.items.items()))),'a'))
        with TemporaryDirectory() as folder:
            p=Path(folder)
            j.sheets(p,[('d',self.codes)],self.items,self.facts,True)
            data=(p/'d.tsv').read_text()
            self.assertNotIn('preferredName',data)
            self.assertEqual(len(data.splitlines()),9)
            (p/'d-votes.json').write_text(json.dumps(dict(email=[1],file=[3],review='4 7-9',preserve=[5],
                firstName=[6],**{'preserve/phone':[2]})))
            self.assertEqual(j.sheets(p,[('d',self.codes)],self.items,self.facts),self.a)
            (p/'d.tsv').write_text(data+'x')
            with self.assertRaises(ValueError):
                j.sheets(p,[('d',self.codes)],self.items,self.facts)

    def test_vote_validation(self):
        self.assertFalse(j.valid(self.items['4'],'preserve/email',self.facts))
        for vote in ['firstName','preserve/email','preserve/other','review','essay']:
            self.assertFalse(j.valid(self.items['1'],vote,self.facts))
        for value in ['review','essay','unknown','firstName']:
            self.assertFalse(j.valid(self.items['2'],value,self.facts))
        for raw in ['{}','{"email":[]}','{"email":[true]}','{"email":[0]}','{"email":"1-3"}',
                    '{"email": [1], "email": [1]}','{"email": [1], "phone": [1]}',
                    '{"email":"2-1"}','{"email":"1 1"}','{"other":[1]}','{"preserve":[1]}','{"file":[1]}']:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                j.votes(raw,['0'],self.items,self.facts)

    def test_tie_break_and_audit(self):
        needed=j.narrow(self.items,self.a,self.b,self.facts)
        self.assertTrue({'0','1','5','6'}<=set(needed))
        third={c:self.a[c] for c in needed}
        third.update({'0':'phone','5':'review','6':'essay'})
        d,proof=j.decide(self.items,self.facts,self.a,self.b,third)
        self.assertEqual(d,self.a|{'5':'review','6':'essay'})
        self.assertEqual(proof['summary']['agreement'],7)
        self.assertEqual(proof['summary']['auditDisagreed'],1)
        self.assertEqual(proof['summary']['threeDistinct'],1)
        j.verify(self.items,self.facts,proof,d)
        for missing in [self.a|{'x':'file'},dict(list(self.a.items())[1:])]:
            with self.assertRaises(ValueError):
                j.narrow(self.items,missing,self.b,self.facts)
        for bad in [{},third|{'5':'unknown'}]:
            with self.assertRaises(ValueError):
                j.decide(self.items,self.facts,self.a,self.b,bad)
        with self.assertRaises(ValueError):
            j.verify(self.items,self.facts,proof,d|{'0':'phone'})
        with self.assertRaises(ValueError):
            j.verify(self.items,self.facts,proof|dict(summary={}),d)


if __name__=='__main__':
    unittest.main()
