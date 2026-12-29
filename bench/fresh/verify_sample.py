"""Offline consistency checks for the 2026-12-29 draw. Never opens a browser or reads fill results."""
import json
from collections import Counter

import key
import sample

HERE, OUT = key.HERE, key.OUT
FIXTURES = {
    HERE / "sample.json": "8b8a06c204a994a97c34849d69e067d42de93cbf06a58d11b6e1a88eaf3b9bc3",
    HERE / "sources.json": "1c400d76ede8c47d8b99049ce8e1f5c534df2963d2f43d6971c3186e10bd859e",
    HERE / "preflight-retry.json": "5f70e2bfe3d1b0994c06636462b867529f9ad9ab1fb10664381c29cc60e16a61",
    HERE / "reviewed.json": "8a8c948133cc4ee29bef67853f5c5c1ca35936462e9e281baec995150cc1863c",
    HERE / "oracle.json": "0c87d3775d64d376aa2c8853b2252aa22f990363860551747f0d99d399a28a44",
    HERE / "localized-key.json": "8f66e5726ee73cf13354b263d898601227591b3696294fd83140edcc6e6acd9c",
    OUT / "preflight.json": "1b8282756f5dba6a40e62884bb3daad548e2955adbc45e5fe18a113ddb0b80aa",
    OUT / "preflight-rechecks.json": "506b50ea01749bce1bde0076fe736b1b96419e29062aa02b3e6548888327199b",
    OUT / "preflight-resolved.json": "e0557dcb5327a04d4e277719cbfb2af8a9f1c65cfc0766872efc988924b0bf7f",
    OUT / "localized.json": "4fbeed9c0ffc275c9998dbecc5f8022e790f98199e353bdf247d8bdb5a6d55f7",
}


def index(rows):
    by_id = {r["page_id"]: r for r in rows}
    assert len(by_id) == len(rows), "Duplicate page ID"
    return by_id


def check_draw():
    source = key.read(HERE / "sources.json")
    assert source["sample_sha256"] == FIXTURES[HERE / "sample.json"]
    draw = key.read(HERE / "sample.json")
    assert len(index(draw)) == 168
    prior = key.read(HERE.parent / "live/panel.json")
    seen = {sample.norm(r["employer"]) for r in prior}
    seen.update(t[1] for r in prior if (t := sample.target(r["url"])))
    assert seen == set(source["excludedKeys"])
    for r in draw:
        names = {sample.norm(r["employer"]), r["board"]}
        assert not seen.intersection(names), r["page_id"]
        assert sample.target(r["url"]) == (r["site"], r["board"], r["url"])
        seen.update(names)
    for site, (primary, reserve) in source["primaryAndReserve"].items():
        assert Counter(r["reserve"] for r in draw if r["site"] == site) == {
            False: primary, True: reserve
        }
    return index([r for r in draw if r["site"] != "Workday"])


def check_access(panel):
    originals = index(key.read(OUT / "preflight.json"))
    retries = index(key.read(OUT / "preflight-rechecks.json"))
    resolved = index(key.read(OUT / "preflight-resolved.json"))
    assert list(originals) == list(panel) == list(resolved)
    eligible = {p for p, r in originals.items() if not r["fields"] and
                r["status"] in {"unconfirmed", "error"}}
    assert set(retries) == eligible and len(eligible) == 6
    for p, r in originals.items():
        for attempt in [r] + ([retries[p]] if p in retries else []):
            assert panel[p].items() <= attempt.items(), p
            if attempt["status"] == "application":
                assert attempt["submitVisible"] and len(attempt["fields"]) >= 3, p
                assert attempt["http"] < 400, p
        if p in retries:
            assert retries[p]["attempt"] == 2
        accepted = p in retries and retries[p]["status"] == "application"
        assert resolved[p] == (retries[p] if accepted else r)
    return originals, resolved


def check_keys(resolved):
    reviewed = key.read(HERE / "reviewed.json")
    full = key.read(HERE / "oracle.json")
    ids = list(resolved)
    for base in range(0, len(ids), 30):
        stem = f"{base // 30 + 1:02}"
        questions = OUT / "blocks" / f"{stem}.json"
        answers = HERE / "keys" / f"{stem}.json"
        lock = key.read(HERE / "keys" / f"{stem}.lock.json")
        paths = {"sample": HERE / "sample.json", "inventory": HERE / "inventory.js",
                 "profile": HERE / "profile.json", "key_code": HERE / "key.py",
                 "observations": questions, "oracle": answers}
        assert lock == {k + "_sha256": key.hashfile(p) for k, p in paths.items()}
        block = [resolved[p] for p in ids[base:base + 30]]
        assert key.read(questions) == block
        assert key.read(answers) == {r["page_id"]: full[r["page_id"]]
                                     for r in block if r["status"] == "application"}
    assert set(full) == {p for p, r in resolved.items() if r["status"] == "application"}
    assert set(reviewed) <= set(full)
    for p, fields in full.items():
        assert fields == key.key(resolved[p], reviewed), p
        assert len(fields) == len({f["uid"] for f in fields})
        assert set(reviewed.get(p, {})) <= {f["uid"] for f in fields}
        assert any(f["required"] and f["category"] == "known" for f in fields)
        assert len(fields) == len(resolved[p]["fields"])
    [extra] = key.read(OUT / "localized.json")
    assert extra["page_id"] == "FG020" and extra["page_id"] not in full
    assert extra["localizedSubmit"] == "Envoyer ma candidature"
    assert extra["localizedSubmit"] in extra["buttonLabels"]
    localized = key.read(HERE / "localized-key.json")
    assert [f["uid"] for f in localized["FG020"]] == [f["uid"] for f in extra["fields"]]
    return full


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization so assertions execute.")
    for path, digest in FIXTURES.items():
        assert key.hashfile(path) == digest, str(path)
    panel = check_draw()
    originals, resolved = check_access(panel)
    full = check_keys(resolved)
    rows = [field for fields in full.values() for field in fields]
    counts = Counter(f["category"] for f in rows)
    required = Counter(f["category"] for f in rows if f["required"])
    assert counts == {"known": 1011, "review": 1012, "file": 177, "essay": 79}
    assert required == {"known": 697, "review": 546, "file": 111, "essay": 51}
    print(json.dumps({
        "draw_without_workday": len(panel),
        "initial_status": Counter(r["status"] for r in originals.values()),
        "resolved_status": Counter(r["status"] for r in resolved.values()),
        "controls": len(rows), "categories": counts, "required": required,
        "forms_with_required_files": sum(any(f["category"] == "file" and f["required"]
                                              for f in fs) for fs in full.values()),
        "forms_with_only_known_required_fields": sum(all(f["category"] == "known"
                                                          for f in fs if f["required"])
                                                       for fs in full.values())
    }, indent=2))


if __name__ == "__main__":
    main()
