#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_esa_income_abolition_properties.py policyengine_uk/tests/test_ni_health_and_social_care_levy.py policyengine_uk/tests/test_uc_earnings_deductions_properties.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_participation_earnings_quintile.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_uc_carer_element_award_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
