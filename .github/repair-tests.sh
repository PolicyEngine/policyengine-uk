#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_missing_takeup_inputs.py policyengine_uk/tests/test_simulation_dataset_sources.py policyengine_uk/tests/test_reform_inputs_survive_reset.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_isa_income_contract.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_uc_health_draw.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
