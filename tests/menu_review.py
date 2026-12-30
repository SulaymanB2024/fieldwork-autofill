"""Greenhouse-like education menus fill, and an unanswered one stays in Review after attach.

The Greenhouse adapter only runs on greenhouse.io, so the made-up pages are served there
by request interception. Nothing leaves the machine.
"""
import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
ORIGIN='https://job-boards.greenhouse.io'
PROFILE=dict(firstName='Jordan',email='jordan@example.invalid',student=True,
             education=[dict(school='Example State University',schoolCountry='United States',
                             degree='Bachelor of Science',major='Economics',endDate='2098-05')])


def combo(key,label,options):
    # The error element is named but absent, and the prompt leaves once typing starts.
    return f'''<div class="select__container"><label id="{key}-label" for="{key}">{label}*</label>
<div class="select__control"><div class="select__value-container"><div class="select__placeholder" id="{key}-hint">Select...</div>
<input id="{key}" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-labelledby="{key}-label"
 aria-describedby="{key}-hint {key}-error" aria-required="true" autocomplete="off" data-options="{options}"></div></div></div>'''


SCRIPT='''<script>for(const input of document.querySelectorAll('[role=combobox]')){
const box=input.closest('.select__value-container');let menu;
const close=()=>{menu?.remove();menu=null;input.setAttribute('aria-expanded','false');input.removeAttribute('aria-controls')};
const open=()=>{close();menu=document.createElement('div');menu.id=input.id+'-listbox';menu.setAttribute('role','listbox');
for(const text of input.dataset.options.split('|')){const o=document.createElement('div');o.setAttribute('role','option');o.textContent=text;
o.onmousedown=e=>e.preventDefault();o.onclick=()=>{const v=document.createElement('div');v.className='select__single-value';
v.textContent=text;box.querySelector('.select__placeholder')?.remove();box.prepend(v);input.value='';close()};menu.append(o)}
input.closest('.select__container').append(menu);input.setAttribute('aria-expanded','true');input.setAttribute('aria-controls',menu.id)};
input.addEventListener('mousedown',open);
input.addEventListener('input',()=>{box.querySelector('.select__placeholder')?.remove();open()});
input.addEventListener('keydown',e=>{if(e.key==='ArrowDown')open();if(e.key==='Escape')close()});
input.addEventListener('blur',()=>{close();input.value=''})}</script>'''


def build(menus):
    return ('<!doctype html><meta charset="utf-8"><form id="application-form">'
            '<div><label for="first_name">First Name*</label><input id="first_name" required></div>'
            '<div><label for="email">Email*</label><input id="email" type="email" required></div>'
            '<div><label for="resume">Resume</label><input id="resume" type="file" accept=".pdf"></div>'
            '<h2>Education</h2>'+menus+'</form>'+SCRIPT)


PAGES={
    'menus':build(combo('school--0','School','Sample College|Example State University')+
                  combo('degree--0','Degree',"Associate's Degree|Bachelor's Degree")),
    # Two campuses match equally, so School has no unique answer.
    'unclear':build(combo('school--0','School','Example State University - East|Example State University - West')),
}


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        ext=Path(tmp)/'ext'; shutil.copytree(EXT,ext)
        manifest=json.loads((ext/'manifest.json').read_text()); manifest['host_permissions']=[ORIGIN+'/*']
        (ext/'manifest.json').write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            context=await pw.chromium.launch_persistent_context(str(Path(tmp)/'browser'),channel='chromium',headless=True,
                ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            worker=context.service_workers[0] if context.service_workers else await context.wait_for_event('serviceworker')
            await worker.evaluate('p=>chrome.storage.local.set({profile:p})',PROFILE)
            panel=worker.url.rsplit('/',1)[0]+'/panel.html'
            ui=await context.new_page()
            await ui.goto(panel); await ui.click('#profileTab')
            await ui.set_input_files('#pdf',{'name':'fixture.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.7'})
            await ui.wait_for_timeout(3000)
            save=ui.locator('button:has-text("Save profile")')
            if await save.count(): await save.first.click(); await ui.wait_for_timeout(1000)
            for name in PAGES:
                page=await context.new_page()
                url=f'{ORIGIN}/zz-synthetic/jobs/{name}'
                async def serve(route):
                    await route.fulfill(body=PAGES[name],content_type='text/html')
                await page.route(ORIGIN+'/**',serve)
                await page.goto(url); await page.bring_to_front(); await ui.goto(panel)
                await ui.locator('[data-action="fill"]').click()
                await expect(page.locator('#first_name')).to_have_value('Jordan',timeout=20000)
                await ui.wait_for_timeout(5000)
                attach=ui.locator('button:has-text("Fill and attach"), button:has-text("Attach to this page")')
                await attach.first.click(); await ui.wait_for_timeout(5000)
                chosen=await page.locator('.select__single-value').all_inner_texts()
                if name=='menus':
                    assert chosen==['Example State University',"Bachelor's Degree"],chosen
                    print('PASS education menus with a vanishing prompt and a missing error element fill')
                else:
                    assert chosen==[],chosen
                    review=await ui.locator('main').inner_text()
                    assert 'Menu needs a unique selection' in review,review
                    print('PASS an unanswered menu stays in Review after attach')
                await page.close()
            await context.close()


asyncio.run(main())
