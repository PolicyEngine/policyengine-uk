#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_unrelated_household_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
