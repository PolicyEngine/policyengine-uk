#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pip -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_k2.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_northern_ireland_energy_payment_properties.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_partition.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
