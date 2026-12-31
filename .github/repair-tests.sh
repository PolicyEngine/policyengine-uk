#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_student_grant_families.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_maintenance_loan_care_leavers.py policyengine_uk/tests/test_maintenance_loan_parent_evidence.py policyengine_uk/tests/test_scottish_ctr_looked_after_children.py policyengine_uk/tests/test_student_contribution_sharing.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_student_residual_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
