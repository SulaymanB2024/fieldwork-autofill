"""Independent scoring of anonymous positional predictions on frozen synthetic mail."""
import argparse
from email.message import EmailMessage
from email import policy
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "fixtures"
CATEGORIES = ("received", "action_required", "incomplete", "interview", "assessment",
              "rejection", "unrelated", "uncertain")


def load(prefix="", lock="LOCK.sha256"):
    for line in (DATA / lock).read_text().splitlines():
        digest, name = line.split()
        if sha256((DATA / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Fixture mismatch. Original results cannot be compared.")
    items = json.loads((DATA / (prefix + "messages.json")).read_text(encoding="utf-8"))
    answers = json.loads((DATA / (prefix + "oracle.json")).read_text(encoding="utf-8"))
    if len(items) != len(answers) or {x["id"] for x in items} != set(answers):
        raise ValueError("Missing or duplicate case IDs")
    if any(x["expected"] not in CATEGORIES for x in answers.values()):
        raise ValueError("Invalid expected outcome")
    return items, answers


def render(item, index):
    msg = EmailMessage()
    msg["Subject"] = item["subject"]
    msg["From"] = "Team <contact@example.invalid>"
    msg["To"] = "private-canary-1@example.invalid"
    fmt = item["format"]
    text = item["body"]
    if fmt == "html":
        msg.set_content(text, subtype="html", cte="quoted-printable")
    else:
        msg.set_content(text, cte=("base64", "quoted-printable")[index % 2])
    if fmt == "attachment":
        msg.add_attachment(b"Your application was received.", maintype="text",
                           subtype="plain", filename="status.txt")
    if fmt == "alternative":
        msg.add_alternative("<p>" + text + "</p>", subtype="html")
    return msg.as_bytes(policy=policy.SMTP)


def predict(items, code):
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".run-") as td:
        run = Path(td)
        # The CLI receives only MIME bytes through neutral, shuffled file names.
        (run / "classify.py").write_bytes(code)
        names = []
        for i, item in enumerate(items):
            name = f"sample-{i}.eml"
            (run / name).write_bytes(render(item, i))
            names.append(name)
        proc = subprocess.run([sys.executable, "-I", "-B", "classify.py", *names],
                              capture_output=True, cwd=run, timeout=30, check=False)
    if proc.returncode or proc.stderr:
        raise ValueError("Classifier failed or emitted unexpected diagnostics")
    rows = [json.loads(line) for line in proc.stdout.splitlines()]
    if len(rows) != len(items):
        raise ValueError("Wrong number of predictions")
    for i, row in enumerate(rows, 1):
        if (set(row) != {"item", "category"} or row["item"] != i
                or row["category"] not in CATEGORIES):
            raise ValueError("Format, order or privacy validation failed")
    return [row["category"] for row in rows]


def summarize(rows):
    def counted(expected, predicted):
        return sum(1 for r in rows if r["expected"] == expected and r["predicted"] == predicted)

    matrix = {label: {k: counted(label, k) for k in CATEGORIES} for label in CATEGORIES}
    total = len(rows)
    correct = sum(matrix[x][x] for x in CATEGORIES)
    by_slice = {}
    for tag in sorted({r["slice"] for r in rows}):
        subset = [r for r in rows if r["slice"] == tag]
        by_slice[tag] = {"correct": sum(x["expected"] == x["predicted"] for x in subset),
                         "total": len(subset)}
    return {
        "correct": correct, "total": total, "accuracy": round(correct / total, 5),
        "false_receipts": sum(matrix[k]["received"] for k in CATEGORIES if k != "received"),
        "missed_receipts": sum(matrix["received"][k] for k in CATEGORIES if k != "received"),
        "incomplete_as_received": matrix["incomplete"]["received"],
        "abstentions": sum(matrix[k]["uncertain"] for k in CATEGORIES),
        "false_abstentions": sum(matrix[k]["uncertain"] for k in CATEGORIES if k != "uncertain"),
        "expected_uncertain": sum(matrix["uncertain"].values()),
        "by_slice": by_slice, "expected_rows_predicted_columns": matrix, "cases": rows,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", choices=["dev", "challenge", "paraphrase", "blind", "all"],
                   default="all")
    p.add_argument("--baseline", action="store_true", help="Replay the first policy on its original cases")
    args = p.parse_args()
    items, answers = load()
    extra, labels = load("paraphrase-", "PARAPHRASE.sha256")
    if not set(labels).isdisjoint(answers):
        raise ValueError("Duplicate paraphrase IDs")
    items.extend(extra)
    answers.update(labels)
    code = (ROOT / ("history/first_pass.py" if args.baseline else "classify.py")).read_bytes()
    splits = ["dev", "challenge", "paraphrase"]
    if args.baseline and args.split == "blind":
        p.error("The original classifier predates the independent blind set")
    if not args.baseline:
        guests, key = load("blind-", "BLIND.sha256")
        if not set(key).isdisjoint(answers):
            raise ValueError("Duplicate blind IDs")
        items.extend(guests)
        answers.update(key)
        splits.append("blind")
    if {x["split"] for x in answers.values()} != set(splits):
        raise ValueError("Missing or invalid split")
    results = {
        "scope": "Synthetic English exports. One message per case. No real mailbox.",
        "classifier_sha256": sha256(code).hexdigest(),
        "fixture_lock_sha256": sha256((DATA / "LOCK.sha256").read_bytes()).hexdigest(),
        "paraphrase_lock_sha256": sha256((DATA / "PARAPHRASE.sha256").read_bytes()).hexdigest(),
        "scoring": "8-class exact match. Incorrect abstentions and missing decisions do not pass.",
        "splits": {}
    }
    if not args.baseline:
        results["blind_lock_sha256"] = sha256((DATA / "BLIND.sha256").read_bytes()).hexdigest()
    for split in (splits if args.split == "all" else [args.split]):
        subset = [x for x in items if answers[x["id"]]["split"] == split]
        random.Random(1999).shuffle(subset)
        predicted = predict(subset, code)
        # Repeat under a different ordering and transfer encoding to detect indexing errors.
        again = predict(list(reversed(subset)), code)
        if predicted != list(reversed(again)):
            raise ValueError("Predictions changed when examples moved")
        rows = [dict(id=x["id"], **answers[x["id"]], predicted=y)
                for x, y in zip(subset, predicted, strict=True)]
        results["splits"][split] = summarize(sorted(rows, key=lambda r: r["id"]))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
