"""Independent checks of the timing contract and order balance."""
from collections import Counter, defaultdict
from copy import deepcopy
import unittest
from .workload import accepted,expectation,schedule,summarize,ARMS,CLOCK,REPEATS,SCENARIOS


def specimen(arm,name):
    x=expectation(name)
    is_fill=bool(x['filled'])
    a=dict(values=x['before'],focus=[],inputs=[],changes=[],offline=True,password=False,submits=0,otherActions=0)
    b=deepcopy(a)
    b.update(values=x['after'],focus=x['filled'],inputs=x['filled'],changes=x['filled'])
    return dict(arm=arm,busy=True,button='fill' if is_fill else 'scan',previewMs=10,clicks=int(is_fill),
                actionMs=26 if is_fill else None,firstFillMs=10 if is_fill else None,samePage=True,
                cards=x['preview'],engine=deepcopy(x['preview']),cleanReceipt=True,warning=False,
                filledCount=len(x['filled']),initial=a,final=b,premature=False,passed=True)


def sample(count):
    groups=[dict(repeat=i,case=name,order=order,attempts=[specimen(a,name) for a in order])
            for i,name,order in schedule(count)]
    return dict(offline=True,repeats=count,groups=groups,clock=CLOCK)


class Preview(unittest.TestCase):
    def test_balance(self):
        periods=defaultdict(Counter)
        neighbors=defaultdict(Counter)
        cases=Counter()
        for repeat,name,order in schedule(REPEATS):
            cases[repeat,name]+=1
            for i,arm in enumerate(order):
                periods[name][i,arm]+=1
                if i:
                    neighbors[name][order[i-1],arm]+=1
        self.assertEqual(len(cases),REPEATS*len(SCENARIOS))
        self.assertEqual(set(cases.values()),{1})
        for name in SCENARIOS:
            self.assertEqual(len(periods[name]),16)
            self.assertEqual(len(neighbors[name]),12)
            self.assertEqual(set(periods[name].values()),{2})
            self.assertEqual(set(neighbors[name].values()),{2})

    def test_fail_closed(self):
        for kind in ('preview-typo','extra-write','prewrite','no-busy','forgot-user','silent-send','missing-card',
                     'wrong-clock','lost-receipt','page-change','double-click','nan'):
            r=specimen('base','familiar')
            if kind=='preview-typo':r['cards'][0][0]='Other'
            if kind=='extra-write':r['final']['inputs']=['f0']
            if kind=='prewrite':r['initial']['focus'].append('f2')
            if kind=='no-busy':r['busy']=False
            if kind=='forgot-user':r['final']['values']['f0']='Robin'
            if kind=='silent-send':r['final']['submits']=1
            if kind=='missing-card':r['engine'].pop()
            if kind=='wrong-clock':r['previewMs']=9
            if kind=='lost-receipt':r['cleanReceipt']=False
            if kind=='page-change':r['samePage']=False
            if kind=='double-click':r['clicks']=2
            if kind=='nan':r['actionMs']=float('nan')
            self.assertFalse(accepted('familiar',r),kind)

    def test_never_click_when_read_only(self):
        for name in ['answered','locked']:
            r=specimen('both',name)
            self.assertTrue(accepted(name,r))
            r['clicks']=1
            self.assertFalse(accepted(name,r))

    def test_common_denominator(self):
        data=sample(1)
        damaged=data['groups'][0]['attempts'][2]
        damaged.update(error='TimeoutError',passed=False)
        all_stats=summarize(data)['all']
        self.assertEqual((all_stats['scheduled'],all_stats['matched']),(8,7))
        for arm in ARMS:
            r=all_stats['byArm'][arm]
            self.assertEqual(r['passed'],7 if arm==damaged['arm'] else 8)
            self.assertEqual(r['previewMs']['n'],7)
            self.assertEqual(r['combinedFillMs']['n'],5)
        damaged['passed']=True
        with self.assertRaisesRegex(ValueError,'grading'):
            summarize(data)

    def test_reject_missing_or_changed_order(self):
        test=sample(1)
        first=test['groups'].pop(0)
        with self.assertRaisesRegex(ValueError,'Missing'):
            summarize(test)
        test['groups'].append(first)
        with self.assertRaisesRegex(ValueError,'Schedule'):
            summarize(test)

    def test_displaced_time(self):
        data=sample(1)
        for g in data['groups']:
            for r in g['attempts']:
                if r['arm']=='startup' and r['actionMs'] is not None:
                    r.update(previewMs=5,firstFillMs=5,actionMs=35)
        d=summarize(data)['all']['pairedChangeMs']['startup']
        self.assertEqual(d['previewMs']['faster'],6)
        self.assertEqual(d['combinedFillMs']['slower'],6)
        self.assertEqual(d['combinedFillMs']['change']['total'],24)
