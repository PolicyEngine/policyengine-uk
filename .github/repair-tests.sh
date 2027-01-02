#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pip policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_student_income.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/is_severely_disabled_for_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_rates_2025_26.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pip_points.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_local_working_age_child_amounts.yaml policyengine_uk/tests/policy/baseline/household/demographic/is_cared_for_by_carer_benefit_recipient.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_attendance_allowance_conditions.py policyengine_uk/tests/test_council_tax_reduction_applicant_properties.py policyengine_uk/tests/test_date_of_birth.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_state_pension_credit_qualifying_age.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
