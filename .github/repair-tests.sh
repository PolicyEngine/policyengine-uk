#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_household_wealth_decile.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_tax_reduction_properties.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
