#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/pensions policyengine_uk/tests/policy/baseline/household/income/hbai_housing_costs.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_average_earnings_outturn.py policyengine_uk/tests/test_lagged_series.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_long_run_joins.py policyengine_uk/tests/test_uprating_inputs_reach_data.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
