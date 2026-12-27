#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_state_pension_computed_export.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_state_pension_no_split.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_dataframe_dataset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
