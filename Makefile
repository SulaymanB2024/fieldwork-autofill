.PHONY: check unit evidence local report
export PYTHONDONTWRITEBYTECODE := 1
unit:
	@for file in extension/*.js; do node --check "$$file" || exit 1; done
	node tests/policy.cjs
	node tests/academic.cjs
	node tests/learning.cjs
	node tests/geo_match.cjs
	node tests/edu_match.cjs
	python -B tests/geo_gate_checks.py
	python -B tests/expanded_gate_checks.py
	python -B tests/edu_gate_checks.py
	python -B tests/scoring.py
	python -B mail/test_mail.py
evidence:
	python -B bench/controlled/evaluate.py check
	python -B bench/controlled/verify.py
	python -B bench/fresh/verify_sample.py
	python -B bench/workday/verify.py
	python -B bench/workday/compare_patch.py
	python -B bench/workday/menu_cases.py
	python -B bench/workday/integrated.py
	python -B bench/fresh/analysis.py
	python -B tests/verify_release.py
check: unit evidence
local:
	mkdir -p .tmp
	FIELDWORK_OUTPUT=.tmp/power python -B tests/power.py
	python -B tests/paired_speed.py .tmp/local-speed-$$(date -u +%Y%m%dT%H%M%S).json
report:
	python -B scripts/fresh_report.py .tmp/report
