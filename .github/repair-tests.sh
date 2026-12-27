#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/personal/carer_support_payment.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance/class_1/ni_class_1_employee_additional.yaml policyengine_uk/tests/policy/reforms/oct_2026_budget/carers_allowance_earnings_taper.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_earnings_limit_projection.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_carer_count.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_ni_parameter_scales.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_ni_threshold_freeze.py policyengine_uk/tests/test_ni_coinciding_thresholds.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_parameter_cache_apis.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_input_carry_over.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
