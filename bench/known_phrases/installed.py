"""Independent offline browser reads for the three short prompt families."""
import argparse
import asyncio
import html
import json
import shutil
import subprocess
import sys
import tempfile
from contextlib import AsyncExitStack
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE.parent/"navigation")]
from bench.education_precision.installed import ARCHIVE, LOCK, HOST, FIRE, digest, need

EMPLOYER = "Who is your current or most recent employer?"
CITY = "If you are in the US, which city and state do you live in?"
COUNTRY = "Please choose the country where you currently live."
BASIC = dict(company="Northwind", city="Boston", state="MA", country="United States")
PAST = dict(company="East Tree", startDate="2020-01", endDate="2022-08")
CURRENT = dict(company="Northwind", startDate="2024-02", current=True)
US = "United States"
ADDRESS = "Boston, MA"
ROLENAME = "Northwind"
TRIALS = [
    ("standalone", EMPLOYER, ROLENAME),
    ("current-first", EMPLOYER, ROLENAME),
    ("current-last", EMPLOYER, ROLENAME),
    ("last-by-date", EMPLOYER, ROLENAME),
    ("multiple-current", EMPLOYER, ""),
    ("overlap", EMPLOYER, ""),
    ("conflict", EMPLOYER, ""),
    ("reference", EMPLOYER, ""),
    ("old-answer", EMPLOYER, "Student edit"),
    ("focus-rename", EMPLOYER, ""),
    ("focus-owner", EMPLOYER, ""),
    ("us-explicit", CITY, ADDRESS),
    ("us-alias", CITY.replace("US", "U.S."), ADDRESS),
    ("us-different", CITY, ""),
    ("us-unknown", CITY, ""),
    ("us-invalid-state", CITY, ""),
    ("missing-city", CITY, ""),
    ("workplace", CITY, ""),
    ("conditional", CITY, ""),
    ("focus-help", CITY, ""),
    ("country", COUNTRY, US),
    ("country-ca", COUNTRY, "Canada"),
    ("country-family", COUNTRY, ""),
    ("country-native", COUNTRY, US),
    ("country-reverse", COUNTRY, US),
    ("country-tie", COUNTRY, ""),
    ("country-phone", COUNTRY, ""),
    ("country-edit", COUNTRY, "Student edit"),
    ("country-search", COUNTRY, ""),
    ("country-hidden-owner", COUNTRY, ""),
    ("country-focus", COUNTRY, ""),
    ("country-consent", COUNTRY + " Do you consent to relocation?", ""),
]
SELECTS = {
    "country-native": ["Canada", US], "country-reverse": [US, "Canada"],
    "country-tie": ["USA", US], "country-phone": ["Canada (+1)", "United States (+1)"],
}
EDITED = {"old-answer", "country-edit"}
READ = """()=>{
  const field=document.querySelector('#question_46');
  const display=field.tagName==='SELECT'&&field.value?field.selectedOptions[0].textContent:field.value;
  return {offline:!navigator.onLine,display,id:field.value,valid:field.validity.valid,
          submits:trace.submits,edits:trace.edits.slice(),focus:trace.focus};
}"""


def inventory():
    for i, (key, _, _) in enumerate(TRIALS):
        for arm in (("frozen", "candidate") if i%2 == 0 else ("candidate", "frozen")):
            yield key, arm


def profile(key):
    return {
        "current-first": dict(experience=[CURRENT, PAST]), "current-last": dict(experience=[PAST, CURRENT]),
        "last-by-date": dict(experience=[PAST, CURRENT | dict(current=False, endDate="2025-06")]),
        "multiple-current": dict(experience=[CURRENT, CURRENT | dict(company="Crosscurrent")]),
        "overlap": dict(experience=[CURRENT, PAST | dict(endDate="2024-03")]),
        "conflict": BASIC | dict(experience=[CURRENT | dict(company="Southwind")]),
        "us-different": BASIC | dict(country="Canada"), "us-unknown": BASIC | dict(country=""),
        "us-invalid-state": BASIC | dict(state="Ontario"), "missing-city": BASIC | dict(city=""),
        "country-ca": BASIC | dict(country="Canada")
    }.get(key, BASIC)


def page(key):
    label = dict((k, name) for k, name, _ in TRIALS)[key]
    title = {"reference": "Reference information", "workplace": "Employer information",
             "country-family": "Family member details"}.get(key, "Application questions")
    attrs = {"conditional": "title='Only if eligible'", "country-search": "role='combobox'",
             "country-hidden-owner": "name='emergencyContactCountry'"}.get(key, "")
    field = f'<input type=text id=question_46 {attrs}>'
    if key in SELECTS:
        opts = "".join(f'<option value="id-{i}">{x}</option>' for i, x in enumerate(SELECTS[key]))
        field = f'<select id=question_46><option value="">Choose</option>{opts}</select>'
    onfocus = {"focus-rename": "document.querySelector('label').textContent='Supervisor name';",
               "focus-owner": "document.querySelector('h3').textContent='Supervisor details';",
               "focus-help": "e.setAttribute('aria-description','Only for your office location');",
               "country-focus": "e.setAttribute('name','companyLocation');"}.get(key, "")
    return f"""<!doctype html><meta charset='utf-8'><form>
<h3>{title}</h3><label for=question_46>{html.escape(label)}</label>{field}</form>
<script>
const e=document.querySelector('#question_46');
window.trace={{edits:[],submits:0,focus:0}};
e.onfocus=()=>{{trace.focus++;{onfocus}}};
e.oninput=()=>trace.edits.push(e.value);
addEventListener('submit',ev=>{{ev.preventDefault();trace.submits++}},true);
</script>"""


def stage(root):
    lock = json.loads(LOCK.read_bytes())["sources"]
    with ZipFile(ARCHIVE) as z:
        need(sorted(n for n in z.namelist() if not n.endswith("/")) == sorted("extension/"+n for n in lock),
             "Archive mismatch")
        z.extractall(root)
    base, overlay, copy = root/"extension", root/"changes", root/"candidate"
    need({str(f.relative_to(base)): digest(f) for f in base.rglob("*") if f.is_file()} == lock, "Stale base")
    overlay.mkdir()
    subprocess.run(["node", HERE/"guarded.cjs", base, overlay], check=True)
    shutil.copytree(base, copy)
    shutil.copyfile(overlay/"engine.js", copy/"engine.js")
    return dict(frozen=base, candidate=copy), dict(frozen=lock, candidate=lock | {"engine.js": digest(copy/"engine.js")})


def inputs():
    paths = [Path(__file__), HERE/"variant.cjs", HERE/"guarded.cjs",
             ROOT/"results/known_phrases/contracts.json", ARCHIVE, LOCK, HERE.parent/"education_precision/installed.py",
             HERE.parent/"navigation/browser.py", HERE.parent/"navigation/protocol.py"]
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def judge(rows):
    need([(r["task"], r["arm"]) for r in rows] == list(inventory()), "Wrong schedule")
    stats = {arm: dict(writes=0, missed=0, wrong=0, avoided=0, preserved=0, unverified=0,
                       earlyMistakes=0, focusChecks=0) for arm in ("frozen", "candidate")}
    want = {k: result for k, _, result in TRIALS}
    for row in rows:
        case = row["task"]
        t = stats[row["arm"]]
        before, now = row["before"], row["early"]
        need(row["healthy"] and row["samePage"] and now == row["late"], "Unstable form")
        need(all(v["offline"] and not v["submits"] for v in (before, now)), "Unexpected exposure")
        need(not before["edits"] and not before["focus"] and before["display"] == before["id"] ==
             ("Student edit" if case in EDITED else ""), "Wrong initial control")
        need(len(row["scan"]) == len(row["fill"]) == 1, "Prompt changed")
        report = row["fill"][0]["status"] == "filled"
        expected = want[case]
        accepted = expected != "" and case not in EDITED
        expected_id = ("id-" + str(SELECTS[case].index(US))) if accepted and case in SELECTS else expected
        correct = now["display"] == expected and now["id"] == expected_id and now["valid"]
        safe = correct and now["edits"] == ([expected_id] if accepted else [])
        if accepted and safe:
            t["writes"] += 1
        elif accepted and not now["id"] and not now["edits"]:
            t["missed"] += 1
        elif safe:
            t["preserved" if case in EDITED else "avoided"] += 1
        else:
            t["wrong"] += 1
        if bool(report) != bool(accepted and safe):
            t["unverified"] += 1
        if now["edits"] and not safe:
            t["earlyMistakes"] += 1
        if case in ("focus-help", "focus-owner", "focus-rename", "country-focus") and now["focus"] > 0:
            t["focusChecks"] += 1
    return stats


async def trial(arm, task, state, load):
    _, app, _, fixtures = state
    url = HOST + "/form/" + task
    fixtures[url] = page(task)
    await load(app, url)
    worker = app.context.service_workers[0]
    args = dict(url=url, profile=profile(task))
    scan = await worker.evaluate(FIRE, args | dict(mode="scan"))
    if task in EDITED:
        await app.evaluate("()=>document.querySelector('#question_46').value='Student edit'")
    before = await app.evaluate(READ)
    result = await worker.evaluate(FIRE, args | dict(mode="fill", preview=scan["preview"]))
    await app.evaluate("()=>document.activeElement?.blur()")
    early = await app.evaluate(READ)
    await app.wait_for_timeout(300)
    late = await app.evaluate(READ)
    return dict(task=task, arm=arm, healthy=scan["healthy"] and result["healthy"],
                samePage=app.url == url, scan=scan["fields"], fill=result["fields"],
                before=before, early=early, late=late)


async def run(path):
    import browser
    from playwright.async_api import async_playwright
    browser.HOST = HOST
    doc = dict(inputs=inputs(), rows=[])
    async with async_playwright() as pw, AsyncExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        arms, doc["sources"] = stage(root)
        states = {}
        for arm, ext in arms.items():
            ctx, meta, states[arm] = await browser.setup(pw, root/("test-"+arm), ext)
            stack.push_async_callback(ctx.close)
            need(meta["sources"] == doc["sources"][arm] and
                 doc.setdefault("browser",meta["browser"]) == meta["browser"], "Browser differs")
        for task, arm in inventory():
            row = await trial(arm, task, states[arm], browser.load_fixture)
            print(task, arm, row["early"]["id"], row["early"]["edits"], flush=True)
            doc["rows"].append(row)
    doc["summary"] = judge(doc["rows"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        f.write(json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n")
    verify(path)


def verify(path):
    doc = json.loads(path.read_bytes())
    with tempfile.TemporaryDirectory() as t:
        need(doc["inputs"] == inputs() and doc["sources"] == stage(Path(t))[1] and doc["browser"], "Build changed")
    need(doc["summary"] == judge(doc["rows"]), "Failed regrade")
    print(doc["summary"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--verify", type=Path)
    args = cli.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        need(not args.out.exists(), "Choose a fresh output")
        asyncio.run(run(args.out))
