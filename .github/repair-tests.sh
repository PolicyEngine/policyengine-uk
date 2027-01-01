#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_student_grant_dependency.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_grants_for_dependants_income.py policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_at_60.py policyengine_uk/tests/test_maintenance_loan_from_2016.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_student_contribution_sharing.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_student_residual_income.py policyengine_uk/tests/test_travel_grant_schedule.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
