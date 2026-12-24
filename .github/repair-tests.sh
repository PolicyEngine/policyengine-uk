#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataframe_dataset.py::test_an_exported_frame_gives_the_results_of_its_dataset policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_excise_schedules.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
