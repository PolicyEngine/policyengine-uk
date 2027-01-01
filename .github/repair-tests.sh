#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_parent_evidence.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_student_parent_inputs.py policyengine_uk/tests/test_travel_grant_paid_once.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
