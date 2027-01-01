#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dividend_donors.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_income_tax_step_6_step_7_properties.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_tax_reduction_properties.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
