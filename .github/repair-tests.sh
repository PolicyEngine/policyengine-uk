#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_later_inputs_reach_health_element.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_stored_draw_core_route.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/test_no_engine_time_randomness.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_construction_reform_wrappers.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
