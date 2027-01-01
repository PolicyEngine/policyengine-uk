#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_participation_correctness.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_supplied_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
