# Fieldwork mail lab

Use this optional command-line tool to triage exported English job emails. It runs locally, independently of the extension. A message category suggests what to review. It cannot establish sender authenticity, which job was involved, whether a submission succeeded, or whether a particular extension filled a form. Keep these labels out of autofill completion scores.

## Run

Use Python 3.12 or later from the project root. Supply individual local files you have permission to read. The classifier uses the standard library.

```sh
python3 mail/classify.py "/path/to/first.eml" "/path/to/second.eml"
python3 -B mail/test_mail.py
python3 -B mail/evaluate.py
python3 -B mail/evaluate.py --baseline
python3 -B bench/mail_external/score.py
```

The first command prints one JSON object per file in argument order, such as `{"item":1,"category":"interview"}`. Output excludes file paths, names, addresses, subjects, bodies and links. The shell may retain the command line. The classifier skips symlinks and non-EML paths. Empty, unreadable or oversized files (over 2 MiB) produce `unreadable` and a nonzero exit status.

The parser prefers inline MIME text, checks agreement across available plain and HTML representations, and discards common reply quotations, hidden markup and attached content. It never connects to a mailbox, follows links, opens remote images, sends messages or controls the browser. HTML visibility and reply boundaries are approximate. Other languages, unusual templates, combined updates and incomplete exports can change the result. Review the original message before acting.

| Category | Meaning |
| --- | --- |
| received | Explicit receipt, successful submission or active review |
| incomplete | Draft, unfinished step or failed submission |
| interview | Interview invitation or confirmed appointment |
| assessment | Request to take a test or complete an exercise |
| action_required | Additional candidate task such as uploading a document |
| rejection | Employer declines to proceed |
| unrelated | Recognized unrelated notification or marketing |
| uncertain | Ambiguous, conflicting, forwarded or unsupported evidence |

A specific task or outcome takes precedence over a receipt. Conflicting current events go to review. Courtesy language alone is insufficient to count a receipt.

## Evaluation

The test driver builds synthetic MIME examples and shuffles them before running the classifier in a separate Python process. Only the message files and classifier are copied into each temporary working directory. Expected labels stay in separate JSON files. The evaluator checks fixture hashes, unique IDs, output fields, exact counts, positional alignment and agreement under reversal. Repeated cases are scored once. Every expected category contributes to the denominator. An uncertain response for a known event is a miss. The report includes false receipt counts, incorrect abstentions and confusion matrices. Hashes detect accidental edits. They do not prevent deliberate replacement of an entire test set.

See [first-pass.json](../results/mail/first-pass.json) for the initial policy and [evaluation.json](../results/mail/evaluation.json) for the second policy. The original developer wrote the first 72 scenarios before implementation. The 24-message paraphrase audit followed the initial policy freeze. It exposed three false receipt labels caused by trusting generic thanks. The revised policy requires explicit delivery or review evidence and broadens recognition of requests. Those 96 cases now serve as regressions. The blind set was authored separately after the revised classifier was frozen. All examples are synthetic. Treat each split as a diagnostic, especially where the sample is small.

| Synthetic split | Initial policy | Second policy | Second-pass false receipt labels |
| --- | ---: | ---: | ---: |
| Development | 42/42 | 42/42 | 0 |
| Challenge | 30/30 | 30/30 | 0 |
| Paraphrases | 12/24 | 23/24 | 0 |
| Independently authored blind test | Unavailable | 9/16 | 1 |

The independent test of the second policy is an indicator here of how results change with unfamiliar phrasing. The classifier abstained on five answerable messages, missed a task by assigning the receipt label, and misread a conflicting update as an incomplete application. Keep this experimental classifier in manual review. Any further tuning on this split requires a new independent test.

## Third revision shipped with Fieldwork

The first independent run scored 9/16. The next revision uses sentence-level checks for follow-up tasks, explicit invitations, delivery conflicts and non-job messages. All prior cases were available while editing this revision, so the 111/112 result in [revision-regression.json](../results/mail/revision-regression.json) is a regression score. The earlier two implementations remain in `history/`.

An independent author prepared 40 new synthetic messages across eight classes without viewing the classifier or previous data. The code and new cases were frozen before scoring. The [fresh results](../results/mail/external.json) were **23 of 40 correct**, with 14 excess abstentions and zero false receipt labels. Four explicit receipts were missed. Continue to review messages manually. The drop on unfamiliar wording is why the classifier stays outside the browser and the form completion metric. Replaying the new cases after looking at them would be a regression test.
