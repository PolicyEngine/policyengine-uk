#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/household/demographic -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_parent_evidence.py policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_student_residual_income.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_maintenance_loan_care_leavers.py policyengine_uk/tests/test_maintenance_loan_at_60.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
