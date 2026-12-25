#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_reform_inputs_survive_reset.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_measurement_branches.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_input_dataframe_data_year.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
