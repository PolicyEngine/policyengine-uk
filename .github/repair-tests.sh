#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty policyengine_uk/tests/policy/baseline/gov/revenue_scotland policyengine_uk/tests/policy/baseline/gov/wra policyengine_uk/tests/policy/baseline/gov/local_authorities policyengine_uk/tests/policy/baseline/household policyengine_uk/tests/policy/baseline/consumption -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contributed_rent_increase.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/test_boarder_lodger_rent_properties.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_price_base_year.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_lbtt_ltt_lease_rent_properties.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
