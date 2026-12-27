#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_statutory_parental_pay_calculated.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_support_for_mortgage_interest_non_dependants.py policyengine_uk/tests/test_support_for_mortgage_interest_pence.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_ni_pip_loss.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
