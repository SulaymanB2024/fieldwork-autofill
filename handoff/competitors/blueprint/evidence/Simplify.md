# Simplify · reconciliation after the page changes

**Scope.** Static tracing of version 3.1.20. The most transferable finding is how the client distinguishes a requested change, a change visible in the page’s data and a control that can actually receive input. The code treats those as different events. These observations cover specific branches in the packaged release. No completion rates or live site behavior were measured.

## Workday · when a new job row appears late

**Entry conditions.** The specialized path handles indexed employment records in a particular Workday section layout. It looks for an accessible section group and, when present, the expected add button. It excludes a separate layout identified by an explicit work-experience section or automation IDs prefixed with the work-experience name. It records the current URL, a collection scope and a logical row ID. Applying the same interpretation to every Workday form would overstate the evidence. [S26]

**Reconciliation sequence.** The page helper keeps per-collection state. A read can report a row missing without modifying the page. A separate operation can add the row. An extra-row query excludes IDs already bound to profile positions within the supplied profile length. [S27]

| Event | Observed decision |
|---|---|
| First read | Bind the existing ordered row IDs to profile indexes by position. [S28] [S29] |
| Next missing position | Require earlier positions to be resolved. Record the current ordered IDs and requested position before requesting one addition. [S28] |
| New read while the sequence is unchanged | Keep waiting. A pending request suppresses another addition. [S28] |
| Exactly one new ID at the end | Commit the new binding only if the previous prefix is intact and the add operation did not throw. [S29] |
| Reorder, multiple insertions or a changed sequence after a thrown add | Record an ambiguous outcome as a conflict. A thrown add with an unchanged sequence stays pending. [S29] |
| Previously bound row removed | An ordinary lookup can report conflict. A fresh pass with no pending add may rebuild bindings by position. [S30] |
| Collection replaced | A mismatched expected scope returns a changed result before attempting another addition. [S31] |

The content side checks cancellation, the URL, section connectivity and scope while waiting. A ready result must agree with the discovered row ID and the corresponding group element must still be connected. The code refreshes input maps, waits one group interval, then checks cancellation and refreshes again. A timeout can report that the existing row is still loading. A conflict asks the user to run autofill again for review. The separate extra-entry scan can inspect up to 50 additional positions with no profile value when extra claiming is enabled and no limit is set. This discovery loop does not establish that existing rows are deleted. [S32] [S33]

**Counterexample.** Assume two existing row IDs A and B, then a requested addition. If the site returns A, C, B, a simple count check would succeed. The prefix check rejects it. If instead the user independently adds C at the end, the observed sequence A, B, C is compatible with the pending operation. Sequence evidence alone cannot prove authorship. Likewise, initial positional binding does not establish that an existing record belongs to the corresponding employer.

**Design implication.** Retain a pending operation until it is reconciled. Before writing children, compare meaningful existing values such as company, role and date range. If those disagree, preserve the row and ask the applicant which record it represents. Test a delayed addition, a concurrent manual addition, a reordered list and a replacement of the entire section independently.

## File controls · what counts as confirmation

For an ordinary detached mapped control, the client first tries to find a replacement. A selector can opt into rechecking at roughly 100 ms intervals. In this snapshot the explicit 12-second remount setting belongs to the Oracle Cloud experience employer-name path. It is a specific exception. [S34] [S35]

The file path has different safeguards. A generic replacement search rejects multiple candidates or a candidate previously known as another matching input. The writer associates the newly created file with its receiving control. One confirmation branch can succeed while the original control remains connected. On detachment, another branch checks for the identical file on a replacement or looks for new receipt evidence. That observation loop starts with roughly three seconds and can extend to twenty seconds when processing indicators appear. [S36] [S37] [S38]

On a later attempt, an empty file input can still count as handled. The cached receipt path checks the source, filename aliases, current scoped input, visible evidence such as a matching name or preview, and local invalid indicators. A filename cache alone would miss the distinction between a consumed upload and a cleared field. None of these checks demonstrates a durable server-side attachment. [S39]

### Greenhouse · one narrow recovery path

After an initially successful file operation, this branch requires a connected Greenhouse input whose first file belongs to that control. It looks for a specific error mentioning an undefined upload method, polling every 100 ms for up to two seconds. Detachment or no matching error leaves the initial result in place. A general file-size rejection does not trigger this particular recovery. [S40] [S41]

The recovery requests résumé text, preferring a matching preview where available, with a second path through the matching candidate résumé. It requires at least 120 characters. It can open a text alternative and wait up to two more seconds for its textarea. When writing, it sends input and change notifications and checks text equality after 300 ms. **A different nonempty textarea is preserved and the helper returns success.** That outcome cannot prove that this résumé was inserted. [S41] [S42] [S43]

**Design implication.** Track the requested document separately from the result. Distinguish existing content preserved, file selected, visible receipt observed, text fallback confirmed and unresolved error. A text fallback alters document formatting. Offer it for explicit applicant review.

## Correction proposals · distinguish an edit from a durable preference

The packaged settings list eight writable keys and disable the correction prompt. Enabling it also depends on the user’s visibility preference. The code leaves open whether users saw a prompt. [S44] [S47]

The builder checks key eligibility and abstains for a static selector value, tutorial, missing profile, absent or multiple live values, or an unchanged answer. The resolver can reject ambiguous aliases or a disagreement between local and canonical mappings. Boolean handling recognizes inverted option meanings. A typed correction object captures the previous and proposed value along with the question context. [S45] [S46]

**Design implication.** Keep one-application edits local by default. For example, “Do you require sponsorship?” and “Can you work without sponsorship?” can give the same visible answer opposite meanings. A proposed profile change should show the original question, the normalized fact and the previous value. Require confirmation before making that change durable.
