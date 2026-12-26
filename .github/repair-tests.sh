#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/code_health policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_probe.py policyengine_uk/tests/test_plan_2_course_period_interest.py policyengine_uk/tests/test_plan_2_higher_interest_threshold.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_company_car_benefit.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
