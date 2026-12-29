"""Exercise the confirmation click path on an intercepted .invalid origin only."""
import argparse
import asyncio
import json
from pathlib import Path
from shutil import copytree
import tempfile
from unittest.mock import patch

from precheck import ROOT,OLD,access,cold,read,require
from pairs import prepare,verify
import panel_trial
import ui

URL='https://fixture.invalid/contact'
PAGE="""<!doctype html><html lang=en><meta charset=utf-8><title>Fixture</title>
<link rel=icon href="data:,"><form>
<label for=given>First name *</label><input id=given type=text required>
<label for=surname>Last name *</label><input id=surname type=text required>
<label for=mail>Email *</label><input id=mail type=email required>
<button type=submit>Submit application</button></form></html>"""


async def load(pg,t,row):
    hits=[]
    async def respond(rt):
        if rt.request.url==URL and rt.request.method=='GET' and not hits:
            hits.append(URL)
            return await rt.fulfill(content_type='text/html',body=PAGE)
        await rt.abort()
    await pg.route('**/*',respond)
    status=await access.load(pg,t,row)
    require(hits==[URL] and status=='application','Fixture routing failed')
    return status


def setup(path,v):
    if v=='dev':
        ext=copytree(ROOT/'extension',path/'extension')
    else:
        ext=prepare(path,v,cold.digest_file(cold.archive(v)))
    f=ext/'manifest.json'
    data=read(f)
    data['host_permissions']=['https://fixture.invalid/*']
    f.write_text(json.dumps(data))
    return ext,data['version']


async def main(candidate):
    t=dict(url=URL,resolved=URL)
    async with access.async_playwright() as pw:
        for item in (OLD,candidate):
            with tempfile.TemporaryDirectory() as tmp:
                work=Path(tmp)
                ext,v=setup(work,item)
                meta=dict(page_id='fixture',version=v,expectedUrl=URL,phase='panel')
                raw=meta|dict(startedUTC=cold.utc())
                match=lambda url:url==URL
                with patch.object(access,'trusted',match),patch.object(panel_trial,'trusted',match), \
                     patch.object(panel_trial,'load',load):
                    await panel_trial.one(pw,work,ext,t,t,raw)
                raw['finishedUTC']=cold.utc()
                require(raw['status']=='ran',str((v,raw['status'],raw.get('conclusion'))))
                verify(raw,meta,'')
                analyzer=ui.isolated(ui.ANALYZER,(OLD,v))
                analyzer._check_record(raw,'fixture',v,meta)
                ui.validate_clocks(analyzer,raw)
                expected=[cold.PERSON[k] for k in ('firstName','lastName','email')]
                require(all(not m['value'] for m in raw['before']) and
                        all([m['value'] for m in raw[p]]==expected for p in ('early','after')),
                        'Incorrect or unstable contact values')
                require(raw['audit']['allowedCities']==raw['audit']['allowedEducation']==0,'Unexpected lookup')
                print('Verified',item,'panel end state and independent readbacks.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',choices=('dev','0.3.3'),default='dev')
    asyncio.run(main(p.parse_args().candidate))
