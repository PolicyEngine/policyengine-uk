#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_age_hb_payroll.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_housing_benefit_meal_claimant.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_marriage_allowance_least_liability_properties.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
