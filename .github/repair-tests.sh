#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_simulation_compare.py policyengine_uk/tests/test_scenario_sum_timing.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_labour_supply_response_baseline.py policyengine_uk/tests/test_move_values.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_entity_contract.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
