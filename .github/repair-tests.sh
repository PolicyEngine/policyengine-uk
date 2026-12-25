#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_a3.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_state_pension_rate_rounding.py policyengine_uk/tests/test_triple_lock_outturn.py policyengine_uk/tests/test_triple_lock_precision.py policyengine_uk/tests/test_triple_lock_properties.py policyengine_uk/tests/test_triple_lock_statutory_inputs.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_state_pension_components.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
