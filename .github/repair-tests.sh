#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_payments_without_earnings.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_housing_benefit_meal_claimant.py policyengine_uk/tests/test_housing_benefit_specified_accommodation_disregard_properties.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_part_2_capital_income_disregard_inputs.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
