#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_uc_company_override_properties.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_scenario_edits.py policyengine_uk/tests/test_winter_heating_qualifying_week.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
