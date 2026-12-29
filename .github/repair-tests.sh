#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_behavioral_responses.py policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_capital_gains_responses.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_labour_supply_response_baseline.py policyengine_uk/tests/test_move_values.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_rule_comparison.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_state_pension_split_refresh.py policyengine_uk/tests/test_stored_draw_input_source.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
