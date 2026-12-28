#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_state_pension_split_refresh.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_claimant_rent.py policyengine_uk/tests/test_joint_rent_repair.py policyengine_uk/tests/test_non_dependant_by_rent.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
