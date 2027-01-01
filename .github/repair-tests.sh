#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_tax_period_start.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_marriage_allowance_properties.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_trading_loss_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
