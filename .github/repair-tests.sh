#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_uc_uplift_deductions.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
