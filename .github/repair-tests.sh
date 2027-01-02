#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/gov/dft/vehicle_excise_duty policyengine_uk/tests/policy/baseline/gov/dwp/pip -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_aa_annual.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_date_of_birth.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_income_support_mixed_age_income.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_tax_credit_childcare_disability.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_vehicle_excise_duty_from_april_2027.py policyengine_uk/tests/test_wtc_disabled_worker.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
