"""Verify the archived browser observations offline, using only Python stdlib."""
from __future__ import annotations

from collections import Counter
import argparse
import json
from hashlib import sha256
from pathlib import Path

if __package__:
    from . import protocol as p
else:
    import protocol as p


def check(ok, message):
    if not ok:
        raise ValueError(message)


def expected(v):
    empty = {k:"" for k in (*p.COMMON, *v.slots, "declaration")}
    empty["consent"] = False
    supplied = {k:p.URLS[k] for k in v.slots if k in p.URLS}
    filled = {**empty, **p.COMMON}
    if v.mode in {"reuse","undo","edit"}:
        filled.update(supplied)
    if v.mode=="edit":
        filled["showcase"] = p.MANUAL_EDIT
    final = filled.copy()
    if v.mode in {"manual","teach","review-save"}:
        final.update(supplied)
    if v.mode=="undo":
        final = empty.copy()
    return {"before":empty, "fill":filled, "final":final, "delayed":final}


def expected_actions(v):
    panel = (["pointer:rescan"] if v.repeat else []) + ["pointer:fill"]
    app = []
    if v.mode in {"manual","edit"}:
        for i,k in enumerate(v.slots if v.mode=="manual" else ("showcase",)):
            app.extend(["pointer:"+k if i==0 else "key:Tab:"+v.slots[i-1], "insert:"+k])
    if v.teaches:
        for k in v.slots:
            name = p.LABEL[k]
            if v.first_link:
                panel.extend(["pointer:open:"+name, "key:Tab:open:"+name, "key:"+p.SHORTCUT[k]+":link:"+name])
            if v.mode=="teach":
                panel.append("pointer:auto:"+name)
            panel.append("pointer:apply:"+name)
    if v.mode=="undo":
        panel.append("pointer:undo")
    return {"panel":panel, "app":app}


def verify_visit(v,row):
    where = v.arm+" / "+v.name
    def require(test, note):
        check(test,where+" · "+note)
    require((row["arm"],row["name"],row["url"])==(v.arm,v.name,v.url),"visit mismatch")
    require(row["actions"]==expected_actions(v),"unaccounted browser inputs")
    require(row["elapsed_check_ms"]>=p.DELAY_MS,"insufficient observation")
    require(row["values"]==expected(v),"independent form values disagree")
    require(row["required"]==[*p.COMMON,*v.slots],"changed mandatory inventory")
    require(row["submits"]==row["submit_clicks"]==0,"submit activity")
    require(row["valid"]==(v.mode in {"manual","teach","reuse","review-save","edit"}),
            "unexpected validity")
    require(row["quiet"],"late input event")
    require(row["owner_change"]==(v.mode=="owner"),"context probe mismatch")
    # Reconcile every input, including changes that later disappeared.
    final = expected(v)
    records = []
    for k,val in final["fill"].items():
        if val:
            records.append((k,val,v.mode=="edit" and k=="showcase"))
    for k,val in final["final"].items():
        if val!=final["fill"][k]:
            records.append((k,val,v.mode=="manual"))
    observed = Counter((x["id"],x["value"],x["trusted"]) for x in row["writes"])
    require(observed==Counter(records),"transient, missing or unexpected write")
    if v.arm!="checks":
        require(row["saved_links"]==(0 if v.arm=="manual" else len(p.URLS)),
                "unexpected number of saved links")
    require(not row["cross_site"],"cross-site feature must stay off")


def summarize(rows):
    schedule = list(p.visits())
    check(len(rows)==len(schedule),"wrong number of visits")
    arms = {key:[] for key in ("manual","learn")}
    probes = []
    for v,r in zip(schedule,rows):
        verify_visit(v,r)
        if v.arm=="checks":
            probes.append(v.name)
            continue
        actions = r["actions"]["panel"] + r["actions"]["app"]
        arms[v.arm].append({
            "opening":v.name,
            "panel_common":sum(x in {"pointer:fill","pointer:rescan"} for x in actions),
            "link_work":sum(x not in {"pointer:fill","pointer:rescan"} for x in actions),
            "actions":len(actions),
            "links_after_fill":sum(bool(r["values"]["fill"][q]) for q in v.slots),
            "links_after_review":sum(bool(r["values"]["delayed"][q]) for q in v.slots),
            "stable_required":sum(bool(r["values"]["delayed"][q]) for q in r["required"]),
            "insertions":sum(x.startswith("insert:") for x in actions),
        })
    cumulative, total = [], 0
    for manual,learn in zip(arms["manual"],arms["learn"]):
        total += manual["actions"]-learn["actions"]
        cumulative.append(total)
    def summed(items):
        return {key:sum(x[key] for x in items) for key in items[0] if key!="opening"}
    return {
        "visits":arms,
        "by_arm":{key:{"first_two":summed(vals[:2]), "later":summed(vals[2:]), "all":summed(vals)}
                  for key,vals in arms.items()},
        "cumulative_actions_avoided":cumulative,
        "first_net_reduction":next((i for i,x in enumerate(cumulative,1) if x>0),None),
        "checks":probes,
    }


def verify(report):
    check(report["archive"]==p.SHA256==sha256(p.ARCHIVE.read_bytes()).hexdigest(),"archive mismatch")
    check(report["version"]==p.VERSION and report["scripts"]==p.hashes(),"source mismatch")
    check(report["offline"] and report["browser"] and not report["unexpected_requests"],
          "unexpected browser environment")
    check(report["served"]==[v.url for v in p.visits()],"request sequence mismatch")
    check(report["starting_memory"]==[0,0],"nonempty starting history")
    check(report["summary"]==summarize(report["rows"]),"summary mismatch")
    return report["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", nargs="?", type=Path, default=p.RESULT)
    summary = verify(json.loads(parser.parse_args().report.read_text()))
    for arm,parts in summary["by_arm"].items():
        print(arm,parts["all"]["actions"],"actions,",parts["all"]["stable_required"],
              "correct stable mandatory controls")
    print("Cumulative actions avoided",summary["cumulative_actions_avoided"])
    print("Additional checks",len(summary["checks"]))


if __name__=="__main__":
    main()
