#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_statutory_pension_edges.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_trade_loss_relief_short_circuits.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py policyengine_uk/tests/test_trading_allowance_claim_status_properties.py policyengine_uk/tests/test_trading_allowance_miscellaneous_income_properties.py policyengine_uk/tests/test_trading_allowance_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_uc_income_tax_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
