#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_ni_awards.py policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_director_ni_crossed_limits.py policyengine_uk/tests/test_housing_benefit_guarantee_credit_passport_properties.py policyengine_uk/tests/test_jsa_contrib_rate_labels.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_housing_benefit_capital_threshold_history.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
