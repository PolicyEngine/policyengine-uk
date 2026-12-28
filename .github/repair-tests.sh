#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_income_support_eligibility_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_targeted_childcare_guarantee_credit_properties.py policyengine_uk/tests/test_structural_reform_periods.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
