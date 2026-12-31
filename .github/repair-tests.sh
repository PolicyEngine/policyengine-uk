#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_capital_gains_responses.py policyengine_uk/tests/test_capital_gains_tax_components.py policyengine_uk/tests/test_capital_gains_tax_rows.py policyengine_uk/tests/test_carried_interest_losses.py policyengine_uk/tests/test_carried_interest_trading_income.py policyengine_uk/tests/test_class_4_match_in_a_pay_step.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/test_ni_class_4_profits_properties.py policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_ni_class_4_statute.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
