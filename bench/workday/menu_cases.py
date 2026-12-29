"""Offline Workday menu contracts. Exercise the adapter directly in a browser."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "results" / "workday" / "menu-cases.json"
URL = "https://fieldwork-fixture.wd0.myworkdayjobs.com/adapter-state"
EXPECTED = {
    "static-chip": True,
    "two-static-chips": True,
    "existing-popup": False,
    "unrelated-popup": False,
    "missing-owner": False,
    "owner-changed": False,
    "edited": False,
    "disabled-option": False,
    "cancelled": False,
}
HTML = """<!doctype html><form>
<label for="address--countryRegion">State</label>
<button id="address--countryRegion" type="button" aria-haspopup="listbox">Select One</button>
<ul data-automation-id="selectedItemList" aria-label="items selected" role="listbox">
<li data-automation-id="selectedItem" role="option">United States of America (+1)</li>
</ul>
<button type="submit">Continue</button></form>"""
EXERCISE = r"""async scenario=>{
    const e=document.querySelector('button'),chips=document.querySelector('ul');
    let clicks=[], submits=0,opened=0;
    const token={url:location.href,cancelled:false};
    document.addEventListener('submit',ev=>{ev.preventDefault();submits++});
    document.addEventListener('click',ev=>{
        const el=ev.target.closest('[role=option]');
        if(el)clicks.push([el.parentElement.id,el.innerText]);
    },true);
    if(scenario==='two-static-chips'){
        const clone=chips.cloneNode(true);
        clone.firstElementChild.textContent='Massachusetts';
        document.body.append(clone);
    }
    const divert=()=>{
        const menu=document.createElement('ul');
        menu.setAttribute('role','listbox');
        menu.id='unrelated';
        menu.innerHTML='<li role=option>Massachusetts</li>';
        document.body.append(menu);
    };
    if(scenario==='existing-popup')divert();
    e.addEventListener('click',()=>{
        opened++;
        const menu=document.createElement('ul');
        menu.setAttribute('role','listbox');
        menu.id='actual-menu';
        menu.innerHTML='<li role=option>Select One</li><li role=option>Maine</li><li role=option>Massachusetts</li>';
        const option=menu.lastElementChild;
        option.onclick=()=>{
            e.textContent=option.textContent;
            e.removeAttribute('aria-expanded');
            menu.remove();
        };
        e.setAttribute('aria-expanded','true');
        if(scenario!=='missing-owner')e.setAttribute('aria-controls',menu.id);
        if(scenario==='disabled-option')option.setAttribute('aria-disabled','true');
        if(scenario==='unrelated-popup')divert();
        if(scenario==='owner-changed')setTimeout(()=>e.setAttribute('aria-controls','other'),65);
        if(scenario==='edited')setTimeout(()=>e.textContent='Maine',65);
        if(scenario==='cancelled')setTimeout(()=>token.cancelled=true,65);
        document.body.append(menu);
    });
    const field={e,key:'state',value:'Massachusetts'};
    const attempts=await FWWorkday.write(field,token,()=>e.isConnected);
    return {opened,clicks,submits,attempts,verified:FWWorkday.verified(field),state:e.innerText,chip:chips.innerText};
}"""


def verify(report, *, archived=True):
    assert list(report["cases"]) == list(EXPECTED)
    if archived:
        expected = json.loads((HERE / "patch.json").read_text())["source"]
        assert report["source"] == {key: expected[key] for key in ("policy.js", "workday.js")}
    for case, ok in EXPECTED.items():
        assert report["cases"][case] == {
            "opened": int(case != "existing-popup"),
            "clicks": [["actual-menu", "Massachusetts"]] if ok else [],
            "submits": 0,
            "attempts": ok,
            "verified": ok,
            "state": "Massachusetts"
            if ok
            else ("Maine" if case == "edited" else "Select One"),
            "chip": "United States of America (+1)",
        }, (case, report["cases"][case])
    print(len(EXPECTED), "offline menu cases verified")


async def main(ext):
    scripts = {name: (ext / name).read_text() for name in ("policy.js", "workday.js")}
    result = {
        "scope": "Direct adapter UI contract tests. No employer application loaded.",
        "source": {
            name: hashlib.sha256(code.encode()).hexdigest() for name, code in scripts.items()
        },
        "cases": {},
    }
    async with async_playwright() as pw:
        opts = (
            {"executable_path": os.environ["CHROMIUM_PATH"]}
            if os.getenv("CHROMIUM_PATH")
            else {"channel": "chromium"}
        )
        browser = await pw.chromium.launch(**opts, headless=True)
        try:
            ctx = await browser.new_context(service_workers="block", offline=True)
            await ctx.route(
                "**/*",
                lambda r: r.fulfill(body=HTML, content_type="text/html")
                if r.request.url == URL and r.request.method == "GET"
                else r.abort(),
            )
            page = await ctx.new_page()
            result["browser"] = browser.version
            for case in EXPECTED:
                await page.goto(URL)
                for code in scripts.values():
                    await page.evaluate(code)
                result["cases"][case] = await page.evaluate(EXERCISE, case)
        finally:
            await browser.close()
    verify(result, archived=False)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", action="store_true")
    p.add_argument("--extension", type=Path, default=ROOT / "extension")
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    if args.run:
        report = asyncio.run(main(args.extension))
        if args.save:
            with args.save.open("x") as stream:
                stream.write(json.dumps(report, indent=2) + "\n")
    else:
        verify(json.loads(OUT.read_text()))
