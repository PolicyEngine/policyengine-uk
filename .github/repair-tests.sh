#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_2026_savings_property_rates_properties.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_income_tax_allocation_recalculates.py policyengine_uk/tests/test_marriage_allowance_least_liability_properties.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_uc_income_tax_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
