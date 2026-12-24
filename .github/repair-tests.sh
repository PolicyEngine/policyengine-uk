#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_uc_first_reclaim.py -k 'one_month_can_be_read or claim_window' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
