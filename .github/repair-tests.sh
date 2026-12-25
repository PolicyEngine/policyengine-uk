#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_l1d.py policyengine_uk/tests/test_empty_family.py policyengine_uk/tests/test_memberless_group_flags.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_disable_simulated_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
