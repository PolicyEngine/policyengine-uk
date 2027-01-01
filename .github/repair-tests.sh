#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_reported_pension_projection.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_state_pension_split_refresh.py policyengine_uk/tests/test_uc_state_pension_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
