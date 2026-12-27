#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
