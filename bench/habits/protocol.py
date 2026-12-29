"""Fixed authored visits and applicant choices for the same-site exercise.

All data are synthetic. The pass criteria live in verify.py and never consult the
extension's internal classification, success statuses or answer predictions.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "0.3.0"
ARCHIVE = ROOT / "versions" / (VERSION + ".zip")
SHA256 = "2f057852bcf5bf07c14b70968ef00ffa208810e90ab16874863fce87562908bc"
RESULT = ROOT / "results" / "habits" / VERSION / "browser.json"
AUTH = "http://localhost/*"
BASE = "http://localhost/student/apply"
DELAY_MS = 800
COMMON = {"given":"Casey", "surname":"Example", "campus":"casey@campus.example"}
URLS = {"showcase":"https://casey.example/design", "code":"https://dev.example/casey"}
MANUAL_EDIT = "https://casey.example/new-work"
LABEL = {"showcase":"Showcase URL", "code":"Code repository URL", "duplicate":"Showcase URL"}
LINK = {"showcase":"portfolio","code":"github"}
SHORTCUT = {"showcase":"p","code":"g"}
PROFILE = {
    "firstName":COMMON["given"], "lastName":COMMON["surname"],
    "schoolEmail":COMMON["campus"], "student":True,
    "portfolio":URLS["showcase"], "github":URLS["code"],
}
# Eight different openings under one application path. The two prompts can
# change order or appear alone. Query strings change, the effective path does not.
OPENINGS = (
    ("prototyping",("showcase","code")),
    ("interaction",("code","showcase")),
    ("accessibility",("showcase","code")),
    ("illustration",("showcase",)),
    ("research",("code","showcase")),
    ("test-tools",("code",)),
    ("creative-coding",("showcase","code")),
    ("visualization",("code","showcase")),
)


@dataclass(frozen=True)
class Visit:
    arm: str
    name: str
    slots: tuple[str,...]
    step: int
    mode: str

    @property
    def url(self):
        base = BASE + ("-elsewhere" if self.mode in {"review-save","review-check"} else "")
        return base + "?opening=" + self.name

    @property
    def repeat(self):
        return self.step>1 or self.arm=="checks"

    @property
    def teaches(self):
        return self.mode in {"teach","review-save"}

    @property
    def first_link(self):
        return self.teaches and self.step==1


def visits():
    for arm in ("manual","learn"):
        for i,(role,slots) in enumerate(OPENINGS,1):
            mode = "manual" if arm=="manual" else "teach" if i<=2 else "reuse"
            yield Visit(arm,role,slots,i,mode)
    # A different path on the same host. Save as a suggestion, leave automatic
    # reuse unchecked on both confirmations, then observe an ordinary fill.
    yield Visit("checks","new-path",("showcase",),1,"review-save")
    yield Visit("checks","save-again",("showcase",),2,"review-save")
    yield Visit("checks","no-auto",("showcase",),3,"review-check")
    yield Visit("checks","repeat-label",("showcase","duplicate"),4,"duplicate")
    yield Visit("checks","new-owner",("showcase",),5,"owner")
    yield Visit("checks","typed-after-scan",("showcase","code"),6,"edit")
    yield Visit("checks","withdraw",("showcase","code"),7,"undo")
    yield Visit("checks","after-withdrawal",("showcase","code"),8,"revoked")


def fixture(visit):
    fields = "".join(
        f'<label>{LABEL[key]}<input type="url" required id="{key}"></label>'
        for key in visit.slots
    )
    return f"""<!doctype html><html lang=en><meta charset=utf-8>
<title>Design practicum · {visit.name}</title>
<style>body {{font:17px system-ui}} label,input,select {{display:block;margin:8px}} input,select {{width:360px}}</style>
<h1>Design practicum · {visit.name}</h1>
<form autocomplete="off">
<label>First name<input required id=given></label>
<label>Last name<input required id=surname></label>
<label>Student email<input type=email required id=campus></label>
{fields}
<p id=explanation></p>
<label>Do you need visa sponsorship?<select id=declaration>
<option value="">Choose</option><option>Yes</option><option>No</option></select></label>
<label><input id=consent type=checkbox>I agree to receive updates</label>
<button type=submit>Submit application</button>
</form></html>"""


def hashes():
    here = Path(__file__).resolve().parent
    return {name:sha256((here/name).read_bytes()).hexdigest()
            for name in ("protocol.py","verify.py","browser.py")}
