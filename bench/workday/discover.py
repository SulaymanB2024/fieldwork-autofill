"""Signed-out Workday access study. Inspects public entry UI without filling anything."""

from pathlib import Path
import argparse, asyncio, json, os, re, time, hashlib
from urllib.parse import urlsplit, urlunsplit
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "results" / "workday"
GUARD = (ROOT / "bench" / "live" / "guard.js").read_text()


def short_url(u):
    p = urlsplit(u)
    return urlunsplit((p.scheme, p.netloc, p.path, "", ""))


def manual(s):
    return (
        re.sub("/apply(?:/applyManually)?/?$", "", short_url(s).rstrip("/"))
        + "/apply/applyManually"
    )


INSPECT = r"""()=>{
 const visible=e=>!!e&&!!e.getClientRects().length&&getComputedStyle(e).visibility==='visible';
 const trim=s=>(s||'').replace(/\s+/g,' ').trim();
 const root=document.querySelector('main,[role=main]')||document.body;
 const all=sel=>[...root.querySelectorAll(sel)].filter(visible);
 const headings=all('h1,h2,h3,[role=heading]').map(e=>trim(e.innerText)).filter(Boolean);
 const controls=all('input:not([type=hidden],[type=button],[type=submit]),textarea,select,[role=combobox]').map(e=>{
   const box=e.closest('[data-automation-id^=formField]');
   return {tag:e.type||e.getAttribute('role'),label:trim(e.getAttribute('aria-label')||e.labels?.[0]?.innerText||box?.querySelector('label,legend')?.innerText).slice(0,165),
   name:e.getAttribute('data-automation-id')||'',required:e.required||e.getAttribute('aria-required')==='true'};
 });
 const buttons=all('a,button,[role=button]').map(e=>trim(e.innerText||e.getAttribute('aria-label'))).filter(x=>x&&x.length<120);
 const steps=all('[aria-current=step],[data-automation-id^=progressBar],li').map(e=>trim(e.innerText)).filter(t=>/current step|my information|my experience|sign in|review|disclosure/i.test(t)&&t.length<=100);
 const raw=trim(root.innerText);
 return {headings:headings.slice(0,12),steps:steps.slice(0,12),controls,buttons:buttons.slice(0,20),summary:raw.slice(0,270),blockedSubmitEvents:window.testBlockedSubmissions};
}"""


def status(r):
    body = " ".join(r.get("headings", [])) + " " + r.get("summary", "")
    if re.search(
        r"no longer available|doesn.t exist|no longer accepting|unable to find|no longer posted|page (?:you .{0,45}|)not found|job has been filled|couldn.t find|posting was removed|job (?:you requested |)is no longer|job posting is not|job you are looking for is",
        body,
        re.I,
    ):
        return "posting_unavailable"
    if any(q["tag"] == "password" for q in r["controls"]):
        return "login_required"
    if any(
        re.search(
            r"given name|first name|last name|family name|legal name",
            q["label"] + " " + q["name"],
            re.I,
        )
        for q in r["controls"]
    ):
        return "guest_form"
    if any(
        re.fullmatch(
            r"(?:sign in|create (?:an |your )?account|log in|sign in or create (?:an )?account)",
            q,
            re.I,
        )
        for q in r.get("headings", [])
    ):
        return "login_required"
    if re.search(
        r"current step \d+ of \d+ create account|sign in with|create an account|please sign in|create (?:your |an )?account to|already have an account",
        body,
        re.I,
    ):
        return "login_required"
    if any(
        re.fullmatch(r"apply manually|continue as (?:a )?guest|apply as (?:a )?guest", q, re.I)
        for q in r.get("buttons", [])
    ):
        return "method_choice"
    if "My Information" in body and r["controls"]:
        return "possible_guest_form"
    if re.search(
        r"captcha|verify you are human|access denied|verify your identity", body, re.I
    ):
        return "human_decision"
    return "unconfirmed"


async def waitsurface(pg):
    end = time.monotonic() + float(os.getenv("WORKDAY_WAIT_SECONDS", "17"))
    while True:
        r = await pg.evaluate(INSPECT)
        if os.getenv("WORKDAY_GUEST_ONLY") == "1":
            if status(r) == "guest_form" and any(
                q["label"].startswith("Phone Number") for q in r["controls"]
            ):
                break
            if status(r) == "login_required" and (
                "current step 1 of" in r["summary"]
                and "Create Account/Sign In" in r["summary"]
            ):
                break
            if time.monotonic() > end:
                break
        elif status(r) != "unconfirmed" or time.monotonic() > end:
            break
        await pg.wait_for_timeout(360)
    await pg.wait_for_timeout(600)
    r = await pg.evaluate(INSPECT)
    if os.getenv("WORKDAY_GUEST_ONLY") == "1":
        print(
            "UI",
            status(r),
            len(r["controls"]),
            r.get("steps", [])[:1],
            r.get("headings", []),
            flush=True,
        )
    return r


async def test(browser, x):
    ctx = await browser.new_context(
        locale="en-US",
        accept_downloads=False,
        service_workers="block",
        viewport={"width": 1300, "height": 1050},
    )
    start = time.monotonic()
    row = {
        **x,
        "browser": browser.version,
        "dataEntered": False,
        "filesProvided": False,
        "applicationSubmitted": False,
        "actions": [],
    }
    try:
        await ctx.add_init_script(GUARD)
        pg = await ctx.new_page()
        pg.set_default_timeout(6000)
        entry = manual(x["url"])
        assert re.fullmatch(r"https://(?:[a-zA-Z0-9\-]+\.)+myworkdayjobs\.com/.*", entry)
        resp = await pg.goto(entry, wait_until="domcontentloaded", timeout=30000)
        row["http"] = resp.status if resp else None
        row["entry"] = entry
        row["resolved"] = short_url(pg.url)
        if resp and resp.status in {403, 429}:
            row["status"] = "blocked"
            return row
        if resp and resp.status >= 400:
            row["status"] = (
                "posting_unavailable" if resp.status in [404, 410] else "http_error"
            )
            return row
        r = await waitsurface(pg)
        for name in [
            "Apply Manually",
            "Continue as Guest",
            "Continue as a Guest",
            "Apply as Guest",
            "Apply as a Guest",
        ]:
            if status(r) not in ["method_choice", "login_required", "unconfirmed"]:
                break
            b = pg.get_by_role("button", name=re.compile("^" + name + "$", re.I))
            if await b.count() != 1 or not await b.is_visible():
                continue
            if await b.evaluate('e=>e.form&&e.type==="submit"'):
                continue
            await b.click(timeout=4200)
            row["actions"].append(name)
            await pg.wait_for_timeout(550)
            r = await waitsurface(pg)
        row.update(r, resolved=short_url(pg.url), status=status(r))
    except Exception as exc:
        row.update(status="error", error=str(exc).splitlines()[0][:200])
    finally:
        row["elapsedMs"] = round(1000 * (time.monotonic() - start))
        await ctx.close()
    return row


async def main(name, start, limit, jobs):
    OUT.mkdir(parents=True, exist_ok=True)
    pages = json.loads((HERE / "panel.json").read_text())[start : start + limit]
    out = OUT / (name + ".jsonl")
    with out.open("x") as fp:
        async with async_playwright() as p:
            opts = (
                {"executable_path": os.environ["CHROMIUM_PATH"]}
                if os.getenv("CHROMIUM_PATH")
                else {"channel": "chromium"}
            )
            browser = await p.chromium.launch(
                **opts,
                headless=True,
                args=["--disable-background-networking", "--disable-quic", "--disable-sync"],
            )
            sem = asyncio.Semaphore(jobs)

            async def one(x):
                async with sem:
                    row = await test(browser, x)
                    print(
                        row["page_id"],
                        row["employer"],
                        row["status"],
                        row["elapsedMs"],
                        row.get("http"),
                        flush=True,
                    )
                    print(json.dumps(row, ensure_ascii=False), flush=True, file=fp)

            await asyncio.gather(*(one(x) for x in pages))
            await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=3)
    a = parser.parse_args()
    asyncio.run(main(a.name, a.start, a.limit, a.jobs))
