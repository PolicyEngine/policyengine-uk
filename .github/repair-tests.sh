#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_uprating.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_scottish_carer_spells.py policyengine_uk/tests/test_scottish_second_adult_rebate_steps.py policyengine_uk/tests/test_tax_band_scottish_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
