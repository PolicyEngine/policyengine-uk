#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_unrelated_household_formulas.py policyengine_uk/tests/test_unrelated_household_inputs.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py -k 'neighbours_course_leaves or neighbours_adjusted_net_income_leaves or neighbours_income_subtotal or keeps_the_households_own_evidence' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
