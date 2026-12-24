#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_dated_reform_routes.py -k 'direct_modifier or modifier or no_change_reaches or restating or own_first_value or fresh_process or statutory_cache or routes_agree or september_cpi or baseline_vat or uc_rebalancing' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
