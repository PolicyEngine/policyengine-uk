#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_uc_work_allowances_before_april_2016.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
