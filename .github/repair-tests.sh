#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_student_couples.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
