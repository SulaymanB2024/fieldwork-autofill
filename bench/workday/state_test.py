"""State-menu contract tests, separate from the real guest form results."""

from controlled import *


async def state_test(name):
    out = OUT / (name + ".json")
    if out.exists():
        raise FileExistsError(out)
    result = {"status": "local fixture only", "cases": []}
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        ext = Path(tmp) / "ext"
        shutil.copytree(ROOT / "extension", ext)
        result["hashes"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in ext.glob("*.js")
        }
        m = json.loads((ext / "manifest.json").read_text())
        m["host_permissions"] = [ORIGIN + "/*"]
        (ext / "manifest.json").write_text(json.dumps(m))
        async with async_playwright() as pw:
            opts = (
                {"executable_path": os.environ["CHROMIUM_PATH"]}
                if os.getenv("CHROMIUM_PATH")
                else {"channel": "chromium"}
            )
            ctx = await pw.chromium.launch_persistent_context(
                str(Path(tmp) / "profile"),
                **opts,
                headless=True,
                service_workers="block",
                ignore_default_args=["--disable-extensions"],
                args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}"],
            )
            try:
                await ctx.set_offline(True)
                if not ctx.service_workers:
                    await ctx.wait_for_event("serviceworker", timeout=30000)
                w = next(
                    w for w in ctx.service_workers if w.url.startswith("chrome-extension:")
                )
                for ix, (kind, choices, expected) in enumerate(
                    [
                        ("abbreviation", ["MO", "MA", "MD"], "MA"),
                        ("full-name", ["Maine", "Maryland", "Massachusetts"], "Massachusetts"),
                        ("duplicates", ["MA", "Massachusetts"], None),
                        ("unavailable", ["Maryland", "Maine"], None),
                    ]
                ):
                    url = ORIGIN + "/menu/" + str(ix)
                    h = """<!doctype html><body><form>
     <div data-automation-id="formField-countryRegion"><label for="address--countryRegion">State</label>
     <button type="button" aria-expanded="false" aria-haspopup="listbox" id="address--countryRegion" aria-controls="menu">Select One</button></div>
     <div data-automation-id="formField-phoneNumber"><label>Phone number<input id="phoneNumber--phoneNumber" type="text"></label></div>
     <div data-automation-id="formField-countryPhoneCode"><label>Country phone code<input id="phoneNumber--countryPhoneCode" type="text"></label></div>
     <button type="submit">Next</button></form><script>
     const b=document.querySelector('button');window.attempts=0;window.choices=[];
     document.addEventListener('submit',e=>{e.preventDefault();window.attempts++});
     b.onclick=()=>{b.setAttribute('aria-expanded','true');const menu=document.createElement('div');menu.id='menu';menu.setAttribute('role','listbox');
     for(const label of OPTIONS){const item=document.createElement('div');item.setAttribute('role','option');
       item.textContent=label;item.onclick=()=>{window.choices.push(label);b.textContent=label;b.setAttribute('aria-expanded','false');menu.remove()};menu.append(item)}
     document.body.append(menu);b.onkeydown=e=>{if(e.key==='Escape'){menu.remove();b.setAttribute('aria-expanded','false')}}};
     </script>""".replace("OPTIONS", json.dumps(choices))
                    page = await ctx.new_page()
                    await page.route(
                        "**/*",
                        lambda r: r.fulfill(body=h, content_type="text/html")
                        if r.request.url == url and r.request.method == "GET"
                        else r.abort(),
                    )
                    await page.goto(url)
                    profile = {
                        "phone": "+1 617 555 0188",
                        "phoneCode": "+1",
                        "state": "Massachusetts",
                    }
                    await w.evaluate(
                        "async({profile,url})=>globalThis.fieldworkRun((await chrome.tabs.query({})).find(x=>x.url===url).id,profile,{mode:'fill',targetURL:url})",
                        dict(profile=profile, url=url),
                    )
                    await page.wait_for_timeout(500)
                    observed = await page.evaluate(
                        "()=>({choice:choices,actions:attempts,state:document.querySelector('button').innerText,phone:document.getElementById('phoneNumber--phoneNumber').value,code:document.getElementById('phoneNumber--countryPhoneCode').value})"
                    )
                    ok = observed == dict(
                        choice=([expected] if expected else []),
                        actions=0,
                        state=expected or "Select One",
                        phone="6175550188",
                        code="",
                    )
                    result["cases"].append(
                        dict(
                            case=kind,
                            options=choices,
                            expectedSelection=expected,
                            observed=observed,
                            passed=ok,
                        )
                    )
                    await page.close()
            finally:
                await ctx.close()
    result["passed"] = sum(r["passed"] for r in result["cases"])
    result["trials"] = len(result["cases"])
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["passed"], "of", result["trials"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name")
    args = p.parse_args()
    asyncio.run(state_test(args.name))
