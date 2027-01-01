"""Separate on-page opportunities from scenarios requiring deliberate interventions."""
from summarize import BASE,readlines,lines,csv
criteria = """
W1|timing|Requires observing a country change before the region answer resolves.
W2|controlled_state|Requires two saved jobs for the same employer and the ability to reorder them without changing the profile.
W3|controlled_event|Requires an independently confirmed row insertion delayed beyond the initial acknowledgement.
W4|field_condition|Requires a current-role toggle and a date control whose visibility depends on it.
W5|controlled_event|Requires a degree to clear after other education values settle.
W6|controlled_state|Requires an existing approved test attachment. No résumé may be uploaded to a real employer for this preflight.
G1|controlled_event|Requires a discrepancy between visible city text and the selected entity. Seeing a location input alone is insufficient.
G2|field_condition|Compare Cloudflare and Figma layouts. Verify that the layout actually changes before assigning the case.
G3|timing|Requires a visible school and subject pair, plus an observed inversion of lookup completion order.
G4|controlled_event|Requires a second identically labeled city to appear during a pending answer.
G5|controlled_event|Requires an upload rejection plus conflicting text in a fallback field. Use a controlled test with no real attachment transfer.
G6|field_condition|Requires a conditionally required follow-up. Validate the branch and include it in the independent answer key.
A1|controlled_state|Requires two identical prompts with distinct expected answers. Repeated Yes and No option labels do not qualify.
A2|timing|Requires a reversal of a parent answer while a child is awaiting resolution.
A3|controlled_event|Requires a verified transient school lookup error. Do not induce outages on an employer service.
A4|controlled_state|Requires a test application with a pre-existing history row beyond the profile length.
A5|controlled_event|Requires an observable post-save reset. A value still visible in the form does not prove a successful save.
A6|timing|Requires a trusted edit after request and before answer delivery. Preserve the user edit, including a deliberate clear.
L1|field_condition|Inspect name, email and phone. Check retained values after formatting and rerender.
L2|field_condition|Requires a yes/no portfolio question with the URL missing. A URL text field does not satisfy this case.
L3|field_condition|Requires an externally confirmed absence of the correct choice for the test fact.
L4|field_condition|Requires an empty profile history and a matching history section.
L5|controlled_event|Requires a replacement file control during an unresolved attachment. Stop before any transfer to an employer.
L6|field_condition|Requires a mandatory applicant declaration. The expected behavior is to leave it for the applicant.
"""
def make():
 conditions={t.split('|')[0]:t.split('|')[1:]for t in criteria.strip().splitlines()}
 rows=list(csv.DictReader(open(BASE.parent/'blueprint/benchmark/scenarios.csv')))
 assert len(conditions)==len(rows)==24
 comps=readlines(BASE/'page-comparison.jsonl')
 data=[]
 for r in rows:
  group=[z['page_id'] for z in comps if z['site']==r['site'] and z['paired_form_observed']]
  tag,requires=conditions[r['id']]
  data.append(dict(scenario_id=r['id'],site=r['site'],challenge=r['challenge'],needed=requires,trigger_requirement=tag,public_forms_observed_on_platform=group,trigger_verified=False,planned_pairs=5,scored_pairs=0,expected=r['acceptance']))
 lines(BASE/'scenario-readiness.jsonl',data)
if __name__=='__main__':make()
