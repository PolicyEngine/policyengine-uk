#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_unrelated_household_formulas.py policyengine_uk/tests/test_unrelated_household_inputs.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py policyengine_uk/tests/test_household_input_comparisons.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_supplied_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
