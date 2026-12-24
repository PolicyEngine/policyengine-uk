#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/consumption/main_home_purchase_inputs.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/isa/lifetime_isa_withdrawal_charge.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty policyengine_uk/tests/policy/baseline/gov/revenue_scotland policyengine_uk/tests/policy/baseline/gov/wra/land_transaction_tax policyengine_uk/tests/policy/baseline/household/wealth/property_wealth_components.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_property_purchase_taxed_once.py policyengine_uk/tests/test_property_transaction_tax_purchase_properties.py policyengine_uk/tests/test_ltt_lbtt_expected_properties.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_dataframe_dataset.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
