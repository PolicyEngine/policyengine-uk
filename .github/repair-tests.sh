#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_income_support_eligibility_properties.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_young_carer_grant_dates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
