#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_working_parent_hours_by_term.py policyengine_uk/tests/test_childcare_entitlement_floor_properties.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
