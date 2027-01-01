#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_employer_ni_fixed_cost_properties.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_tax_credits_automatic_award_identity.py policyengine_uk/tests/test_director_ni_reforms.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_jsa_income_descriptions.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
