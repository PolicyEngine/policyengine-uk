#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_benefit_placement_funding.py policyengine_uk/tests/test_benefit_cap_grace_period.py policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/test_child_benefit_charge_parents_only.py policyengine_uk/tests/test_child_benefit_opt_out.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_guardians_allowance.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
