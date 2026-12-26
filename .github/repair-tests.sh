#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_best_start_foods_early_years.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
