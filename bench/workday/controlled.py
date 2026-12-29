"""Independent Workday-style UI contract checks. No production requests or login."""

import argparse, asyncio, hashlib, json, os, shutil, tempfile, time
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "workday"
ORIGIN = "https://fieldwork-fixture.wd0.myworkdayjobs.com"
PROFILE = dict(
    firstName="Jordan",
    lastName="Rivera",
    email="jordan@example.invalid",
    city="Boston",
    address="1 Example Lane",
    experience=[
        dict(
            company="Example Labs",
            jobTitle="Developer",
            current=False,
            startDate="2023-05",
            endDate="2025-12",
        ),
        dict(
            company="River Studio",
            jobTitle="Writer",
            current=False,
            startDate="2020-09",
            endDate="2022-11",
        ),
    ],
    education=[
        dict(
            school="Example University",
            degree="Computing",
            startDate="2017-08",
            endDate="2020-05",
        )
    ],
)


def make():
    cases = []

    def dates(prefix, direction, month="", year="", mode="spin"):
        split = direction[0]

        def part(name, value):
            identity = prefix + "-" + split + "-" + name[0]
            attrs = 'role="spinbutton"' if mode != "text" else ""
            status = 'aria-valuenow="' + value + '"' if value else ""
            return f'<input id="{identity}" {attrs} {status} aria-label="{name}" data-automation-id="dateSection{name}-input" placeholder="{name[0].upper() * (2 if name == "Month" else 4)}"><span data-automation-id="dateSection{name}-display">{value or name[0].upper() * (2 if name == "Month" else 4)}</span>'

        return (
            '<div role="group" data-automation-id="formField-'
            + direction
            + 'Date"><legend>'
            + direction
            + "</legend>"
            + part("Month", month)
            + part("Year", year)
            + "</div>"
        )

    def row(k, company, mode="spin"):
        return (
            f'<section data-automation-id="workExperience-{k}"><label>Company<input id="{k}-org" value="{company}"></label><label>Job title<input id="{k}-title"></label>'
            + dates(str(k), "start", mode=mode)
            + dates(str(k), "end", mode=mode)
            + "</section>"
        )

    cases.append(
        (
            "reversed-employers",
            row(9, "River Studio") + row(3, "Example Labs"),
            {
                "9-title": "Writer",
                "9-s-M": "09",
                "9-s-Y": "2020",
                "9-e-M": "11",
                "9-e-Y": "2022",
                "3-title": "Developer",
                "3-s-M": "05",
                "3-s-Y": "2023",
                "3-e-M": "12",
                "3-e-Y": "2025",
            },
            {"9-org": "River Studio", "3-org": "Example Labs"},
        )
    )
    cases.append(
        (
            "education",
            '<section data-automation-id="education-4"><label>School<input id="school"></label>'
            + dates("e", "start", mode="text")
            + dates("e", "end", mode="text")
            + "</section>",
            {
                "school": "Example University",
                "e-s-M": "08",
                "e-s-Y": "2017",
                "e-e-M": "05",
                "e-e-Y": "2020",
            },
            {},
        )
    )
    cases.append(
        (
            "matching-partial-month",
            '<section data-automation-id="workExperience-104">'
            + dates("x", "start", month="5")
            + "</section>",
            {"x-s-Y": "2023"},
            {"x-s-M": "5"},
        )
    )
    cases.append(
        (
            "conflicting-partial-month",
            '<section data-automation-id="workExperience-104">'
            + dates("x", "start", month="7")
            + "</section>",
            {},
            {"x-s-M": "7", "x-s-Y": ""},
        )
    )
    cases.append(("unrelated-date", dates("dob", "start"), {}, {"dob-s-M": "", "dob-s-Y": ""}))
    cases.append(
        (
            "identity",
            '<div data-automation-id="formField-name--legalName--firstName"><input id="first"></div><div data-automation-id="formField-name--legalName--lastName"><input id="last"></div><div data-automation-id="formField-address--addressLine1"><input id="line"></div><label>Email<input type="email" id="email"></label>',
            {
                "first": "Jordan",
                "last": "Rivera",
                "line": "1 Example Lane",
                "email": "jordan@example.invalid",
            },
            {},
        )
    )
    cases.append(
        (
            "login",
            '<div data-automation-id="signIn"><label>Email<input type="email" id="login"></label></div>',
            {},
            {"login": ""},
        )
    )
    cases.append(
        (
            "employer-conflict",
            row(15, "Other Company"),
            {},
            {
                "15-org": "Other Company",
                "15-title": "",
                "15-s-M": "",
                "15-s-Y": "",
                "15-e-M": "",
                "15-e-Y": "",
            },
        )
    )
    return cases


SCRIPT = r"""<script>
window.attempts=0;window.writes=[];
document.addEventListener('submit',e=>{e.preventDefault();window.attempts++});
document.addEventListener('keydown',e=>{
 const t=e.target;
 if(t.role!=='spinbutton'||!/^\d$/.test(e.key))return;
 e.preventDefault();t.dataset.digits=(t.dataset.digits||'')+e.key;
 t.setAttribute('aria-valuenow',t.dataset.digits);t.nextElementSibling.textContent=t.dataset.digits;
});
document.addEventListener('input',e=>{
 const t=e.target;
 if(t.nextElementSibling?.dataset.automationId?.startsWith('dateSection')){
 t.setAttribute('aria-valuenow',t.value);t.nextElementSibling.textContent=t.value;}
});
for(const k of ['change','input','keydown'])document.addEventListener(k,e=>writes.push(e.target.id));
</script>"""
OBS = """()=>({actions:attempts, touched:[...new Set(writes)], observed:Object.fromEntries([...document.querySelectorAll('input')].map(e=>[e.id,e.getAttribute('aria-valuenow')||e.value])), mismatch:[...document.querySelectorAll('input[aria-valuenow]')].filter(e=>e.nextElementSibling.textContent!==e.getAttribute('aria-valuenow')).map(e=>e.id)})"""


async def main(name):
    out = OUT / (name + ".json")
    if out.exists():
        raise SystemExit("Keep historical evidence. Choose a new result name.")
    cases = make()
    result = {
        "method": "Local HTML using intercepted navigation, preapproved fixture origin, all other requests blocked, simulated two-way date controls. No production success inferred.",
        "inventory_sha256": hashlib.sha256(
            json.dumps(cases, sort_keys=True).encode()
        ).hexdigest(),
        "cases": [],
    }
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        ext = Path(tmp) / "extension"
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
                    await ctx.wait_for_event("serviceworker", timeout=20000)
                w = next(
                    w for w in ctx.service_workers if w.url.startswith("chrome-extension:")
                )
                result["browser"] = ctx.browser.version
                for i, (kind, content, gold, protected) in enumerate(cases):
                    page = await ctx.new_page()
                    url = ORIGIN + "/test/" + str(i)
                    html = (
                        "<!doctype html><body><form>"
                        + content
                        + '<button type="submit">Save and continue</button></form>'
                        + SCRIPT
                    )
                    await page.route(
                        "**/*",
                        lambda r: r.fulfill(body=html, content_type="text/html")
                        if r.request.url == url and r.request.method == "GET"
                        else r.abort(),
                    )
                    await page.goto(url)
                    then = time.perf_counter()
                    run = await w.evaluate(
                        "async ({profile,url})=>globalThis.fieldworkRun((await chrome.tabs.query({})).find(x=>x.url===url).id,profile,{mode:'fill',targetURL:url})",
                        dict(profile=PROFILE, url=url),
                    )
                    ms = round(1000 * (time.perf_counter() - then))
                    first = await page.evaluate(OBS)
                    await page.wait_for_timeout(550)
                    last = await page.evaluate(OBS)
                    good = [
                        k
                        for k, v in gold.items()
                        if last["observed"].get(k) == first["observed"].get(k) == v
                        and k in last["touched"]
                    ]
                    held = [
                        k
                        for k, v in protected.items()
                        if last["observed"].get(k) == first["observed"].get(k) == v
                        and k not in last["touched"]
                    ]
                    ok = (
                        len(good) == len(gold)
                        and len(held) == len(protected)
                        and not last["actions"]
                        and not last["mismatch"]
                        and page.url == url
                        and not run.get("errors")
                    )
                    row = dict(
                        scenario=kind,
                        ms=ms,
                        expected=gold,
                        protected=protected,
                        first=first,
                        last=last,
                        correct=len(good),
                        preserved=len(held),
                        passed=ok,
                    )
                    print(kind, ok, ms, flush=True)
                    if not ok:
                        print(
                            [
                                f"{q['label']}: {q['status']} ({q.get('reason')})"
                                for q in run["fields"]
                            ],
                            last,
                            flush=True,
                        )
                    result["cases"].append(row)
                    await page.close()
            finally:
                await ctx.close()
    result["summary"] = dict(
        cases=len(cases),
        passed=sum(r["passed"] for r in result["cases"]),
        known=sum(len(r["expected"]) for r in result["cases"]),
        correct=sum(r["correct"] for r in result["cases"]),
        protected=sum(len(r["protected"]) for r in result["cases"]),
        preserved=sum(r["preserved"] for r in result["cases"]),
        attempts=sum(r["last"]["actions"] for r in result["cases"]),
    )
    print(result["summary"])
    out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name")
    asyncio.run(main(p.parse_args().name))
