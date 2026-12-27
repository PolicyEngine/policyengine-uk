#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability_by_claim.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability_joint_tenants_and_lodgers.yaml policyengine_uk/tests/policy/baseline/finance/benefit/carer_premium.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/miscellaneous_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_zz_closing.py policyengine_uk/tests/test_year_specific_inputs_uprating.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
