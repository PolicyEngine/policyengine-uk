#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_t2.py policyengine_uk/tests/test_zz_reader_t2b.py policyengine_uk/tests/test_rates_review.py policyengine_uk/tests/test_rates_timing.py policyengine_uk/tests/test_domestic_rates_reliefs_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
