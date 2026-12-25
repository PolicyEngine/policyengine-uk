#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_gov_spending_properties.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
