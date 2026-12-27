#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_adoption_childcare.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
