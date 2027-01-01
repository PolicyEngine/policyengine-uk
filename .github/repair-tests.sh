#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_reported_pension_projection.py policyengine_uk/tests/test_child_benefit_pension_charge.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_pension_credit_widowed_parents_allowance_properties.py policyengine_uk/tests/test_personal_pension_relief_shortfall.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_state_pension_rate_rounding.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
