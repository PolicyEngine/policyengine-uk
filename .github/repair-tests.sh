#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_school_travel_eligibility.py policyengine_uk/tests/test_school_travel_saved_inputs.py -k 'checked_to_the_day or cannot_change or saved or later or too_large or specific' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
