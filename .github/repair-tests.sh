#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_land_transaction_tax_before_2018.py policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_parental_pay_eligibility.py policyengine_uk/tests/test_parental_pay_periods.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_statutory_parental_pay_calculated.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_statutory_pay_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
