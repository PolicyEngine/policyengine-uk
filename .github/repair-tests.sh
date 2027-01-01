#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_claimant_not_own_child_properties.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_mixed_age_couple_properties.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_vehicle_tax_entered_none.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
