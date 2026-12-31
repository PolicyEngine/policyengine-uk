#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_student_couples.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_student_income_properties.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_student_loan_whole_pence.py policyengine_uk/tests/test_student_support_child_net_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
