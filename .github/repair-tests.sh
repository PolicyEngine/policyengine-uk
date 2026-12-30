#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_couple_periods.py policyengine_uk/tests/test_two_singles_in_one_benefit_unit.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_claimant_or_partner_documentation.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
