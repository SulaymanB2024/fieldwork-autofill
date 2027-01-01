# Profile to field • engineering traces

The examples below use hypothetical data. They reconstruct decision points from the two Chrome clients. They do not claim the software ran or the answer service returned any particular value.

## 1. Distinguish formatting from choosing a fact

An applicant lives in the United Kingdom and has a French phone number. The application asks for a country in the address section, a country in the telephone section and the local digits.

- **Simplify.** In the Workday fallback, the phone-country candidate uses a preferred phone country and a fallback key for country. It has ten action entries, including a listbox search. The number uses a distinct stripped-number mapping. Preference resolution selects a usable nonblank preferred string before the fallback in this path. The email rule has two candidate paths. One explicitly excludes a sign-in region. This separation between where a fact belongs and how to enter it is useful. [S05] [S11] [S69]
- **Jobright.** The shared request builder serializes field descriptions, including numeric treatment for some controls. Search fields can lose the option list in serialization. The client has a returned profile object and per-question values. The client alone cannot show which country the service would infer here. The selected value must still be matched against what the actual widget offers. [J07] [J08] [J11] [J20] [J72]
- **Decision.** Bind the postal address to residence and the telephone code to the number's explicit region or parsed country code. If there is no trustworthy phone region, ask. After the widget formats the digits, compare the complete reconstructed number with the confirmed profile number. A display string alone cannot verify a composite phone field.

## 2. Distinguish missing from negative

Suppose the applicant omitted a portfolio URL and a new question asks whether they have a portfolio. The Simplify rule normalizes a narrowly defined question and requires two recognizable yes/no options. Its local decision uses a nonempty corresponding profile string as positive evidence and otherwise chooses the negative option. This follows the helper only. Other eligibility checks may stop it from running. [S73] [S74]

The safer fact model has five meaningful states. It records a known value, an explicit negative, an unknown, a deliberate decline or a conflict. The applicant can own a portfolio without wanting to share its URL. A decline applies to this question, not every future form. Jobright's scalar handling permits false and finite zero values, so a replacement must also avoid dropping these as if they were blank. [J75]

| Available data | Question | Proposed outcome |
|---|---|---|
| No portfolio URL | Do you have a portfolio? | Unknown. Ask the applicant. |
| Explicitly no portfolio | Do you have a portfolio? | Offer the negative choice if eligible. |
| Confirmed URL, publishing approved | Portfolio link | Insert the approved link and recheck it. |
| Dated résumé says 2 years, current profile says 3 | Years of experience | Show the source difference. Never silently average. |
| Confirmed zero years | Years with this language | Keep 0. If the site requires at least 1, surface the constraint. |
| Confirmed graduation year only | Graduation date | Supply year only if the widget accepts it. Do not invent January 1. |

## 3. Resolve repeated destinations

Jobright's shared initializer merges two naming variants for returned profile data. It takes the first array encountered in an ordered list for education or employment. An empty array in an earlier alias can therefore mask data in a later one. The simple answer map nulls an exact duplicate name when its values disagree, even as the raw list survives. Display-label fallback elsewhere has normalization and symbol checks. These are different decisions. [J72] [J73] [J74] [J11]

A streamed regular response can be applied immediately on certain paths, or become a deferred operation associated with the rule. For duplicate display labels the deferred path can use the element index to isolate the corresponding value. A row inserted while waiting changes the meaning of that index. Guard both the original record and live control. The set that excludes previously streamed rules in a later pass proves scheduling state only. [J49] [J50] [J51] [J52] [J53] [J54]

Simplify can distinguish a repeated tracked label by an occurrence suffix and can compare context and options before using a late response. Its request key optionally includes sorted options, while a later guard compares options in order. A choice reorder could leave a classification reusable but invalidate its concrete selection. The specialized second request with edit preservation is gated. Both the realtime and catalog-prefetch switches reviewed here are false in the packaged snapshot. [S10] [S24] [S25] [S48] [S49] [S50] [S51] [S52] [S53]

**Recommended split.** Share semantic classification only for the same prompt meaning. Share an answer only if the applicant, record, jurisdiction, profile version and authorization scope also match. A write always targets a single current control and is never shared.

## 4. What can cross a service boundary

| Path | Visible client inputs or outputs | What remains unknown |
|---|---|---|
| Jobright field request | Element descriptions, site, URL and applicable job, résumé or tailoring IDs, optional context. The answer initializer reads profile and field entries. [J07] [J08] [J09] [J10] [J72] | Server retrieval, prompt, model, weighting, profile selection and any later retention |
| Simplify unified question path | Label, required status, section, form context, job information, policy and applicable options. A builder distinguishes question modes. [S21] [S22] [S23] | Active routing flags, exact inference method and whether the proposal is correct |
| Simplify diagnostics | A fill event may include selected context and a bounded list of question labels and reasons. Copilot changes carry snapshot information. [S58] [S61] [S64] [S65] | Actual delivery, sampling, retention and cause of each changed value |
| Jobright submission comparison | The client can compare fill and submission snapshots, track preservation, and move the baseline on repeated attempts. [J63] [J65] [J66] | Whether the latest value was correct, why it changed and whether it reached an employer |

The proposed extension should separate operational data from measurement. Keep raw values in the local comparison step. A diagnostic counter needs the type of mismatch, stage and elapsed time. It rarely needs the original question or the applicant's answer. Any optional drafting request should expose exactly which profile facts the applicant is sharing.

## 5. Control flow after the profile is available

| Stage | Jobright | Simplify |
|---|---|---|
| Choose a form | A content loader delegates to a helper. The target detector can split a normal Greenhouse page from a custom one. A site session can overlay compatible remote rules on built-ins. [J01] [J02] [J03] [J04] [J05] | The matcher considers URL, exclusions, and in applicable cases rendered form evidence. The background or stored configuration can differ from packaged defaults. [S03] [S04] [S06] |
| Establish ownership | The base method orders extraction, answers, attachment, ordinary fields, history, conditional questions and site actions. A specific site may override the sequence. [J06] | One command targets the top frame. The listener checks for an existing fill. The reader can discover fields before the command. Mapped fields and tracked questions share element ownership and status. [S01] [S02] [S07] |
| Bind the field | One dynamic-question key uses a normalized label, type and a marker such as a test ID or name. [J12] | Nested templates receive indexes and lengths. A field record can include the key path, projected value, frame, element hash and separate manual, required and fillable flags. [S08] [S09] |
| Protect pending edits | A HiringThing detail path captures initial state, watches user edits, checks current choices and ownership, and reads back a guarded native field after 150 ms. Eligibility is limited to certain controls. [J15] [J16] [J17] | A recognized Workday group can trigger rediscovery by entry. Individual writes can use configured deadlines. One select path can wait for options. Group confirmation is separate. [S12] [S19] [S20] |
| Refresh after a dependency | A Workday country operation re-extracts ordered labels, types and options. A changed, nonempty list can trigger a new request. On Greenhouse, education resolution can start before ordinary fields are complete. [J19] [J22] | Changes can cause a fresh element lookup or reject a late tracked answer. Edit protection is conditional on the caller. [S24] [S25] [S34] |

A country change that keeps all labels and options identical but changes who is eligible can evade a purely structural comparison. Keep an explicit dependency edge from country to eligibility even when the applicant tracking system does not rerender. Conversely, when the page simply reorders two unrelated controls, rebind the controls without paying to resolve unchanged facts again.
