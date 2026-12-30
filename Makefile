.PHONY: check unit evidence local report candidate check-seal check-contracts
export PYTHONDONTWRITEBYTECODE := 1
unit:
	@for file in extension/*.js; do node --check "$$file" || exit 1; done
	node tests/policy.cjs
	node tests/context.cjs
	node tests/safety/scope.cjs
	node tests/safety/ownership.cjs
	node bench/contact_paths/contract.cjs
	node bench/answer_preservation/check.cjs
	node bench/answer_preservation/focus-check.cjs
	node bench/answer_preservation/radio.cjs
	node bench/undo_frames/check.cjs
	node tests/decisions.cjs
	node bench/drafts/contract.cjs
	node bench/choices_ui/engine.cjs
	node bench/navigation/guide_contract.cjs extension --batched
	node bench/navigation/refresh.cjs extension
	node bench/preview/startup_probe.cjs extension --installed
	node bench/preview/discovery_probe.cjs extension --installed
	STRICT=1 node bench/academic_context/runner.cjs
	STRICT=1 PROBES=pairs node bench/academic_context/runner.cjs
	node tests/documents.cjs
	node tests/academic.cjs
	node tests/student.cjs
	node bench/academic/check.cjs
	node tests/learning.cjs
	node bench/intelligence/check.cjs
	node bench/performance/dispatch.cjs extension
	node tests/geo_match.cjs
	node bench/location_context/checks.cjs
	node tests/edu_match.cjs
	python -B tests/geo_gate_checks.py
	python -B tests/expanded_gate_checks.py
	python -B tests/edu_gate_checks.py
	python -B tests/scoring.py
	python -B tests/scale_gates.py
	python -B tests/scale_scoring.py
	python -B tests/independent_scoring.py
	python -B bench/reviewer/replay.py
	python -B bench/scale/test_study.py
	python -B bench/scale/test_student_time.py
	python -B -m unittest bench.coverage.test_coverage bench.time_saved.test_model bench.panel_time.test_analysis
	python -B -m unittest bench.confirm.test_protocol bench.confirm.test_identity_check bench.confirm.test_draw bench.confirm.test_extra
	python -B -m unittest bench.guard_receipt.test_guard_receipt bench.confirm.test_stops bench.confirm.test_judges
	python -B tests/test_study_report.py
	python -B bench/confirm/test_workday.py
	python -B mail/test_mail.py
evidence:
	node bench/intelligence/run.cjs --verify
	python -B bench/scale/verify_sample.py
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
# Recorded evidence only. No live sites, extension launch or sample download.
check-seal:
	python -B tests/verify_candidate.py
	python -B bench/confirm/judges.py verify
	python -B bench/confirm/precheck.py verify
	python -B bench/confirm/workday.py check
	python -B bench/value/requirements.py --verify
check-contracts:
	python -B -m unittest bench.navigation.test_protocol bench.preview.test_workload
	python -B -m unittest bench.picker_cost.test_browser bench.choices_ui.test_interactions bench.independent_prompts.test_grade
	python -B -m unittest bench.value.test_levers bench.value.test_stage_time bench.value.test_trajectories
	python -B -m unittest bench.value.test_handoff bench.value.test_strategy_costs
	python -B -m unittest bench.value.test_requirements bench.value.test_remaining bench.value.test_opportunities
	node bench/education_precision/check.cjs extension
	node bench/review_persistence/check.cjs
	node bench/known_phrases/check.cjs --verify results/known_phrases/contracts.json
	node bench/known_phrases/guarded-check.cjs
candidate:
	python -B tests/run_candidate.py .tmp/qa-$$(date -u +%Y%m%dT%H%M%S)
local:
	mkdir -p .tmp
	FIELDWORK_OUTPUT=.tmp/power python -B tests/power.py
	python -B tests/paired_speed.py .tmp/local-speed-$$(date -u +%Y%m%dT%H%M%S).json
report:
	python -B scripts/fresh_report.py .tmp/report
