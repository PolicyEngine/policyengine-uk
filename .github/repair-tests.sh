#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_grants_for_dependants_income.py policyengine_uk/tests/test_student_couples.py policyengine_uk/tests/test_best_start_grant_early_years.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_maintenance_loan_at_60.py policyengine_uk/tests/test_maintenance_loan_care_leavers.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_maintenance_loan_proxies.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_thresholds_from_2027.py policyengine_uk/tests/test_student_loan_whole_pence.py policyengine_uk/tests/test_student_residual_income.py policyengine_uk/tests/test_travel_grant_paid_once.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
