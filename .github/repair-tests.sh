#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_student_loan_whole_pence.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
