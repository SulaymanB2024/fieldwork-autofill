# Evidence and limits

## What was inspected

The five packages came from the earlier Chrome Web Store download. Versions and Store links appear below and in the package inventory. The sample was chosen from job autofill listings by visible user counts. It is a fixed sample, without a claim that this is a current global top five. All observations refer to these builds. The analysis used local files only. No extension was loaded into Chrome, no applicant data was supplied, and no actual ATS or vendor answer service was tested.

| Build | JavaScript files | Main evidence | Focused REA inputs |
|---|---:|---|---:|
| [Simplify 3.1.20](https://chromewebstore.google.com/detail/simplify-copilot-autofill/pbanhockgagggenencehbnadejlgchfc) | 13 | Main content, page and background scripts, packaged rules | 17 |
| [Jobright 1.29.1](https://chromewebstore.google.com/detail/jobright-autofill-%E2%80%93-insta/odcnpipkhjegpefkfplmedhmkmmhmoko) | 20 | Content loader, helper, background and adapter factory | 25 |
| [SpeedyApply 2.29.0](https://chromewebstore.google.com/detail/speedyapply-job-applicati/mbgjopdedgonlbpikjfibkccpmhjbnag) | 10 | Content dispatch, background, matching and response storage | 24 |
| [Huntr 2.0.45](https://chromewebstore.google.com/detail/huntr-job-search-tracker/mihdfbecejheednfigjpdacgeilhlmnf) | 6 | Main content, background, dedicated frame interpreter | 19 |
| [Careerflow 2.20.14](https://chromewebstore.google.com/detail/careerflow-ai-job-applica/iadokddofjgcgjpjlfhngclhpmaelnli) | 3 | Content bundle, configuration and question handlers | 15 |

## Where REA helped and where it stopped

1. **Inventory.** The 52 JavaScript files contain roughly 21.5 million tokens using the o200k_base tokenizer. The earlier size estimate omitted non-JavaScript configuration. Targeted parsing included Simplify's roughly 61 MiB JSON fallback. Counts of field keys use the literal first element of each top-level mapping. The per-rule count deduplicates each key within a rule. [S05]
2. **Single-file probes.** REA 7.2.0 ran in structure-only mode on seven selected inputs across the sample. Huntr's frame bundle, Simplify's small loader and a Jobright submission helper returned nonzero syntax-tree counts. Four large targets reached the member-mutation analysis limit of 524,288 alias states. These were the main Simplify script, Jobright helper, SpeedyApply content script and Careerflow content bundle. A summary reporting zero parse failures can still contain an interrupted analysis. All seven are recorded, including partial results.
3. **Source reading.** Analysts followed the client logic in original or locally formatted files and recorded small unique anchors in the originals. Static source and configuration provide the behavioral evidence. A single anchor locates the surrounding block. A cross-file inference can require several anchors. The review was targeted, so an unobserved feature may exist elsewhere.
4. **Focused probes.** Acorn parsed source as inert syntax. For each eligible anchor, the analysis selected a containing function or method of manageable size, wrapped it as a parenthesized expression or class member and deduplicated identical ranges within a file. REA ran its complete semantic mode on 100 resulting inputs, with zero parse failures. Some inputs contain nested functions analyzed in other extracts. Counts overlap and cannot rank complexity. The original scope, imports and framework are absent from isolated functions. REA marks semantic coverage as unknown. The graph does not prove runtime reachability, and some citations rely entirely on direct reading.
5. **Cross-check.** REA's timer nodes helped locate waits for closer inspection. The extract covering Huntr's select and several custom controls contains four timer nodes, while SpeedyApply's save-on-transition extract contains one. Following their actual branches distinguishes fixed menu delays from a deadline that gates learning. Counting timers would not measure either extension's latency. [H11] [H12] [H13] [P17]
6. **Integrity.** The inventory records SHA-256 for 52 JavaScript files, five manifests and the separate Simplify configuration. All 132 citation strings were checked for a single match in the referenced file and their exact byte ranges were verified. All 100 wrapped probe inputs were reconstructed and hash checked. This verifies the locations and inputs, independently of the engineering interpretations.

## How to use the evidence

Each two-digit reference has a product prefix. S denotes Simplify, J Jobright, P SpeedyApply, H Huntr and C Careerflow. Start and end offsets are zero-based UTF-8 bytes with the end excluded. Line numbers start at one. A minified file can have an entire implementation on one line. Search for the short literal anchor or use the byte range in the exact build. Read the enclosing branch and its callers before generalizing.

The design recommendations and test outcomes are proposals. The reviewed clients can consume remote settings and feature flags that vary with account, rollout or layout. They expose request shapes and local handling. They cannot establish the server model, training, internal prompts, retention policy, live configurations, conversion rates or applicant outcomes. Titles such as “best reference” express a judgment about a mechanism visible in this sample.
