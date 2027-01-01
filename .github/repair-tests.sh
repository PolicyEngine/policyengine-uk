#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_armed_forces_operations_exemption_dates.py policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_housing_benefit_meal_weeks.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_income_support_eligibility_properties.py policyengine_uk/tests/test_ni_threshold_freeze.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
