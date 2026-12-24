#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_ni_class_1_age_properties.py policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_ni_health_and_social_care_levy.py policyengine_uk/tests/test_company_car_benefit.py policyengine_uk/tests/test_current_law_reads.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
