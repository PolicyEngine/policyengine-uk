#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_student_grant_dependency.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_unrelated_household_formulas.py policyengine_uk/tests/test_unrelated_household_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
