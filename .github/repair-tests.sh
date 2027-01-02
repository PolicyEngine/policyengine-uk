#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_payments_without_earnings.py policyengine_uk/tests/test_council_tax_disabled_band_reduction.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_household_input_comparisons.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_owner_liable_homes.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_uc_carer_element_award_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
