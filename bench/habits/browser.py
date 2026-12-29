"""Exercise the packaged application panel offline and collect page observations."""
from __future__ import annotations

import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from time import monotonic_ns
from zipfile import ZipFile

from playwright.async_api import async_playwright, expect

if __package__:
    from . import protocol as p
    from .verify import check, summarize, verify
else:
    import protocol as p
    from verify import check, summarize, verify


# Count trusted browser gestures. A URL insertion is one ready-made text
# expansion, avoiding any charge for clipboard preparation or for its length.
PANEL_AUDIT = """() => {
 window.habitActions = [];
 const listen = e => {
   if (!e.isTrusted) return;
   const el = e.target.closest('button, summary, input, select') || e.target;
   let target = el.id || el.dataset.action?.split(':')[0] || el.localName;
   if(el.matches('summary'))target='open';
   if(el.matches('[data-link]'))target='link';
   if(el.matches('[data-auto]'))target='auto';
   const heading = el.closest('article')?.querySelector('h3')?.textContent;
   const action = e.type==='pointerdown'?'pointer':'key:'+e.key;
   window.habitActions.push(action+':'+target+(heading?':'+heading:''));
 };
 for(const type of ['pointerdown','keydown'])document.addEventListener(type,listen,true);
}"""

FORM_AUDIT = """() => {
 window.evidence = {actions:[],writes:[],submits:0,submit_clicks:0};
 const value = el => el.type==='checkbox' ? el.checked : el.value;
 document.addEventListener('pointerdown',e=>{
   if(e.isTrusted)evidence.actions.push('pointer:'+e.target.id)
 }, true);
 document.addEventListener('keydown',e=>{
   if(e.isTrusted)evidence.actions.push('key:'+e.key+':'+e.target.id)
 }, true);
 document.addEventListener('input',e=>{
   evidence.writes.push({id:e.target.id,value:value(e.target),trusted:e.isTrusted});
   if(e.isTrusted && e.target.type==='url')evidence.actions.push('insert:'+e.target.id)
 }, true);
 document.addEventListener('submit',e=>{e.preventDefault();evidence.submits++},true);
 document.addEventListener('click',e=>{
   if(e.target.closest('[type=submit]'))evidence.submit_clicks++
 },true);
}"""

READ = """() => {
 const fields = [...document.querySelectorAll('form input,form select')];
 const required = fields.filter(f=>f.required);
 return {
   values:Object.fromEntries(fields.map(e=>[e.id,e.type==='checkbox'?e.checked:e.value])),
   required:required.map(e=>e.id),
   valid:required.every(e=>e.validity.valid),
   owner_change:document.querySelector('#showcase')?.getAttribute('aria-describedby')==='explanation' &&
     document.querySelector('#explanation').innerText.includes('reference'),
   ...window.evidence
 };
}"""

PREFERENCES = """async () => {
 const {memory=[],localSuggestions=false}=await chrome.storage.local.get(['memory','localSuggestions']);
 return {saved_links:memory.length,cross_site:localSuggestions};
}"""


async def idle(ui):
    await ui.wait_for_function("""() =>
      !document.querySelector('[data-action=cancel]') && !document.querySelector('#rescan').disabled &&
      document.querySelector('#summary h1') && !document.querySelector('#summary h1').textContent.includes('Checking')
    """)


async def teach(v,ui,app):
    for key in v.slots:
        card = ui.locator("article").filter(has=ui.get_by_role("heading",name=p.LABEL[key],exact=True))
        link = card.locator("[data-link]")
        if v.first_link:
            await card.locator("summary").click()
            await ui.keyboard.press("Tab")
            await expect(link).to_be_focused()
            await ui.keyboard.press(p.SHORTCUT[key])
        await expect(link).to_have_value(p.LINK[key])
        await expect(card.locator("[data-value]")).to_have_value(p.URLS[key])
        await expect(card.locator("[data-remember]")).to_be_checked()
        auto = card.locator("[data-auto]")
        await expect(auto).not_to_be_checked()
        if v.mode=="teach":
            await auto.click()
        button = card.locator('[data-action^="apply:"]')
        await button.scroll_into_view_if_needed()
        await button.click()
        await expect(app.locator("#"+key)).to_have_value(p.URLS[key])
        await idle(ui)


async def manual(v,app):
    for i,key in enumerate(v.slots if v.mode=="manual" else ("showcase",)):
        box = app.locator("#"+key)
        if i:
            await app.keyboard.press("Tab")
        else:
            await box.click()
        await expect(box).to_be_focused()
        await app.keyboard.insert_text(p.MANUAL_EDIT if v.mode=="edit" else p.URLS[key])


async def visit(v,app,ui,panel_url,starting):
    await app.goto(v.url)
    await app.bring_to_front()
    await app.evaluate(FORM_AUDIT)
    if not v.repeat:
        await ui.goto(panel_url)
        await ui.evaluate(PANEL_AUDIT)
        starting.append((await ui.evaluate(PREFERENCES))["saved_links"])
    else:
        await ui.evaluate("window.habitActions.length=0")
        await ui.locator("#rescan").click()
    fill = ui.locator('[data-action=fill]')
    await expect(fill).to_be_enabled()
    await idle(ui)
    before = await app.evaluate(READ)
    if v.mode=="owner":
        # The caption is unchanged. A newly displayed instruction now asks
        # for somebody else's link, invalidating the earlier preview.
        await app.evaluate("""() => {
           document.querySelector('#explanation').textContent='Enter a reference contact’s URL, not your own.';
           document.querySelector('#showcase').setAttribute('aria-describedby','explanation');
        }""")
    if v.mode=="edit":
        await manual(v,app)
    await fill.click()
    await expect(ui.locator('[data-action=undo]')).to_be_visible()
    await idle(ui)
    filled = await app.evaluate(READ)
    if v.mode=="manual":
        await manual(v,app)
    elif v.teaches:
        await teach(v,ui,app)
    elif v.mode=="undo":
        await ui.locator('[data-action=undo]').click()
        await expect(ui.locator('[data-action=fill]')).to_be_visible()
        await idle(ui)
    final = await app.evaluate(READ)
    started = monotonic_ns()
    await app.wait_for_timeout(p.DELAY_MS+20)
    elapsed = (monotonic_ns()-started)//1_000_000
    delayed = await app.evaluate(READ)
    return {
        "arm":v.arm, "name":v.name, "url":app.url,
        "actions":{"app":delayed["actions"],"panel":await ui.evaluate("window.habitActions")},
        "elapsed_check_ms":elapsed, "quiet":final["writes"]==delayed["writes"],
        "values":dict(before=before["values"],fill=filled["values"],
                      final=final["values"],delayed=delayed["values"]),
        **{k:delayed[k] for k in ("required","valid","owner_change","submits","submit_clicks","writes")},
        **await ui.evaluate(PREFERENCES),
    }


async def collect(tmp):
    checksum = sha256(p.ARCHIVE.read_bytes()).hexdigest()
    check(checksum==p.SHA256,"incorrect release archive")
    with ZipFile(p.ARCHIVE) as z:
        z.extractall(tmp)
    ext = tmp/"extension"
    path = ext/"manifest.json"
    manifest = json.loads(path.read_text())
    check(manifest["version"]==p.VERSION,"incorrect version")
    manifest["optional_host_permissions"].remove(p.AUTH)
    manifest["host_permissions"] = [p.AUTH]
    path.write_text(json.dumps(manifest))
    schedule = list(p.visits())
    templates = {v.url:p.fixture(v) for v in schedule}
    served,unexpected,starting,rows = [],[],[],[]

    async def local(route):
        req = route.request
        if req.method=="GET" and req.url in templates:
            served.append(req.url)
            await route.fulfill(body=templates[req.url],content_type="text/html; charset=utf-8")
        else:
            unexpected.append(req.method)
            await route.abort()

    async with async_playwright() as pw:
        context = await pw.chromium.launch_persistent_context(
            str(tmp/"profile"),channel="chromium",headless=True,
            ignore_default_args=["--disable-extensions"],
            args=[f"--disable-extensions-except={ext}",f"--load-extension={ext}",
                  "--disable-background-networking","--no-first-run"],
        )
        try:
            await context.set_offline(True)
            if not context.service_workers:
                await context.wait_for_event("serviceworker",timeout=25000)
            worker = next(x for x in context.service_workers if x.url.startswith("chrome-extension://"))
            panel_url = worker.url.rsplit("/",1)[0]+"/panel.html"
            await worker.evaluate("async profile=>chrome.storage.local.set({profile})",p.PROFILE)
            ui = await context.new_page()
            await ui.set_viewport_size({"width":400, "height":1040})
            app = await context.new_page()
            await app.route("**/*",local)
            ui.set_default_timeout(6500)
            app.set_default_timeout(6500)
            expect.set_options(timeout=6000)
            for v in schedule:
                try:
                    row = await visit(v,app,ui,panel_url,starting)
                    rows.append(row)
                    print(v.arm,v.name,row["actions"],flush=True)
                except Exception:
                    print((await ui.locator("body").inner_text())[-1050:],flush=True)
                    print(await ui.evaluate("window.habitActions"),flush=True)
                    raise
            return dict(version=manifest["version"], browser=context.browser.version,
                        archive=checksum, scripts=p.hashes(), offline=True,
                        served=served,unexpected_requests=unexpected,starting_memory=starting,rows=rows)
        finally:
            await context.close()


async def run(target,scratch):
    check(not target.exists(),f"refusing to overwrite {target}")
    scratch.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        os.environ["TMPDIR"] = work
        report = await collect(Path(work))
        try:
            report["summary"] = summarize(report["rows"])
            verify(report)
        except Exception:
            with tempfile.NamedTemporaryFile("w",dir=scratch,prefix="diagnostic-",suffix=".json",delete=False) as f:
                json.dump(report,f,indent=2)
                print("Diagnostic",f.name)
            raise
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open("x") as out:
            json.dump(report,out,indent=2)
            out.write("\n")
    print("Verified",target,report["summary"]["cumulative_actions_avoided"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch",type=Path,required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--trial",type=Path)
    action.add_argument("--record",action="store_true")
    args = parser.parse_args()
    asyncio.run(run(p.RESULT if args.record else args.trial.resolve(),args.scratch.resolve()))
