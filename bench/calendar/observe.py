"""Inspect the empty graduation control only. No extension, focus, typing, file or submit."""
import argparse
import asyncio
from pathlib import Path
import sys
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'bench/scale'))
from run import read, dump, digest_file, OPTIONS, GUARD, PANEL, partition, load
from study import frozen

IDS=('SA012','SA065')
SIGNALS=r"""()=>{
  const labels=[...document.querySelectorAll('.ashby-application-form-question-title')].filter(e=>
     /^(?:expected graduation date|when is your anticipated degree completion date)[?* ]*$/i.test(e.innerText.trim()));
  if(labels.length!==1)return {observed:false};
  const row=labels[0].closest('.ashby-application-form-field-entry');
  const inputs=row?.querySelectorAll('input:not([type=hidden])')||[];
  if(inputs.length!==1||inputs[0].value)return {observed:false};
  const e=inputs[0];
  const mask=s=>String(s||'').replace(/[^MDYmdy0-9./ -]/g,'').slice(0,20);
  const hints=el=>[...el.classList].flatMap(s=>s.match(/date[_-]?(?:input|field|picker|mask|control|entry|time)?|calendar|day[_-]?picker|flatpickr|month|year/gi)||[]);
  const ancestors=[];
  for(let box=e;box&&box!==row;box=box.parentElement)ancestors.push(hints(box));
  return {observed:true,type:e.type,role:e.getAttribute('role'),mode:e.inputMode,
    hasPopup:e.getAttribute('aria-haspopup'),placeholderMask:mask(e.placeholder),titleMask:mask(e.title),
    placeholderLength:e.placeholder.length,patternLength:e.pattern.length,maxLength:e.maxLength,
    dateTokens:ancestors,hasDescription:e.hasAttribute('aria-describedby'),hasCalendarButton:
    !!row.querySelector('[aria-haspopup=dialog],button[aria-label*="calendar" i],[role=grid],button[title*="date" i]'),
    dataHints:e.getAttributeNames().filter(s=>s.startsWith('data-')&&/calendar|picker|date|mask/.test(s))};
}"""


async def observe(browser,t,public_load):
    ctx=await browser.new_context(service_workers='block',accept_downloads=False,
                                  viewport={'width':1440,'height':1040})
    sealed=limited=False
    async def route(rt):
        req=rt.request
        if sealed or limited or req.resource_type in ('image','media','font'):
            return await rt.abort()
        if req.resource_type=='document' and (req.method!='GET' or req.url!=t['url']):
            return await rt.abort()
        # Optional public-page hydration. No extension, user data, focus or input.
        if req.method!='GET':
            if not public_load or req.method!='POST' or req.resource_type not in ('xhr','fetch'):
                return await rt.abort()
            try:
                from urllib.parse import urlsplit
                url=urlsplit(req.url)
                body=req.post_data_json
                ok=(url.scheme=='https' and url.netloc=='jobs.ashbyhq.com' and
                    url.path=='/api/non-user-graphql' and req.redirected_from is None and
                    isinstance(body,dict) and body.get('query','').lstrip().startswith('query '))
            except Exception:
                ok=False
            if not ok:return await rt.abort()
        await rt.continue_()
    def status(r):
        nonlocal limited
        if r.status==429:
            limited=True
    try:
        await ctx.add_init_script(GUARD)
        await ctx.route('**/*',route)
        await ctx.route_web_socket('**/*',lambda socket:socket.close())
        ctx.on('response',status)
        pg=await ctx.new_page()
        opened=await load(pg,t,{})
        sealed=True
        await ctx.set_offline(True)
        ok=opened=='application' and not limited and pg.url==t['url'] and len(ctx.pages)==1
        signals=await pg.evaluate(SIGNALS) if ok else None
        guard=await pg.evaluate('()=>window.testBlockedSubmissions') if ok else None
        if ok:
            assert guard==0 and not await pg.evaluate('navigator.onLine')
        return dict(page_id=t['page_id'],partition=partition(t),status=opened,limited=limited,
                    signals=signals,guard=guard)
    finally:
        await ctx.close()


async def run(path,public_load):
    if not __debug__ or path.exists():
        raise ValueError('Use normal Python and a fresh path')
    _,keys=frozen(True)
    cases=[t for t in PANEL if partition(t)=='dev' and t['page_id'] in IDS]
    assert len(cases)==2
    for t in cases:
        assert any(q['key']=='expectedGraduation' and q['type']=='text' and not q['combo']
                   for q in keys[t['page_id']])
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chromium',headless=True,args=OPTIONS)
        try:
            rows=[]
            for t in cases:
                r=await observe(browser,t,public_load)
                rows.append(r)
                print(r,flush=True)
                if r['limited']:
                    break
            dump(path,dict(script=digest_file(Path(__file__)),browser=browser.version,
                           publicLoad=public_load,extension=False,enteredData=False,observations=rows))
        finally:
            await browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--public-load',action='store_true')
    args=parser.parse_args()
    asyncio.run(run(args.out,args.public_load))
