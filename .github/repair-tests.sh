#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_child_benefit_after_leaving_ends.py policyengine_uk/tests/test_child_benefit_foster_children.py policyengine_uk/tests/test_council_tax_reduction_child_benefit_properties.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
