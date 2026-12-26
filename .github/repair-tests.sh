#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_compare.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_uc_taper_and_work_allowance_2021.py -k 'not (51 or 52 or 53 or 54 or 55 or 56) or not compare' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
