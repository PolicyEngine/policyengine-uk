#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benunit_reported_capital_properties.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_marriage_allowance_least_liability_properties.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py policyengine_uk/tests/test_state_pension_split_storage.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
