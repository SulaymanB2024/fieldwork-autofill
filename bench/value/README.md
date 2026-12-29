# How much work remains at handoff?

These calculations use Bench Scale's frozen questions, independent grading and the predeclared time model. Neither result changes an application grade. Run offline with assertions enabled.

## Inventory

Each opening belongs to exactly one group.

1. The preflight could not confirm the application.
2. The application qualified but the trial could not be measured.
3. A changed value, failed validation, lost control, new question or another quality issue requires checking the form. This includes issues on optional controls.
4. All required items passed the local checks.
5. The remaining applications have visible gaps that can be counted on the current screen.

Only groups four and five contribute to proximity counts. All openings remain in the draw, and groups two through five remain in the accessible denominator. A required résumé leaves the gap count only if Fieldwork selected it and retention and post-file checks succeeded. The browser chooser cannot earn this credit. Repeated prompts remain separate. One required control may need substantial work.

`cumulativeClearIncludingComplete` includes actual completions. `onlyUnansweredReview` excludes completed forms and excludes any outstanding résumé, document, blank known fact, or essay. Its topic names organize questions for the applicant. They do not imply that a question is binary, quick to decide, or permissible to infer.

`inventorySensitivity` counts existing completions plus forms whose sole remaining constraints fall within the stated category. `both` combines blank known facts and one unproven résumé. `onlyEssayDraftsAdded` assumes all required essays were written and approved. `otherQuestionsAnswered` assumes the applicant answered all remaining required review prompts. `resumeAlwaysWorks` reconciles exactly to the locked file sensitivity. These scenarios overlap. They assume an unchanging screen, no new questions and no new errors. Even a successful selection can trigger more requirements or fail server validation. The scenarios are neither performance claims nor forecasts.

Run `python -B -m unittest bench.value.test_opportunities` for synthetic tests. After verifying the corresponding Scale study, use `python -B bench/value/opportunities.py 0.3.1 --verify`. Use `--write` to create a new file and substitute the relevant version. The verifier checks every group against the published count of completions and the independent résumé sensitivity.
