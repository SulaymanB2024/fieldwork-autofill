# Implementation and experiment index

The project snapshot uses the [student time study at dcb50f5](https://github.com/SulaymanB2024/fieldwork-autofill/tree/dcb50f5668913d5ee78eeec4168fe79ca97636fb). Its last archived candidate is [0.3.3](../../versions/0.3.3.zip). This handoff keeps that extension and the frozen study files unchanged. The additional folders here are reference copies. To run a separate prototype with its original relative paths and dependencies, use its linked revision.

## Studies

| Revision | What to look at |
|---|---|
| [dffe9b7](https://github.com/SulaymanB2024/fieldwork-autofill/tree/dffe9b73ac566b0d4e2ce6525c6e4bd28865a2a9) | Historical 0.2.4 protocol. The 644-opening draw includes 584 public-platform and 60 Workday records. |
| [bf7149d](https://github.com/SulaymanB2024/fieldwork-autofill/tree/bf7149d6002628163cf3aca0df6f7cbe8ae1f8bb) | 0.3.0 panel timing through Fill, subsequent student work and model assumptions. |
| [8f60a01](https://github.com/SulaymanB2024/fieldwork-autofill/tree/8f60a0148fb710fdcfe8e2b7500886ac7d7f3c06) | 0.3.1 handoff costs by employer. See [the strategies](../../bench/value/STRATEGY_COSTS.md) before choosing a manual baseline. |
| [0f5a7c6](https://github.com/SulaymanB2024/fieldwork-autofill/tree/0f5a7c68b97b16e4590d6ea2aef10e7fc2fd5719) | Four conditions for startup and form traversal. [Results](../../results/navigation/). |
| [300e8b9](https://github.com/SulaymanB2024/fieldwork-autofill/tree/300e8b951d61e0bdb8a97a6f8c6e3a5fd5486761) | Independent 0.3.0 review. [Original findings](../../docs/review-0.3.0.md) and [reproduction tests](../../tests/review/). Count failures against their exact revision. |

## Beyond the original four systems

[ba70914](https://github.com/SulaymanB2024/fieldwork-autofill/tree/ba709143a7b6d10b7ca65526aa341820e6c786d1) compares SAP SuccessFactors, iCIMS, ADP, Oracle and UKG. Read the [scope](results/ats/README.md), [table](results/ats/table.md), [records](results/ats/results.json) and [fixtures](bench/ats/). The index contained 97 SuccessFactors employers with 374 listings and 96 iCIMS employers with 383 listings. In the SuccessFactors account-screen copy, a password guard prevented all five supported fills. The study used offline pages, with observed and assumed layouts distinguished. It never verified what happens after account creation.

## Résumé import

[a7ba4dd](https://github.com/SulaymanB2024/fieldwork-autofill/tree/a7ba4ddfcda176ed1cce26666f99abfc7188f4d9) includes a [local parser, layout cases and scores](prototypes/resume/README.md). Field precision was 92.5% and 90.9% on two blind sets of ten layouts. Only three and four résumés respectively had no incorrect value. Keep the source line and get row-level confirmation before reusing imported facts. The tuned development set overstates performance on unfamiliar layouts.

## Experimental work outside the archived candidate

- [3ac1656](https://github.com/SulaymanB2024/fieldwork-autofill/tree/3ac165663554ff3faae0446041002f01a6e1dc3f) and [1cd04fc](https://github.com/SulaymanB2024/fieldwork-autofill/tree/1cd04fc13b8c333e50f553c974bc2ea0cde8b93e) target Greenhouse education selectors, unanswered menus and search placeholders.
- [78eda04](https://github.com/SulaymanB2024/fieldwork-autofill/tree/78eda04d4cb70e49ada78e17277b96b68eac79d8) explores menu speed, progress updates and cover letters.
- A [separate lab comparison](https://github.com/SulaymanB2024/fieldwork-autofill/compare/e664728a5f237e61a3f2938de03e13e3d955c30f...c78c43f294662eecfd4554d3d630ad389e566b96) used a collection of 9,366 questions from 505 forms and a blind subset of 420 questions. The contributor reported an increase from 169 to 190 correct and a reduction from 86 to 64 misses, along with an increase from 15 to 18 wrong answers and from 8 to 13 answers where the field should have remained blank. Reported precision fell from 88% to 86%. The private label set was unavailable for independent verification. These are question-level replay results.
- [6fae08f](https://github.com/SulaymanB2024/fieldwork-autofill/tree/6fae08f7e44904025d2ce4929dffcec74640251a) is an unfinished 0.4.0 popup prototype. Its permissions and test coverage differ from the archive. There is no verified live score or estimate of time saved for this prototype.

## What to preserve in future comparisons

Use the same student facts and page, run builds in alternating order and retain every failure. Record whether each write still belongs to the right question after the page changes. Report field accuracy, remaining work, form readiness and elapsed time separately. A candidate that appears faster by skipping a required answer creates more work for the student.
