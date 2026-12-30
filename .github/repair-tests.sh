#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/education_maintenance_allowance/northern_ireland.yaml policyengine_uk/tests/policy/baseline/gov/dfe/education_maintenance_allowance/scotland.yaml policyengine_uk/tests/policy/baseline/gov/dfe/education_maintenance_allowance/wales.yaml policyengine_uk/tests/policy/baseline/gov/dfe/maintenance_loans/maintenance_loan.yaml policyengine_uk/tests/policy/baseline/gov/dfe/parents_learning_allowance/parents_learning_allowance.yaml policyengine_uk/tests/policy/baseline/gov/dfe/travel_grant/travel_grant.yaml policyengine_uk/tests/policy/baseline/gov/dfe/travel_grant_complete_steps.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_grants_for_dependants_income.py policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_student_residual_income.py policyengine_uk/tests/test_student_support_child_net_income.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
