#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_plain_q3.py policyengine_uk/tests/test_zz_deep_q3.py policyengine_uk/tests/test_zz_hand_q3.py policyengine_uk/tests/test_gift_aid_means_tests.py -k 'plain or hand or cut-gov_balance or cut-household_benefits or means' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
