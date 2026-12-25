#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/reforms/cps/marriage_tax_reforms.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dependency_contributions.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_guard.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_guard_baseline.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_state_pension_split_storage.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
