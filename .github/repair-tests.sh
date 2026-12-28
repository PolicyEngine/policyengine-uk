#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_marriage_allowance_properties.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_starting_rate_relief_at_source.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
