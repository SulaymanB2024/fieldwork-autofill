# Campus names and graduation date precision

This is an isolated follow-up to two reported blank answers. It applies to disposable copies of the frozen 0.3.3 archive. No code from the experiment runs on the fresh sample.

## Campus identity

The example school is "The University of Example at Springfield". The visible menu includes Example State University, University of Example - Springfield and University of Example - Shelbyville. The original exact matcher leaves the school blank. In the experiment only the Springfield row qualifies. Both names must explicitly identify a University of system and a separate named campus. The parser accepts an initial "The" and the separators "at" or a spaced dash. It preserves the complete name of the system and the place. Accents and directional words still matter. Multiple equivalent spellings in the same menu block the selection. A change of selected text after commitment must also pass the resolver.

A name alone cannot prove that two database identifiers correspond to the same physical campus. The prototype has intentionally narrow English syntax. It does not expand acronyms, guess the nearest campus or cache a provider's row IDs. Selected entries in custom menus have no guaranteed local Undo.

## Month precision

On the frozen build a plain text graduation prompt ending in MM/YYYY already produces 05/2028 from the fictional May 2028 profile. A native pattern can make an otherwise identical control ineligible. The experiment accepts an explicit participant-facing MM/YYYY or YYYY-MM mask with an agreeing literal numeric pattern. It checks native validity on a detached input. It keeps full dates, conflicting day instructions, unknown patterns, list providers and date picker structures for review. The remaining user-facing refusal may be identical across several causes. We have no evidence that the original reported page used the tested pattern.

## Reproduce

Run from the repository root. The first command exercises synthetic labels and option permutations. The installed comparison uses a reserved intercepted origin, offline Chrome, two independent readbacks, the selected menu row, and explicit event counts. Its cases were authored to test the changed logic. They cannot estimate frequency in live applications.

```sh
node bench/education_precision/check.cjs extension
python -B scripts/reap.py python -B bench/education_precision/installed.py --out .tmp/precision.json
python -B bench/education_precision/installed.py --verify .tmp/precision.json
```

### Native validation and the stored row

An initial pilot exposed an invalid fixture. It marked the ephemeral search input as natively required, then cleared it on selection. The choice appeared on screen while the browser still reported a missing value. The extension correctly left this for review. The installed comparison retains that precise condition as `invalid-search`. It must produce a validation stop, which never counts as a completed answer.

The separate valid widget marks its purpose with `aria-required`. Its option handler fills a local hidden selection field. The observer requires the exact displayed campus, clicked option index and stored identifier to agree at both readbacks. The fixture owns this identifier. The extension operates the visible menu. This exercises a local widget under controlled conditions. A real site's interpretation of its own identifier is outside these checks.
