#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_thresholds_from_2027.py policyengine_uk/tests/test_support_for_mortgage_interest_is_not_income.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_young_carer_grant_dates.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_ni_pip_actual_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
