"""Disjoint opening, employer and site populations. No production data."""
from copy import deepcopy
import unittest
from .extra import supplement
from .test_draw import application


def guest(name,tenant,req):
    return dict(id='wd'+str(req),company_name=name,title='Role',active=True,
         url=f'https://{tenant}.wd5.myworkdayjobs.com/Jobs/job/Here/Position_{req}')


def prior(r,code):
    return dict(page_id=code,listing_id=r['id'],url=r['url'],employer=r['company_name'],employer_id=code)


def draw(a,b,c=(),historic=()):
    return supplement(list(historic),{'internship':a,'graduate':[]},b,list(c))[0]


class Supplements(unittest.TestCase):
    def test_one_role_per_returning_group(self):
        x=application('Woods','timber',1)
        y=application('Redwood','timber',4)
        z=application('Woods LLC','sawmill',2)
        old=[prior(x,'t1')]
        other=application('Unused','river',32)
        a=draw([x,y,z,other],old)
        self.assertEqual(a,draw([other,z,x,y,y],old))
        self.assertEqual(len(a['returning']),1)
        self.assertIn(a['returning'][0]['listing_id'],('2','4'))
        self.assertEqual(a['access'],[])

    def test_alias_to_old_job(self):
        a=application('Bell','tones',73)
        x=deepcopy(a)
        x.update(id='99',url=x['url'].replace('boards.','job-boards.')+'?gh_src=extra')
        self.assertFalse(draw([x],[prior(a,'t1')])['returning'])

    def test_no_reserved_or_prior_workday(self):
        old=application('Old Woods','past',1)
        reserved=application('New Woods','fresh',3)
        a=[guest('Old Woods','tree',15),guest('New Woods','fresh',2),
           guest('Leaf','green',30),guest('Leaf','green',31),guest('Acorn','red',12)]
        rows=draw(a,[prior(old,'t1')],[prior(reserved,'t2')])['access']
        self.assertEqual({r['board'] for r in rows},{'green','red'})
        self.assertTrue(all(r['market']=='access' for r in rows))

    def test_simplify_historical_link(self):
        a=application('River','water',31,company_url='https://simplify.jobs/c/Path')
        b=application('Stream','brook',1,company_url='https://simplify.jobs/c/Path')
        old=[prior(a,'t1')]
        item=guest('Stream','else',1)
        self.assertFalse(draw([item],old,[],[a,b])['access'])


if __name__=='__main__':
    unittest.main()
