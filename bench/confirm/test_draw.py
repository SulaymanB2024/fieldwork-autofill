"""Authored employer aliases and cross-market exclusion tests. No network."""
import unittest
from .draw import select,PINS


def application(name,tenant,n,**more):
    return dict(id=str(n),title='Application',active=True,company_name=name,
                url=f'https://boards.greenhouse.io/{tenant}/jobs/{n}',**more)


def choose(a,b=(),previous=(),old=(),limit=120):
    return select({'internship':list(a),'graduate':list(b)},list(old),list(previous),
                  dict.fromkeys(PINS,limit))[0]


class FreshDraw(unittest.TestCase):
    def test_matched_priors(self):
        old=application('Oak & Pine','october',1,company_url='https://simplify.jobs/c/Trees')
        excluded=[dict(url=old['url'],employer='Oak and Pine',listing_id='1')]
        bridge=application('Sapling','winter',3,company_url='https://simplify.jobs/c/Trees')
        bridge['active']=False
        fresh=application('New Tree','winter',4)
        unrelated=application('Tide','wave',5)
        selected=choose([fresh,unrelated],previous=excluded,old=[old,bridge])
        self.assertEqual([r['listing_id'] for r in selected],['5'])

    def test_internship_takes_precedence(self):
        a=application('North Sky','north',12)
        b=application('North Sky, Inc','south',13)
        selected=choose([a],[b])
        self.assertEqual([(r['market'],r['listing_id']) for r in selected],[('internship','12')])

    def test_order_duplicates_and_inactive(self):
        a=application('Pine','pines',1)
        b=application('Bells','blue',2)
        c=application('Grove','pines',3)
        d=application('Fog','fog',4,is_visible=False)
        e=application('Cape','cape',5)
        f=application('Sea','sea',6)
        f['url']='https://example.invalid/listing'
        left=choose([a,a,b,c,d,e,f])
        right=choose([f,e,d,c,b,a])
        self.assertEqual(left,right)
        self.assertEqual(len(left),3)
        self.assertEqual([r['page_id'] for r in left],['SC001','SC002','SC003'])
        self.assertEqual(len(choose([a,b,c,d,e],limit=1)),1)

    def test_old_listing_id_excluded_despite_changed_ownership(self):
        r=application('New Group','tenant',33)
        p=dict(url='https://example.invalid/path',employer='Different',listing_id='33')
        self.assertEqual(choose([r],previous=[p]),[])
