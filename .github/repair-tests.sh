#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_boarder_lodger_rent_properties.py policyengine_uk/tests/test_housing_benefit_minimum_joint_tenants.py policyengine_uk/tests/test_reset_store_history.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_reform_inputs_survive_reset.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
