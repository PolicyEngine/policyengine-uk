#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_student_residual_income.py -k 'test_student_earnings or test_the_loan_does_not_fall or test_a_partners_residual_income or test_two_parents_in_a_family' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
