#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_historical_savings_rates.py policyengine_uk/tests/test_income_tax_limits_after_freeze.py policyengine_uk/tests/test_marriage_allowance_properties.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_welsh_income_tax_branches.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
