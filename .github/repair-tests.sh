#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cost_of_living_payment_february_2023_award.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_pension_credit_blind_child.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_reported_legacy_award_screening.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
