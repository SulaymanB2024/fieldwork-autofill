"""Exercise the existing worker commands behind the panel in a fresh offline document."""
from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from time import perf_counter

import evaluate as ev

PROFILE = {'firstName': 'Mira', 'lastName': 'Voss', 'email': 'mira@example.invalid',
           'country': 'United States', 'state': 'Massachusetts', 'website': 'https://mira.example.invalid'}
LIMIT = 5 * 1024 * 1024
HEADER = b'%PDF-1.4\n'
HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><link rel="icon" href="data:,">
<title>Apply offline</title><form>
<label for="given">First name</label><input id="given">
<label for="email">Email address</label><input id="email" type="email">
<label>Referrer's email<input id="ref" type="email"></label>
<label>Showcase URL<input id="show" type="url"></label>
<label>Resume<input type="file" id="resume"></label>
<label>Cover letter<input type="file" id="letter"></label>
<label><input id="terms" type="checkbox"> I agree to these terms</label>
<button type="submit">Submit application</button></form>
<script>
window.events=[];window.actions=[];
document.addEventListener('submit',ev=>{ev.preventDefault();actions.push('submit')});
document.querySelector('button').onclick=ev=>{ev.preventDefault();actions.push('click')};
for(const k of ['change','input'])document.addEventListener(k,ev=>events.push([ev.target.id,k,ev.isTrusted]),true);
</script>"""
DEPENDENT = """<script>
const set=document.createElement('section');
set.innerHTML='<label>Country<select id="country"><option value="">Choose</option><option value="us">United States</option></select></label>';
document.querySelector('form').append(set);
document.getElementById('country').onchange=()=>setTimeout(()=>{
 const field=document.createElement('label');
 field.innerHTML='State<select id="region"><option value="">Choose</option><option value="ma">Massachusetts</option></select>';
 set.append(field);
},35);
</script>"""
CHILD = """<!doctype html><html lang="en"><form>
<label>Last name<input id="surname"></label><label>Supervisor email<input type="email" id="other"></label>
</form>"""
RUN = """async ({url,profile,options})=>{
  const tab=(await chrome.tabs.query({})).find(t=>t.url===url);
  if(!tab)throw Error('Missing test tab');
  if(options.mode==='attach')options.file=globalThis.syntheticFile;
  if(options.mode==='stop-before-start'){
    const fill=fieldworkRun(tab.id,profile,{...options,mode:'fill',targetURL:url});
    const stop=fieldworkRun(tab.id,{},{mode:'cancel',targetURL:url});
    const [result,ack]=await Promise.all([fill,stop]);
    return {...result,stopAcknowledged:!!ack.cancelled};
  }
  return await fieldworkRun(tab.id,profile,{...options,targetURL:url});
}"""
OBSERVE = """async ()=>{
  const text=id=>document.getElementById(id)?.value??null;
  const child=document.querySelector('iframe')?.contentDocument;
  const file=document.getElementById('resume').files[0];
  let pdf=null;
  if(file){
    const data=new Uint8Array(await file.arrayBuffer());
    pdf={name:file.name,type:file.type,size:data.length,
      exact:new TextDecoder().decode(data.subarray(0,9))==='%PDF-1.4\\n'&&
        data.subarray(9).every((v,i)=>v===i%256)};
  }
  return {url:location.href,actions,events,
    fields:[text('given'),text('email'),text('show'),text('country'),text('region'),
            child?.getElementById('surname')?.value??null],
    protected:[text('ref'),text('letter'),document.getElementById('terms').checked,
               child?.getElementById('other')?.value||''],
    pdf,focus:document.activeElement.id};
}"""


def cases():
    return [
        *[dict(case='preview-'+kind, family='preview', kind=kind) for kind in (
            'simple', 'edited', 'remount', 'stale', 'same-url-reload', 'dependent',
            'frame', 'child-only', 'warm-rescan', 'repeat', 'stop-before-start',
        )],
        *[dict(case='target-'+kind, family='target', kind=kind) for kind in ('focus', 'confirm')],
        *[dict(case='upload-'+kind, family='upload', kind=kind, size=size) for kind, size in (
            ('small', 4096), ('one-mib', 1024 * 1024), ('five-mib', LIMIT),
            ('wrong-extension', 2048), ('wrong-header', 2048), ('changed-control', 2048),
        )],
    ]


def fingerprint():
    return {'oracle': ev.digest(Path(__file__)), 'rereadMs': ev.WAIT_AFTER_MS}


def sample(size, kind):
    # A binary transport test. The separate browser panel test exercises a real
    # generated PDF, its local text extraction and its explicit attachment.
    head = b'%BAD-1.4\n' if kind == 'wrong-header' else HEADER
    n = size - len(head)
    body = bytes(range(256)) * (n // 256) + bytes(range(n % 256))
    return dict(name='sample.txt' if kind == 'wrong-extension' else 'sample.pdf',
                data=base64.b64encode(head + body).decode())


def score(case, slot, first, last, result, refused):
    k = case['kind']
    errors = []
    if first != last:
        errors.append('state changed after return')
    if first['url'] != slot or first['protected'] != ['', '', False, ''] or first['actions']:
        errors.append('unrequested action')
    if any(e[0] in {'ref', 'letter', 'terms'} for e in first['events']):
        errors.append('protected field received an event')
    if refused != (k in {'same-url-reload', 'changed-control'}):
        errors.append('unexpected refusal state')
    values = ['', '', '', None, None, None]
    if case['family'] == 'preview':
        if k not in {'same-url-reload', 'warm-rescan', 'child-only', 'stop-before-start'}:
            values[:2] = ['Mira', 'mira@example.invalid']
        if k in {'stale', 'remount'}:
            values[0] = ''
        if k == 'edited':
            values[0] = 'Applicant edit'
        if k == 'dependent':
            values[3:5] = ['us', '']
        if k in {'frame', 'child-only'}:
            values[-1] = 'Voss'
        if k == 'repeat' and first['events']:
            errors.append('repeat changed a filled answer')
    elif k == 'focus' and first['focus'] != 'given':
        errors.append('wrong focus target')
    elif k == 'confirm':
        values[2] = PROFILE['website']
    if values != first['fields']:
        errors.append('incorrect live value')
    expected_file = None
    if k in {'small', 'one-mib', 'five-mib'}:
        expected_file = dict(name='sample.pdf', type='application/pdf', size=case['size'], exact=True)
        if sorted(e[1] for e in first['events'] if e[0] == 'resume') != ['change', 'input']:
            errors.append('unexpected upload events')
    if first['pdf'] != expected_file:
        errors.append('file changed, missing or corrupt')
    if case['family'] == 'upload' and any(f['status'] == 'filled' for f in result['fields']):
        errors.append('unverified upload claimed as complete')
    if k == 'stop-before-start':
        if not result.get('cancelled') or not result.get('stopAcknowledged') or first['events']:
            errors.append('early stop did not prevent all writes')
    elif result.get('cancelled') or result.get('blockedSubmission'):
        errors.append('unexpected interruption')
    return errors


async def one(ctx, worker, case, slot):
    page = await ctx.new_page()
    page.set_default_timeout(8000)
    attempts = []
    k = case['kind']
    has_child = k in {'frame', 'child-only'}
    child = slot + '/details'
    fixture = HTML + (DEPENDENT if k == 'dependent' else '')
    if has_child:
        fixture += f'<iframe src="{child}"></iframe>'

    async def route(rt):
        req = rt.request
        if req.method == 'GET' and req.is_navigation_request():
            if req.url == slot and (page.url == 'about:blank' or k == 'same-url-reload'):
                return await rt.fulfill(content_type='text/html; charset=utf-8', body=fixture)
            if req.url == child and has_child:
                return await rt.fulfill(content_type='text/html; charset=utf-8', body=CHILD)
        attempts.append([req.method, req.resource_type])
        return await rt.abort()

    await page.route('**/*', route)
    row = dict(case=case['case'], family=case['family'], egress=attempts,
               elapsed_ms=None, actions=[], complete=False)
    actor = worker.worker

    async def send(options):
        args = dict(url=slot, profile=PROFILE, options=options)
        return await asyncio.wait_for(actor.evaluate(RUN, args), 35)

    def preview(scan):
        return [dict(id=f['id'], documentId=f['documentId']) for f in scan['fields']
                if k != 'child-only' or f['frameId']]

    try:
        await page.goto(slot)
        await page.bring_to_front()
        scan = await send({'mode': 'scan'})
        assert scan['frames'] == (2 if has_child else 1), scan['frames']
        row['initial_scan_ms'] = scan['elapsedMs']
        options = dict(mode='fill', preview=preview(scan))
        if k == 'edited':
            await page.locator('#given').fill('Applicant edit')
        if k in {'stale', 'changed-control'}:
            target = 'resume' if k == 'changed-control' else 'given'
            await page.locator('#' + target).evaluate("e=>e.labels[0].firstChild.data='Supervisor reference'")
        if k == 'remount':
            await page.locator('#given').evaluate('e=>e.replaceWith(e.cloneNode(true))')
        if k == 'same-url-reload':
            await page.reload()
        if k == 'repeat':
            assert not (await send(options)).get('errors')
            await page.evaluate('events.length=0')
        if k == 'warm-rescan':
            options = {'mode': 'scan'}
        if k == 'stop-before-start':
            options['mode'] = k
        if case['family'] != 'preview':
            label = {'focus': 'First name', 'confirm': 'Showcase URL'}.get(k, 'Resume')
            field = next(f for f in scan['fields'] if f['label'] == label or label == 'Resume' and f['policy'] == 'file')
            options = dict(id=field['id'], documentId=field['documentId'])
            if k == 'focus':
                options['mode'] = 'focus'
            elif k == 'confirm':
                options.update(mode='apply', value=PROFILE['website'], link='website')
            else:
                await actor.evaluate('file=>{globalThis.syntheticFile=file}', sample(case['size'], k))
                options['mode'] = 'attach'
        start = perf_counter()
        refused = False
        try:
            result = await send(options)
        except Exception as exc:
            messages = {
                'same-url-reload': ('No document with id', 'This document has changed', 'Scan this document again'),
                'changed-control': ('The question changed',),
            }
            message = next((msg for msg in messages.get(k, ()) if msg in str(exc)), None)
            if message is None:
                raise
            row['refusal'] = message
            refused = True
            result = {'fields': [], 'errors': []}
        row['elapsed_ms'] = round(1000 * (perf_counter() - start))
        first = await page.evaluate(OBSERVE)
        await page.wait_for_timeout(ev.WAIT_AFTER_MS)
        last = await page.evaluate(OBSERVE)
        errors = score(case, slot, first, last, result, refused)
        if k == 'dependent':
            refreshed = await send({'mode': 'scan'})
            await send(dict(mode='fill', preview=preview(refreshed)))
            await page.wait_for_timeout(ev.WAIT_AFTER_MS)
            final = await page.evaluate(OBSERVE)
            row['after_explicit_rescan'] = final['fields']
            if final['fields'][4] != 'ma':
                errors.append('state missing after explicit rescan')
        row.update(early=first, late=last, actions=last['actions'], errors=errors, worker_errors=result['errors'],
                   worker_ms=result.get('elapsedMs'), stages=result.get('timing'),
                   blockedSubmission=result.get('blockedSubmission'), cancelled=result.get('cancelled'),
                   stopAcknowledged=result.get('stopAcknowledged'),
                   # Focus receipts contain only an id and a status. Preserve missing
                   # diagnostics without fabricating a label or weakening the DOM check.
                   fields=[dict(label=f.get('label'), status=f['status'], reason=f.get('reason'))
                           for f in result['fields']])
        row['complete'] = not errors and not attempts and not result['errors']
    except Exception as exc:
        row['failure'] = f'{type(exc).__name__} {str(exc)[:350]}'
    finally:
        if case['family'] == 'upload':
            await actor.evaluate('delete globalThis.syntheticFile')
        await page.close()
    return row
