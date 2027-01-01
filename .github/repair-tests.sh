#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_exceptions.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_home_values_entered_beside_others.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_road_fuel_volume_uprating.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_winter_fuel_payment_charge_means_tests_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
