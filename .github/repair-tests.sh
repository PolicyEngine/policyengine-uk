#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_start_up_and_leave_end.py policyengine_uk/tests/test_temporary_awards.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_uc_work_related_groups_properties.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_uc_company_owner_properties.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_non_dependant_deduction_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
