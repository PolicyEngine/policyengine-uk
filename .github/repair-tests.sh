#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_nothing.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_carer_support_payment.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
