#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_young_carer_grant_shared.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_home_values_entered_beside_others.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_state_pension_no_split.py policyengine_uk/tests/test_state_pension_split_storage.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_young_carer_grant_dates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
