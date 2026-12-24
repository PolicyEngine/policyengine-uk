#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/basic_state_pension.yaml policyengine_uk/tests/policy/baseline/gov/dwp/new_state_pension.yaml policyengine_uk/tests/policy/baseline/gov/dwp/state_pension/category_d.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_triple_lock_properties.py policyengine_uk/tests/test_triple_lock_statutory_inputs.py policyengine_uk/tests/test_triple_lock_outturn.py policyengine_uk/tests/test_state_pension_rate_rounding.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_category_d_state_pension.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_september_cpi_uprating.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
