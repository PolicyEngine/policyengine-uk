#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_council_tax_reduction_half_penny.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_council_tax_reduction_young_person_properties.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_housing_benefit_meal_weeks.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_split_depth.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
