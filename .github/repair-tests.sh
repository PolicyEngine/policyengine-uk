#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_student_couples.py policyengine_uk/tests/test_student_contribution_sharing.py policyengine_uk/tests/test_student_parents_apart.py policyengine_uk/tests/test_grants_for_dependants_income.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_childcare_grant.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
