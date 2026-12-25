#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/uc_receiving_education.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/hospital_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/benefit_cap_specified_benefits.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_child_maintenance_service_rates.py policyengine_uk/tests/test_income_support_eligibility_properties.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_uc_lcw_element.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
