#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py policyengine_uk/tests/test_ni_class_4_profits_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_listing_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
