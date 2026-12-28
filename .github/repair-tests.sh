#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_best_start_foods_early_years.py policyengine_uk/tests/test_child_benefit_school_leaver_routes_properties.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_esa_takeup_benchmark.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_main_residence_land_value.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_zero_tariff_income_step.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
