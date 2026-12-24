#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_entity_ids.py policyengine_uk/tests/test_isa_income_contract.py policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_reset_store_history.py policyengine_uk/tests/test_move_values.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_council_tax_benefit_sources.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
