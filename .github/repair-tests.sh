#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_tax_credit_boundaries.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
