"""Observe scan, Fill and a second action in two disposable 0.3.3 panel copies."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE.parent / "navigation")]
from bench.education_precision.installed import MENU, MENU_JS, HOST, ARCHIVE, LOCK, PROFILE

PDF = ROOT / "bench/scale/Morgan_Testwell_Resume.pdf"
TASKS = ("short", "long", "before", "exact", "removed", "remounted",
         "manual", "decision", "apply", "two", "retry")
ARMS = ("frozen", "candidate")
SCHOOL = "Example University"
CHOICES = [SCHOOL + " - East", SCHOOL + " - West"]
FACTS = PROFILE | dict(firstName="Robin", email="student@example.invalid",
                       education=[PROFILE["education"][0] | dict(school=SCHOOL)])
TRACE = """()=>{
  window.sent=[];
  const send=chrome.runtime.sendMessage.bind(chrome.runtime);
  chrome.runtime.sendMessage=async msg=>{
    sent.push(msg.options.mode);
    return await send(msg)
  };
}"""
PANEL = """async()=>{
  const school=f=>f.key==='school'||/^School/.test(f.label);
  const cards=[...document.querySelectorAll('#review article')].filter(x=>
    /^School/.test(x.querySelector('h3')?.textContent||'')&&x.getClientRects().length);
  const list=data.fields.filter(school);
  return {review:Number(document.querySelector('#summary .counts strong').textContent),
    school:list.map(f=>f.status),visible:cards.length,
    visibleReview:cards.filter(x=>x.querySelector('.status')?.textContent.startsWith('Review')).length,
    retryButton:!!document.querySelector('#actions [data-action=fill]'),
    next:!!document.querySelector('#actions [data-action=nextRequired]'),
    warning:/required question changed/.test(document.querySelector('#warning').textContent),
    cards:document.querySelectorAll('#review article').length,
    pending:data.fields.filter(f=>['review','file','retry','suggested'].includes(f.status)).length,
    keptMemory:!!(await chrome.storage.local.get('memory')).memory?.length,
    sent:sent.slice(),healthy:!busy&&completeRead(data),
    controls:cards.reduce((a,x)=>a+x.querySelectorAll('[data-value],[data-choice],[data-file]').length,0)};
}"""
PAGE = """async()=>{
  const pdf=document.querySelector('#cv').files[0],e=document.querySelector('[role=combobox]');
  const file=pdf?[...new Uint8Array(await crypto.subtle.digest('SHA-256',await pdf.arrayBuffer()))]
    .map(x=>x.toString(16).padStart(2,'0')).join(''):'';
  return {offline:!navigator.onLine,submits:trace.submits,picks:trace.picked,queries:trace.queries,
    stored:document.querySelector('#choice')?.value??null,
    selected:document.querySelector('.select__single-value')?.textContent||'',
    search:e?.value??null,first:document.querySelector('#first').value,
    email:document.querySelector('#email').value,file,
    extra:document.querySelector('#extra')?.value||'',answer:document.querySelector('#decision')?.value||'',
    unrelated:[...document.querySelectorAll('[data-probe]')].filter(e=>e.value).length};
}"""


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def markup(task):
    extra = ""
    if task == "long":
        extra = "".join(f'<label for="p{i}">Project detail {i}</label><input id="p{i}" data-probe required>'
                        for i in range(24))
    if task in ("decision", "two"):
        extra = """<label for="decision">Are you legally authorized to work in the United States?</label>
<select id="decision" required><option value="">Select</option>
<option value="y">Yes</option><option value="n">No</option></select>"""
    if task == "apply":
        extra = '<label for="extra">Project title</label><input id="extra" required>'
    hook = {"removed": "document.querySelector('#school').remove()",
            "remounted": "e.replaceWith(e.cloneNode())"}.get(task, "")
    offered = [SCHOOL, CHOICES[1]] if task == "exact" else CHOICES
    # Put the combobox first so its script is identical to the campus lab.
    return f"""<!doctype html><meta charset="utf-8">
<form><fieldset id="school"><legend>Education</legend>{MENU}</fieldset>
<label for="first">First name</label><input id="first" required>
<label for="email">Email</label><input name="email" id="email" type="email" required>
{extra}<label for="cv">Resume/CV</label><input type="file" accept=".pdf" id="cv" required>
</form><script>
window.trace={{picked:[],submits:0,queries:0}};
addEventListener('submit',ev=>{{ev.preventDefault();trace.submits++}},true);
const rows={json.dumps(offered)},mode='stable';
</script>{MENU_JS}<script>document.querySelector('#cv').onchange=()=>{{{hook}}};</script>"""


def inputs():
    paths = [Path(__file__), HERE/"check.cjs", HERE/"variant.cjs", ARCHIVE, LOCK, PDF,
             HERE.parent/"education_precision/installed.py", HERE.parent/"navigation/browser.py",
             HERE.parent/"navigation/protocol.py"]
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def prepare(tmp):
    base = tmp / "extension"
    sources = json.loads(LOCK.read_text())["sources"]
    with ZipFile(ARCHIVE) as z:
        need(sorted(n for n in z.namelist() if not n.endswith("/")) ==
             sorted("extension/" + f for f in sources), "Unexpected archive")
        z.extractall(tmp)
    need({str(f.relative_to(base)): digest(f) for f in base.rglob("*") if f.is_file()} == sources,
         "Candidate sources changed")
    patched = tmp / "overlay"
    patched.mkdir()
    subprocess.run(["node", HERE/"variant.cjs", base, patched], check=True)
    variant = shutil.copytree(base, tmp/"candidate")
    shutil.copyfile(patched/"panel.js", variant/"panel.js")
    return dict(frozen=base, candidate=variant), dict(frozen=sources,
                candidate=sources | {"panel.js": digest(variant/"panel.js")})


def schedule():
    for i, task in enumerate(TASKS):
        for arm in ARMS if i % 2 == 0 else ARMS[::-1]:
            yield task, arm


def actions(task):
    moves = []
    if task != "before":
        moves.append(("fill", ["fill"]))
    if task in ("decision", "two"):
        moves.append(("decision", ["decide", "scan"]))
    if task == "apply":
        moves.append(("apply", ["apply", "scan"]))
    if task not in ("decision", "apply"):
        moves.append(("attach", ["attach", "scan"]))
    if task == "retry":
        moves.extend([("rescan", ["scan"]), ("fillAgain", ["fill"])])
    return moves


async def drive(page, ui, step, task, expected):
    if step == "attach":
        if task == "manual":
            await page.locator("[role=combobox]").focus()
            await page.locator("[role=option]").first.click()
        await ui.locator("[data-file]").set_input_files(PDF)
    if step == "rescan":
        await page.evaluate("name=>rows.splice(0,rows.length,name)", SCHOOL)
    if step == "apply":
        await ui.evaluate("""()=>{
          const card=[...document.querySelectorAll('article')].find(x=>x.querySelector('h3')?.textContent.startsWith('Project title'));
          card.querySelector('details').open=true;
          card.querySelector('[data-value]').value='Botany';
        }""")
    selector = dict(fill="[data-action=fill]", fillAgain="[data-action=fill]", attach='[data-action^="attach:"]',
                    decision='[data-action^="decide:"][data-action$=":Yes"]',
                    apply='[data-action^="apply:"]', rescan="#rescan")[step]
    await ui.evaluate("""selector=>{
      const buttons=document.querySelectorAll(selector);
      if(buttons.length!==1)throw Error('Ambiguous or missing action '+selector);
      buttons[0].click();
    }""", selector)
    await ui.wait_for_function("n=>!busy&&sent.length>=n", arg=len(expected), polling=20, timeout=10000)
    panel = await ui.evaluate(PANEL)
    need(panel["sent"] == expected and panel["healthy"], "Unexpected request sequence or interrupted read")
    early = await page.evaluate(PAGE)
    await page.wait_for_timeout(250)
    late = await page.evaluate(PAGE)
    return dict(step=step, panel=panel, early=early, late=late)


def check(trial):
    task = trial["task"]
    need([r["step"] for r in trial["steps"]] == [s for s, _ in actions(task)], "Missing action")
    sent = []
    counts = Counter()
    for row, (step, moves) in zip(trial["steps"], actions(task), strict=True):
        sent.extend(moves)
        page = row["early"]
        panel = row["panel"]
        need(panel["healthy"] and panel["sent"] == sent and not panel["keptMemory"],
             "Lost request or inappropriate learning")
        need(page == row["late"] and page["offline"] and not page["submits"] and not page["unrelated"],
             "Unstable answer or other edit")
        need(panel["pending"] == panel["review"] and not panel["controls"], "Count or editor disagreement")
        filled = "fill" in sent
        attached = "attach" in sent
        need(page["first"] == (FACTS["firstName"] if filled else "") and
             page["email"] == (FACTS["email"] if filled else "") and
             page["extra"] == ("Botany" if "apply" in sent else "") and
             page["answer"] == ("y" if "decide" in sent else ""), "Unexpected text or response")
        need(page["file"] == (digest(PDF) if attached else ""), "Wrong file or missing file")
        gone = attached and task == "removed"
        manual = task == "manual" and attached
        picked = manual or task == "exact" or step == "fillAgain"
        value = CHOICES[0] if manual else SCHOOL
        need(page["search"] == (None if gone else "") and
             page["picks"] == ([[value, 0]] if picked else []) and
             page["selected"] == (value if picked else "") and
             page["stored"] == (None if gone else "fixture-0" if picked else ""), "Wrong school choice")
        need(len(panel["school"]) == int(not gone), "School inventory changed")
        if step == "fill":
            need(panel["school"] == (["filled"] if picked else ["review"]), "Initial attempt differed")
            if not picked:
                need(panel["visibleReview"] == 1, "Initial refusal was hidden")
        if step in ("attach", "apply", "decision"):
            counts["followUps"] += 1
            if not filled:
                need(panel["school"] == ["ready"] and panel["retryButton"], "Lost initial Fill action")
            elif gone:
                counts["missingControls"] += 1
                counts["disappearanceWarnings"] += int(panel["warning"])
            elif picked:
                need(panel["school"][0] in ("preserved", "filled"), "Prior answer relabeled")
            else:
                counts["stillBlank"] += 1
                counts["keptInReview"] += int(panel["visibleReview"] == 1 and
                    panel["school"][0] in ("review", "retry") and panel["review"] > 0)
                counts["readyAgain"] += int(panel["school"] == ["ready"])
                counts["zeroReview"] += int(panel["review"] == 0)
                counts["notVisible"] += int(panel["visible"] != 1)
        if step == "rescan":
            need(panel["school"] == ["ready"] and panel["retryButton"], "Explicit retry lost")
        if step == "fillAgain":
            need(panel["school"] == ["filled"], "Explicit retry failed")
    return counts


def summarize(rows):
    need([(r["task"], r["arm"]) for r in rows] == list(schedule()), "Unexpected trial order")
    result = {arm: Counter() for arm in ARMS}
    for row in rows:
        result[row["arm"]].update(check(row))
    return {a: dict(c) for a, c in result.items()}


async def run(dest):
    from playwright.async_api import async_playwright
    import browser
    browser.HOST = HOST
    rows = []
    doc = dict(inputs=inputs(), rows=rows)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        paths, variants = prepare(root)
        doc["panelDigests"] = {arm: files["panel.js"] for arm, files in variants.items()}
        async with async_playwright() as pw:
            for i, (task, arm) in enumerate(schedule()):
                print(task, arm, flush=True)
                work = root / ("session-" + str(i))
                ctx, meta, (endpoint, page, ui, fixtures) = await browser.setup(pw, work, paths[arm])
                try:
                    need(meta["sources"] == variants[arm] and
                         doc.setdefault("browser", meta["browser"]) == meta["browser"], "Source or browser change")
                    await ctx.service_workers[0].evaluate("p=>chrome.storage.local.set({profile:p})", FACTS)
                    url = HOST + "/application/" + task
                    fixtures[url] = markup(task)
                    await browser.load_fixture(page, url)
                    await ui.goto(endpoint)
                    await ui.wait_for_function(browser.READY, timeout=8000)
                    await ui.evaluate(TRACE)
                    trial = dict(task=task, arm=arm, steps=[])
                    sent = []
                    for step, moves in actions(task):
                        sent.extend(moves)
                        record = await drive(page, ui, step, task, sent)
                        trial["steps"].append(record)
                        print(step, record["panel"]["school"], record["panel"]["review"], flush=True)
                    print(dict(check(trial)), flush=True)
                    rows.append(trial)
                finally:
                    await ctx.close()
                    shutil.rmtree(work)
    doc["summary"] = summarize(rows)
    save(doc, dest)


def save(doc, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x") as out:
        out.write(json.dumps(doc, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
    verify(dest)


def verify(src):
    doc = json.loads(src.read_bytes())
    with tempfile.TemporaryDirectory() as temp:
        _, variants = prepare(Path(temp))
        need(doc["inputs"] == inputs() and doc["browser"] and
             doc["panelDigests"] == {a: v["panel.js"] for a, v in variants.items()},
             "Wrong build or changed sources")
    need(doc["summary"] == summarize(doc["rows"]), "Computed counts changed")
    print(doc["summary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify", type=Path)
    action.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        need(not args.out.exists(), "Choose a fresh output")
        asyncio.run(run(args.out))
