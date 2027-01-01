#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_property_purchase_year.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_money_purchase_annual_allowance.py policyengine_uk/tests/test_property_income_properties.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_uc_property_capital_mock.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
