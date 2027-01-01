#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dividend_band_dates.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_income_tax_step_6_step_7_properties.py policyengine_uk/tests/test_marriage_allowance_tax_reduction_properties.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
