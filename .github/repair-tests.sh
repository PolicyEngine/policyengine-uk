#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_support_pensioner_premium.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_housing_benefit_lha_bedroom_dates.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_jsa_assessed_weeks_across_years.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_legacy_miscellaneous_income.py policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
