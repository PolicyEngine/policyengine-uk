#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_best_start_foods_early_years.py policyengine_uk/tests/test_category_d_state_pension.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_current_education_order.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_winter_heating_payment_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
