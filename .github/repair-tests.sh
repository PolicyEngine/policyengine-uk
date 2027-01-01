#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_state_pension_no_split.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_entered_fractions_by_stored_year.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
