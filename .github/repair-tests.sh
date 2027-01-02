#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_hb_dividend_credit.py policyengine_uk/tests/test_housing_benefit_capital_threshold_history.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_uc_statutory_pay_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
