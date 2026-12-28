#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_on_passporting_benefit.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_pension_age_means_test.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_pre_cutoff_period.yaml policyengine_uk/tests/policy/baseline/consumption/rent policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_cases.py policyengine_uk/tests/test_english_council_tax_joint_liability.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_non_dependant_by_rent.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
