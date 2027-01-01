#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contracted_out_ni.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_ni_shared_social_rent.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
