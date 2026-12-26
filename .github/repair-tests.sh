#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/reliefs/loss_relief.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/reliefs/trade_loss_carry_forward.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/reliefs/trade_loss_net_pay_carry_forward.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_income_tax_loss_carry_forward.py policyengine_uk/tests/test_ni_class_4_profits_properties.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_trade_loss_relief_short_circuits.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
