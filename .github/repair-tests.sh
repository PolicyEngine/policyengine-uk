#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/core/test_pandas3_enum_encoding.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_input_dataframe_data_year.py policyengine_uk/tests/test_simulation_dataset_sources.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_dataset_group_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
