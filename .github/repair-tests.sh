#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_rate_of_100_percent.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_zero_tariff_income_step.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_no_core_public_api_functions.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
