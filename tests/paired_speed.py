"""Alternate two installed extensions on each untouched fixture, one active trial at a time."""
from pathlib import Path
import json, tempfile, sys, asyncio, shutil, zipfile, statistics, os, time, math, random
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench/controlled'))
import evaluate as ev
OLD='0.1.1'
NEW='0.2.4'
def stats(values):
    return {'n':len(values),'p50':statistics.median(values),'p95':sorted(values)[math.ceil(len(values)*.95)-1]}
async def run(dest):
    lock=json.loads(ev.POLICY.read_text())
    assert ev.fingerprint()==lock['locked']
    cases=ev.suite('dev')+ev.suite('holdout')
    record=dict(protocol='Strict fixture pass and worker time, AB then BA by case index. Fresh HTML per run, no egress.',started=ev.timestamp(),
        fixtures=lock,versions={},loadAtStart=os.getloadavg(),pairs=[])
    with tempfile.TemporaryDirectory() as d:
        async with ev.async_playwright() as pw:
            actors={}
            try:
                for v in (OLD,NEW):
                    root=Path(d)/v;root.mkdir()
                    ext=root/'extension'
                    if v==OLD:
                        with zipfile.ZipFile(ROOT/'versions'/f'{v}.zip') as z:z.extractall(root)
                    else:shutil.copytree(ev.EXT,ext)
                    mp=ext/'manifest.json'
                    manifest=json.loads(mp.read_text())
                    assert manifest['version']==v
                    record['versions'][v]={str(p.relative_to(ext)):ev.digest(p) for p in sorted(ext.rglob('*')) if p.is_file()}
                    manifest['optional_host_permissions'].remove(ev.AUTH)
                    manifest['host_permissions']=[ev.AUTH]
                    mp.write_text(json.dumps(manifest))
                    ctx=await pw.chromium.launch_persistent_context(str(root/'profile'),channel='chromium',headless=True,
                        ignore_default_args=['--disable-extensions'],args=['--disable-background-timer-throttling',
                        '--disable-renderer-backgrounding',f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
                    await ctx.set_offline(True)
                    if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=24000)
                    actors[v]=(ctx,ctx.service_workers[0])
                    record['browser']=ctx.browser.version
                for i,c in enumerate(cases):
                    pair={}
                    for v in [(OLD,NEW),(NEW,OLD)][i%2]:
                        pair[v]=await ev.one(*actors[v],c,ev.URL+str(i))
                    record['pairs'].append(pair)
                    print(c['case'],[(v,pair[v]['elapsed_ms'],pair[v]['complete']) for v in pair],flush=True)
            finally:
                for ctx,_ in actors.values():await ctx.close()
    assert ev.fingerprint()==lock['locked']
    record['end']=ev.timestamp()
    record['summary']={v:ev.summary([p[v] for p in record['pairs']]) for v in actors}
    paired=[p for p in record['pairs'] if all(p[v]['elapsed_ms'] for v in actors)]
    both=[p for p in paired if all(p[v]['complete'] for v in actors)]
    def delta(ps):
        diff=[p[OLD]['elapsed_ms']-p[NEW]['elapsed_ms'] for p in ps]
        ratios=[1-p[NEW]['elapsed_ms']/p[OLD]['elapsed_ms'] for p in ps]
        return dict(n=len(ps),milliseconds={v:stats([p[v]['elapsed_ms'] for p in ps]) for v in actors},
            faster=sum(d>0 for d in diff),ties=diff.count(0),medianMsSaved=statistics.median(diff),
            medianRelativeReduction=statistics.median(ratios))
    record.update(matched=delta(paired),bothStrict=delta(both))
    dest.parent.mkdir(parents=True,exist_ok=True)
    with open(dest,'x') as out:json.dump(record,out,indent=1)
    print(record['matched'],flush=True)
if __name__=='__main__':asyncio.run(run(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'results/speed/release.json'))
