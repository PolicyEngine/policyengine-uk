#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_computed_export.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_entity_ids.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_reset_store_history.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_state_pension_split_type.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
