#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_attendance_allowance_conditions.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_scenario_baseline_parameters.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
