#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_boarder_lodger_rent_properties.py policyengine_uk/tests/test_claimant_rent.py policyengine_uk/tests/test_joint_rent_measured_limits.py policyengine_uk/tests/test_joint_rent_repair.py policyengine_uk/tests/test_lbtt_ltt_lease_rent_properties.py policyengine_uk/tests/test_non_dependant_by_rent.py policyengine_uk/tests/test_rent_a_room_rental_loss.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_householder_rent_facts_data.py policyengine_uk/tests/test_hbai_negative_income_properties.py policyengine_uk/tests/test_uc_renter_exemption_properties.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_support_for_mortgage_interest_non_dependants.py policyengine_uk/tests/test_rent_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
