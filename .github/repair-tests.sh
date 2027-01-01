#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_support_mixed_payments.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_housing_benefit_income_related_benefit_passport_properties.py policyengine_uk/tests/test_housing_benefit_non_dep_history.py policyengine_uk/tests/test_housing_benefit_savings_credit_disregard_properties.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py policyengine_uk/tests/test_income_support_eligibility_properties.py policyengine_uk/tests/test_jsa_and_meals_amounts_after_2026.py policyengine_uk/tests/test_legacy_award_work_properties.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_vat_grossing_legacy.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
