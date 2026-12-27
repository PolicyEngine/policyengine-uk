#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_income_tax_allocation_recalculates.py policyengine_uk/tests/test_income_tax_step_6_step_7_properties.py policyengine_uk/tests/test_gov_spending_properties.py policyengine_uk/tests/test_household_benefits_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
