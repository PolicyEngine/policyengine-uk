#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_benefit_foster_children.py policyengine_uk/tests/test_child_benefit_charge_parents_only.py policyengine_uk/tests/test_child_benefit_pension_charge.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_variable_units.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
