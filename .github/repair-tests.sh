#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_look_bits.py policyengine_uk/tests/test_look_late.py policyengine_uk/tests/test_look_new_cases.py -k 'test_look or stored_before or deleted_before or abolishes_it or every_kind or either_time or apprenticeship_that or leaves_alone or lacks_too or other_channels' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
