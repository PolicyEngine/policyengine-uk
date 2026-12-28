#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_pip_points_mixed_people.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
