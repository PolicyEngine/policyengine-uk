#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_council_tax_discount_disregards.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_earnings_disregard_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_domestic_rates_uprating.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_student_loan_balance_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
