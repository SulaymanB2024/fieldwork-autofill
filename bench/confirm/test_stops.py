"""Exercise the real panel driver's stop branches against an inert context."""
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import precheck
import panel_trial as p
from bench.guard_receipt.guard_receipt import panel_label


class Refusal(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, mode):
        address='https://fixture.invalid/opening?hidden=do-not-record'
        base=address.split('?')[0]
        worker=Mock(url='chrome-extension://self/worker.js',evaluate=AsyncMock())
        pg=Mock(url=address,bring_to_front=AsyncMock(),wait_for_timeout=AsyncMock())
        btn=Mock(is_enabled=AsyncMock(return_value=True),evaluate=AsyncMock())
        ui=Mock(url='chrome-extension://self/panel.html',add_init_script=AsyncMock(),
                set_viewport_size=AsyncMock(),goto=AsyncMock(),wait_for_function=AsyncMock(),
                locator=Mock(return_value=btn))
        ctx=Mock(service_workers=[worker],pages=[pg,ui],browser=Mock(version='stub'),
                 add_init_script=AsyncMock(),route_web_socket=AsyncMock(),route=AsyncMock(),
                 new_page=AsyncMock(return_value=ui),set_offline=AsyncMock(),close=AsyncMock())
        pw=Mock(chromium=Mock(launch_persistent_context=AsyncMock(return_value=ctx)))
        row={}
        meta={} if mode=='missing_lock' else {'resolved':base}
        async def load(page, target, result):
            result['resolved']=base
            if mode=='extra':
                ctx.pages.append(Mock())
            return 'application'
        reads=[]
        async def evaluate(source):
            if source==p.PROBE:
                return int(mode=='early')
            if source==p.LIVE:
                return []
            self.assertEqual(source,'()=>window.testBlockedSubmissions')
            reads.append('counter')
            if len(reads)==1:
                if mode=='suffix':
                    pg.url=address+'#changed'
                if mode=='absent':
                    return None
                return int(mode=='settled')
            return int(mode=='late')
        pg.evaluate=AsyncMock(side_effect=evaluate)
        async def timer(source):
            if source==p.UI_TIMING:
                return mode!='no_action'
            if mode=='route':
                pg.url=base+'/different'
            elif mode=='tab':
                ctx.pages.pop()
            elif mode=='panel':
                ui.url+='#other'
            return 5
        ui.evaluate=AsyncMock(side_effect=timer)
        with patch.object(p,'trusted',return_value=mode!='untrusted'), patch.object(p,'load',load):
            await p.one(pw,Path('/unused'),Path('/unused'),{},meta,row)
        btn.evaluate.assert_not_awaited()
        ctx.close.assert_awaited_once()
        ctx.set_offline.assert_awaited_once_with(True)
        self.assertNotIn('started',row)
        self.assertNotIn('do-not-record',str(row))
        return row,len(reads)

    async def test_first_failure_no_additional_browser_reads(self):
        for mode,reason,n in [
            ('untrusted','panel.identity/trusted',0),
            ('missing_lock','panel.identity/matches_lock',0),
            ('extra','panel.identity/extra_pages',0),
            ('early','panel.pre_scan/at_seal',0),
            ('settled','panel.pre_scan/after_settle',1),
            ('suffix','panel.pre_scan/suffix_changed',1),
            ('absent','unresolved',1),
            ('route','panel.pre_fill/base_changed',1),
            ('tab','panel.pre_fill/few_pages',1),
            ('panel','panel.pre_fill/same_panel_url',1),
            ('late','panel.pre_fill/before_fill',2),
            ('no_action',None,1)
        ]:
            with self.subTest(mode=mode):
                row,reads=await self.exercise(mode)
                self.assertEqual(panel_label(row),reason)
                self.assertEqual(reads,n)
                if mode=='no_action':
                    self.assertEqual(row['status'],'no_fill_action')

    async def test_diagnostic_failure_cannot_dispatch(self):
        with patch.object(p,'stopped',side_effect=RuntimeError('sensitive')):
            row,_=await self.exercise('late')
        self.assertEqual(row['status'],'guard_failure')
        self.assertEqual(panel_label(row),'unresolved')
        self.assertNotIn('sensitive',str(row))

    def test_inconsistent_diagnostics(self):
        raw=dict(status='guard_failure',stop=dict(stage='panel.pre_scan',reason='after_settle'))
        for change in [dict(status='ran'),dict(status='changed_page'),dict(started=True),dict(scanMs=2),
                       dict(stop={**raw['stop'],'extra':'x'}),dict(stop={'stage':'unknown','reason':'error'})]:
            with self.assertRaises(ValueError):
                panel_label(raw|change)
        self.assertEqual(panel_label(dict(status='guard_failure')),'missing')
        for value in [False,None,'0',0.0,[],1,-1]:
            self.assertFalse(p.verified_zero(value))


if __name__=='__main__':
    unittest.main()
