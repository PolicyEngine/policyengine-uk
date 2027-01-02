#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/contrib/disability_basic_income/disability_basic_income.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/foster_spare_bedroom.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_education.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/uc_receiving_education.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_pensioner_hospital_severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/household/demographic/uc_carer_element_carer_test.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_income_support_mixed_age_income.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_tax_credit_childcare_disability.py policyengine_uk/tests/test_vehicle_excise_duty_from_2015.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
