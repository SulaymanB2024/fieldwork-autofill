"""One offline MV3 fixture with independent DOM assertions. No employer is contacted."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[2]
URL = "http://localhost/application/academic"
PROFILE = {
    "student": True,
    "expectedGraduation": "2028-05",
    "degreeLevel": "Bachelor's",
    "phone": "+1 (202) 555-0148",
    "phoneCode": "+1",
    "education": [{
        "school": "Example University", "major": "Computer Science",
        "degree": "Bachelor of Science", "endDate": "2028-05",
        "gpa": "3.8", "gpaScale": "4.0",
    }],
}
HTML = """<!doctype html><html lang=en><meta charset=utf-8>
<style>label, fieldset { display:block; margin:4px } [role=option] { padding:4px }</style>
<form>
<label>When is your anticipated degree completion date?<input id=completion></label>
<label>Which university/college do you attend?<input id=school></label>
<label>Phone<input type=number id=phone></label>
<label>Expected graduation year<select id=gradYear>
<option value="">Choose</option><option value=y9>2029</option><option value=y8>2028</option>
</select></label>
<label>What is your degree level?<select id=level>
<option value="">Choose</option><option value=m>Master’s Degree</option><option value=b>Bachelor’s Degree</option>
</select></label>
<label>Major<select id=major>
<option value="">Choose</option><option value=ce>Computer Engineering</option><option value=cs>Computer Science</option>
</select></label>
<label>GPA<select id=grade>
<option value="">Choose</option><option value=high>3.50–4.00</option><option value=low>0.0–3.49</option>
</select></label>
<fieldset><legend>Are you currently enrolled in an academic institution?</legend>
<label><input type=radio name=student value=negative>No</label>
<label><input type=radio name=student value=affirmative>Yes</label></fieldset>
<label>Expected graduation month and year
<input id=dateMenu role=combobox aria-expanded=false aria-controls=dates></label>
<div role=listbox id=dates hidden>
<div role=option data-value=late>June 2028</div><div role=option data-value=correct>May 2028</div></div>
<label>GPA on a 4.0 scale<input role=combobox id=gradeMenu aria-expanded=false aria-controls=grades></label>
<div role=listbox id=grades hidden>
<div role=option data-value=lower>Under 3.50</div><div role=option data-value=upper>3.50 or higher</div></div>
<div role=listbox id=unrelated><div role=option data-value=decoy>May 2028</div></div>
<label>GPA on a 10-point scale<input id=wrongScale></label>
<label>What is your cumulative GPA?<select id=overlap>
<option value="">Choose</option><option value=a>3.50–3.80</option><option value=b>3.80–4.00</option>
</select></label>
<label>When is your anticipated degree conferral date?<input id=conferral></label>
<label>Degree and major<input id=combined></label>
<label>University<select id=campus>
<option value="">Choose</option><option value=e>Example University – East</option>
<option value=w>Example University – West</option></select></label>
<fieldset><legend>Are you currently enrolled in a degree program at a registered college or university?</legend>
<label><input type=radio name=registered value=yes>Yes</label>
<label><input type=radio name=registered value=no>No</label></fieldset>
<label>GPA<input id=existing value=3.6></label>
<label>Grade point average<input id=manual></label>
<label for=stale id=staleLabel>Graduation year</label><input type=number id=stale>
</form>
<script>
window.audit={submit:0,decoy:0,committed:{}};
document.querySelector('form').addEventListener('submit',event=>{
 event.preventDefault();
 audit.submit++;
});
document.querySelector('#unrelated').addEventListener('click',()=>audit.decoy++);
for(const field of document.querySelectorAll('[role=combobox]')){
 const box=document.getElementById(field.getAttribute('aria-controls'));
 field.addEventListener('focus',()=>{
   box.hidden=false;
   field.setAttribute('aria-expanded','true');
 });
 box.addEventListener('click',event=>{
   const option=event.target.closest('[role=option]');
   if(!option)return;
   field.value=option.innerText;
   audit.committed[field.id]=option.dataset.value;
   field.setAttribute('aria-expanded','false');
   box.hidden=true;
   field.dispatchEvent(new Event('change',{bubbles:true}));
 });
}
</script></html>"""
EXPECTED = {
    "completion": "2028-05", "school": "Example University", "phone": "12025550148",
    "gradYear": "y8", "level": "b", "major": "cs", "grade": "high",
    "student": "affirmative", "dateMenu": "May 2028", "gradeMenu": "3.50 or higher",
    "wrongScale": "", "overlap": "", "conferral": "", "combined": "", "campus": "",
    "registered": "", "existing": "3.6", "manual": "3.70", "stale": "",
}
READ = """() => {
 const form=document.querySelector('form');
 const fields=Object.fromEntries([...form.elements].filter(e=>e.id).map(e=>[e.id,e.value]));
 for(const name of ['student','registered'])fields[name]=form.elements.namedItem(name).value;
 return {fields,audit:window.audit};
}"""
RUN = """async ({url,profile,options})=>{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(tab.url!==url) throw Error('Expected an offline fixture');
 return await globalThis.fieldworkRun(tab.id,profile,{...options,targetURL:url});
}"""


async def main(write):
    blocked = []
    with tempfile.TemporaryDirectory() as tmp:
        ext = Path(tmp) / "extension"
        shutil.copytree(ROOT / "extension", ext)
        sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ext.glob("*.js"))}
        manifest = json.loads((ext / "manifest.json").read_text())
        manifest["host_permissions"] = ["http://localhost/*"]
        (ext / "manifest.json").write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(
                str(Path(tmp) / "profile"), channel="chromium", headless=True,
                ignore_default_args=["--disable-extensions"],
                args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}"],
            )
            try:
                await ctx.set_offline(True)
                worker = ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event(
                    "serviceworker", timeout=60000
                )
                page = ctx.pages[0] if ctx.pages else await ctx.new_page()

                async def intercept(route):
                    if route.request.url == URL and route.request.method == "GET":
                        await route.fulfill(content_type="text/html; charset=utf-8",body=HTML)
                    else:
                        blocked.append(route.request.method)
                        await route.abort()

                async def command(mode,**kwargs):
                    return await worker.evaluate(RUN, {
                        "url":URL,"profile":PROFILE,"options":{"mode":mode,**kwargs}
                    })

                await page.route("**/*",intercept)
                await page.goto(URL)
                await page.bring_to_front()
                scanned = await command("scan")
                preview = [{k: f[k] for k in ("documentId","id")} for f in scanned["fields"]]
                await page.locator("#manual").fill("3.70")
                await page.locator("#staleLabel").evaluate("el=>el.textContent='Graduation and eligibility'")
                filled = await command("fill",preview=preview)
                after = await page.evaluate(READ)
                await page.locator("#phone").fill("12025550111")
                # Carry the same receipt as the panel. Never ask the worker to undo
                # whichever transaction happens to be on top in each document.
                assert filled["undos"]==1 and filled["undoHead"]
                undone = await command("undo",undoHead=filled["undoHead"],undoTrail=filled["undoTrail"])
                restored = await page.evaluate(READ)
                report = {
                    "version":manifest["version"], "sources":sources, "chromium":ctx.browser.version,
                    "offline":True,"pageRequestsBlocked":blocked,
                    "previewSize":len(preview),"after":after,"afterUndo":restored,
                    "reverted":undone["reverted"],
                    "workerRows":[{k:f.get(k) for k in ("label","status","key","reason")} for f in filled["fields"]],
                }
                print(json.dumps(report,indent=2),flush=True)
                assert after["fields"]==EXPECTED
                assert after["audit"]=={"submit":0,"decoy":0,"committed":{"dateMenu":"correct","gradeMenu":"upper"}}
                assert restored["audit"]==after["audit"]
                expected_undo = {k:"" for k in EXPECTED}
                expected_undo.update(phone="12025550111",manual="3.70",existing="3.6",
                                     dateMenu="May 2028",gradeMenu="3.50 or higher")
                assert restored["fields"]==expected_undo
                assert not filled["cancelled"] and not filled["blockedSubmission"] and not filled["errors"]
                assert all(x=="GET" for x in blocked)
                if write:
                    (ROOT / "results/academic/browser.json").write_text(json.dumps(report,indent=2)+"\n")
            finally:
                await ctx.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write",action="store_true")
    asyncio.run(main(parser.parse_args().write))
