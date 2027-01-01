#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_two_singles_in_one_benefit_unit.py policyengine_uk/tests/test_consumption_vat_split.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_payee_of_couple.py policyengine_uk/tests/test_state_pension_split_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
