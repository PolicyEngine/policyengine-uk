#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_council_tax_reduction_miscellaneous_relief_integration.py policyengine_uk/tests/test_council_tax_reduction_tax_beside_a_trade.py policyengine_uk/tests/test_council_tax_reduction_tax_relief_branches.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
