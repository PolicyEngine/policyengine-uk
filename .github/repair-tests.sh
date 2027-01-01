#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_esa_income_abolition_properties.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_hb_under_65_category_dates.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_housing_benefit_minimum_joint_tenants.py policyengine_uk/tests/test_housing_benefit_reported_capital_properties.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_legacy_closure_scope.py policyengine_uk/tests/test_removed_esa_higher_earnings_limit_parameter.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
